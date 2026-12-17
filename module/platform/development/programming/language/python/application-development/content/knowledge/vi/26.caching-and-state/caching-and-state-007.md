# Lưu session dùng chung khi ứng dụng có nhiều worker

> **Trọng tâm bài học:** Tổ chức session phía máy chủ để mọi worker cùng kiểm tra một nguồn trạng thái có thẩm quyền. **Nguyên tắc cốt lõi:** Mặc định từ chối khi chưa xác nhận được hiệu lực hiện thời; gia hạn phải có điều kiện và không được tạo lại phiên đã hết hạn hoặc bị thu hồi.

## Mục tiêu học tập

- Phân biệt bộ nhớ riêng của worker, kho session dùng chung và cookie chứa trạng thái.
- Xác định hiệu lực phiên tại biên hạn nhàn rỗi và hạn tuyệt đối.
- Thiết kế cập nhật có điều kiện để phát hiện xung đột và không khôi phục phiên đã thu hồi.
- Đối chiếu hợp đồng lưu trữ bằng fixture cục bộ, tách kết quả đó khỏi bằng chứng tích hợp nhiều worker.
- Chọn cách xử lý lỗi kho, quản lý pool và tiêu chí nghiệm thu phù hợp WSGI hoặc ASGI.

Khi một ứng dụng Python chạy nhiều worker WSGI hoặc ASGI, hai yêu cầu liên tiếp của cùng người dùng có thể đến hai tiến trình khác nhau. Nếu thông tin đăng nhập chỉ nằm trong một biến Python, worker nhận yêu cầu sau có thể không biết người dùng đã đăng nhập. Khởi động lại hoặc tăng số bản sao ứng dụng cũng làm lộ cùng vấn đề.

Bài này tập trung vào **session phía máy chủ dùng chung**, từ mô hình lưu trữ đến hết hạn, cập nhật đồng thời và vận hành. Các ví dụ chỉ dùng dữ liệu giả và cơ sở dữ liệu trong bộ nhớ cục bộ để mô tả hợp đồng lưu trữ. Chúng không tạo thông tin xác thực thật, không kết nối dịch vụ bên ngoài và không phải mã xác thực để đưa thẳng vào ứng dụng.

## 1. Session nằm ở đâu khi có nhiều worker?

Một session liên kết nhiều yêu cầu với một trạng thái phía máy chủ, chẳng hạn tài khoản đã được xác thực và thời hạn phiên. Với mô hình session phía máy chủ:

- Trình duyệt giữ một giá trị tham chiếu session trong cookie.
- Máy chủ dùng tham chiếu đã được xử lý theo chính sách của ứng dụng để tra bản ghi session.
- Bản ghi có hiệu lực mới là một đầu vào để xác định danh tính. Quyền thực hiện từng hành động vẫn cần được kiểm tra riêng.

Không đưa mật khẩu, toàn bộ hồ sơ người dùng hoặc các khóa bí mật vào bản ghi session chỉ vì nó nằm phía máy chủ. Cũng không coi một tham chiếu có vẻ đúng định dạng là bằng chứng rằng session tồn tại.

### Bộ nhớ worker không phải bộ nhớ ứng dụng

Các worker là các tiến trình có không gian địa chỉ riêng. Hai đối tượng `dict` có cùng tên trong hai tiến trình vẫn là hai đối tượng khác nhau. Một khóa luồng Python chỉ phối hợp các luồng dùng chung khóa đó, không phối hợp các worker hoặc các máy khác nhau.

```mermaid
flowchart LR
    C["Trình duyệt"] --> L["Bộ cân bằng tải"]
    L --> A["Worker A"]
    L --> B["Worker B"]
    A --> S["Kho session có thẩm quyền"]
    B --> S
```

Cả worker A và B phải nhìn thấy cùng trạng thái còn hiệu lực. Sau khi một worker xác nhận đã xóa session trong kho chung, yêu cầu được kiểm tra mới ở worker khác không được dùng bản sao cũ để tiếp tục chấp nhận session đó.

| Cách giữ trạng thái | Điều xảy ra khi nhiều worker | Phù hợp với session đăng nhập? |
| --- | --- | --- |
| Biến toàn cục hoặc `dict` trong tiến trình | Mỗi worker có dữ liệu riêng; mất khi worker dừng | Không dùng làm nguồn xác thực chung |
| Cache hàm trong từng worker | Không có cơ chế thu hồi đồng bộ giữa các tiến trình | Không dùng để quyết định session còn hiệu lực |
| Tệp trên đĩa riêng của từng bản sao | Các bản sao không thấy cùng tệp; còn có vấn đề khóa và dọn dẹp | Không giải quyết bài toán nhiều bản sao |
| Cơ sở dữ liệu dùng chung | Các worker tra cùng bản ghi, có thể dùng giao dịch và điều kiện cập nhật | Phù hợp nếu đáp ứng tải và thời gian phản hồi |
| Kho khóa–giá trị dùng chung | Tra cứu nhanh, thường có thời gian sống của khóa | Phù hợp khi thiết kế rõ hết hạn, thu hồi và xử lý sự cố |

Ghim yêu cầu của một người dùng vào một worker, thường gọi là *sticky session*, có thể giảm số lần đổi worker. Nó không giải quyết việc worker dừng, triển khai lại, đổi tuyến hoặc tăng số bản sao. Tính đúng đắn của session không nên phụ thuộc vào việc luôn gặp lại cùng một worker.

### Phân biệt session phía máy chủ với cookie chứa trạng thái

Một số cơ chế lưu trạng thái ngay trong cookie có bảo vệ toàn vẹn, thay vì chỉ lưu tham chiếu đến kho máy chủ. Đây là mô hình khác. Chữ ký bảo vệ toàn vẹn không đồng nghĩa với mã hóa nội dung, và không tự cung cấp khả năng thu hồi từng phiên ngay tại máy chủ. Nếu cần thu hồi tập trung, giới hạn phiên hoặc xem danh sách thiết bị, phải đánh giá riêng cơ chế hỗ trợ các yêu cầu đó. Không suy rằng dùng cookie đã có chữ ký thì bài toán vòng đời session dùng chung đã được giải quyết.

## 2. Xem session như dữ liệu có thẩm quyền, không phải cache tùy ý bỏ

Cache thường có thể mất rồi tính lại từ nguồn gốc. Một session đang đăng nhập thường không thể được dựng lại an toàn chỉ từ một tham chiếu trong yêu cầu. Khi bản ghi mất, ứng dụng không được tự suy ra người dùng là ai và tạo lại trạng thái đăng nhập.

Vì vậy, dù lưu session trong một hệ thống thường được gọi là cache, hãy xác định đây là **kho trạng thái phiên có thẩm quyền**:

- Không tìm thấy bản ghi thì không có session hợp lệ.
- Không đọc được kho thì chưa thể xác định hiệu lực, không phải được phép tin vào bản sao cũ.
- Khóa bị loại bỏ do thiếu bộ nhớ có thể khiến người dùng phải đăng nhập lại. Không được khôi phục xác thực bằng cách giảm yêu cầu kiểm tra.
- Mất dữ liệu sau chuyển đổi máy chủ có thể làm mất phiên; dữ liệu cũ xuất hiện trở lại còn có thể làm đảo ngược một quyết định thu hồi. Cần đánh giá cả hai chiều.

Các dữ liệu như giỏ hàng bền vững, đơn hàng hay tiến độ công việc dài hạn nên nằm trong mô hình dữ liệu riêng. Session có thể giữ một tham chiếu tới chúng, nhưng xóa session không nên đồng nghĩa với mất dữ liệu nghiệp vụ đã được cam kết lưu.

Nguyên tắc xuyên suốt là **mặc định từ chối**: chỉ chấp nhận session khi đã có đủ bằng chứng hiện thời về sự tồn tại, thời hạn và trạng thái được phép sử dụng.

## 3. Hợp đồng dữ liệu và vòng đời

Một bản ghi tối thiểu có thể gồm các trường sau. Tên trường chỉ là gợi ý thiết kế, không phải cấu trúc bắt buộc của mọi framework.

| Trường | Ý nghĩa và lưu ý |
| --- | --- |
| `session_ref` | Khóa tra cứu phía máy chủ; không dùng tên tài khoản làm khóa phiên |
| `subject_ref` | Tham chiếu tới chủ thể đã được xác thực bằng luồng hợp lệ |
| `created_at` | Thời điểm tạo, dùng để giới hạn tuổi thọ tuyệt đối |
| `last_seen_at` | Thời điểm hoạt động đã được kho ghi nhận gần nhất |
| `idle_expires_at` | Hạn do không hoạt động |
| `absolute_expires_at` | Hạn cuối không được kéo dài bằng hoạt động thông thường |
| `revision` | Số phiên bản để phát hiện cập nhật dựa trên dữ liệu cũ |
| `schema_version` | Phiên bản cấu trúc bản ghi, nếu ứng dụng cần hỗ trợ chuyển đổi dữ liệu |

Ở hệ thống thật, tham chiếu gửi cho trình duyệt phải do thành phần tin cậy tạo, khó đoán và được quản lý bằng cơ chế session đã được đánh giá phù hợp. Có thể lưu giá trị dẫn xuất một chiều của tham chiếu trong kho để giảm mức độ lộ lọt từ cơ sở dữ liệu, nhưng việc đó không thay thế bảo vệ cookie và đường truyền. Các chuỗi `fixture-...` trong bài chỉ là nhãn kiểm thử nội bộ, tuyệt đối không phải định dạng tham chiếu để phát hành cho người dùng.

Vòng đời cơ bản:

```text
chưa có session
    |
    | xác thực hợp lệ, tạo bản ghi mới thành công
    v
đang có hiệu lực
    | hoạt động hợp lệ: có thể gia hạn hạn nhàn rỗi trong giới hạn tuyệt đối
    |
    +--> hết hạn nhàn rỗi ------> không còn hiệu lực
    +--> hết hạn tuyệt đối ----> không còn hiệu lực
    +--> đăng xuất/thu hồi ----> không còn hiệu lực
```

Không có nhánh tự chuyển từ “không còn hiệu lực” về “đang có hiệu lực” chỉ do một yêu cầu cũ đến muộn. Muốn có phiên mới, ứng dụng phải đi qua quy trình tạo phiên mới được cho phép.

### Thời hạn phải có ngữ nghĩa rõ

Giả sử bài toán minh họa chọn hạn không hoạt động là 30 phút và tuổi thọ tuyệt đối là 8 giờ. Đây là giả định học tập, không phải khuyến nghị bảo mật áp dụng cho mọi sản phẩm.

Nếu phiên được tạo lúc 09:00:

- Hạn tuyệt đối ban đầu là 17:00 và giữ nguyên trong vòng đời phiên đó.
- Hoạt động được chấp nhận lúc 09:20 có thể đẩy hạn nhàn rỗi đến 09:50.
- Hoạt động được chấp nhận lúc 16:50 chỉ có thể đẩy hạn nhàn rỗi đến 17:00, không phải 17:20.

Điều kiện có hiệu lực tại thời điểm `now` là:

```text
bản ghi tồn tại
và now < idle_expires_at
và now < absolute_expires_at
và mọi điều kiện thu hồi bổ sung đều đạt
```

Tại đúng thời điểm hết hạn, phiên đã không còn hiệu lực. Việc dọn bản ghi hết hạn khỏi kho có thể diễn ra muộn hơn; sự tồn tại vật lý của bản ghi không thay thế kiểm tra thời hạn.

Khi gia hạn:

```text
idle_expires_at mới = min(now + thời_gian_nhàn_rỗi, absolute_expires_at)
```

Dùng thời gian có quy ước chung, chẳng hạn thời điểm UTC lưu dưới dạng số giây. Không so sánh chuỗi giờ địa phương giữa các worker. Trong kho chung, ưu tiên cơ chế thời gian của kho hoặc một chính sách đồng hồ nhất quán. Đồng bộ đồng hồ vẫn quan trọng, nhưng không thay thế điều kiện thời hạn nằm trong thao tác cập nhật nguyên tử.

## 4. Luồng xử lý yêu cầu và trách nhiệm của từng lớp

Một luồng xử lý session nên có các bước rõ ràng:

1. Lấy tham chiếu theo hợp đồng cookie của ứng dụng, kiểm tra định dạng và giới hạn kích thước trước khi tra kho.
2. Đọc trạng thái từ nguồn có thẩm quyền. Không sử dụng thông tin danh tính do phía gọi tự khai để thay cho bản ghi session.
3. Kiểm tra thời hạn, tình trạng thu hồi và phiên bản dữ liệu. Dữ liệu hỏng hoặc cấu trúc không được hỗ trợ phải bị từ chối, không được nhận giá trị mặc định mang quyền.
4. Nếu phiên hợp lệ, xác định chủ thể và kiểm tra quyền của hành động cụ thể bằng nguồn quyền phù hợp.
5. Nếu cần gia hạn hoặc cập nhật session, thực hiện bằng thao tác có điều kiện. Không lưu ngược toàn bộ ảnh chụp session từ đầu yêu cầu một cách vô điều kiện.
6. Chỉ phát hành hoặc cập nhật cookie theo kết quả đã được kho xác nhận.

| Kết quả kiểm tra | Cách xử lý ở tài nguyên cần đăng nhập |
| --- | --- |
| Không có tham chiếu, không có bản ghi hoặc đã hết hạn | Không xác thực người gọi; có thể yêu cầu đăng nhập lại |
| Session còn hiệu lực nhưng thiếu quyền | Từ chối hành động; không biến lỗi quyền thành đăng xuất tùy tiện |
| Kho không sẵn sàng hoặc trả dữ liệu không xác định | Không cấp quyền dựa trên phỏng đoán; phản hồi lỗi tạm thời theo hợp đồng ứng dụng |
| Session và quyền đều hợp lệ | Tiếp tục hành động trong phạm vi quyền đã kiểm tra |

Với API HTTP, thường phân biệt trạng thái cần xác thực, không đủ quyền và dịch vụ tạm thời không sẵn sàng bằng các mã tương ứng như 401, 403 và 503. Giao diện trình duyệt có thể có chuyển hướng đăng nhập. Điều quan trọng là lỗi kho không được biến thành một session hợp lệ hoặc một kết luận sai rằng người dùng đã tự đăng xuất.

Các trang thực sự công khai vẫn có thể phục vụ ở chế độ không có danh tính khi kho lỗi, nếu thiết kế cho phép. Không được dùng chế độ đó để thực hiện hành động cần đăng nhập.

### Đăng xuất và tác vụ nền

Đăng xuất phải vô hiệu hóa trạng thái ở kho chung và xóa cookie ở trình duyệt với đúng thuộc tính liên quan. Chỉ xóa cookie không vô hiệu hóa bản ghi phía máy chủ. Nếu kho lỗi, không báo rằng thu hồi tập trung đã hoàn tất. Có thể xóa cookie cục bộ nhưng cần phân biệt rõ kết quả đó với việc máy chủ đã xác nhận thu hồi.

Thu hồi chỉ bảo đảm cho những lần kiểm tra sau khi thay đổi đã được kho xác nhận và nhìn thấy. Một yêu cầu đã được kiểm tra trước thời điểm thu hồi có thể vẫn đang chạy. Với hành động nhạy cảm, cân nhắc kiểm tra lại trạng thái ngay trước bước cam kết, kết hợp yêu cầu xác thực bổ sung và các ràng buộc nghiệp vụ.

Tác vụ nền không nên giữ một bản sao session rồi coi nó là quyền vĩnh viễn. Tác vụ cần có danh tính thực thi, phạm vi được giao và chính sách kiểm tra quyền riêng. Không chuyển cookie đăng nhập vào hàng đợi chỉ để một worker nền có thể hoạt động thay người dùng.

## 5. Cập nhật đồng thời: tránh ghi đè và tránh làm sống lại phiên

Kho dùng chung giải quyết việc nhìn thấy dữ liệu, nhưng không tự giải quyết mọi xung đột.

Giả sử hai yêu cầu hợp lệ đọc cùng phiên ở `revision = 4`. Yêu cầu thứ nhất cập nhật xong, bản ghi chuyển sang phiên bản 5. Yêu cầu thứ hai không được ghi đè bằng một bản ghi cũ mà không phát hiện thay đổi.

Dùng cập nhật có điều kiện, thường gọi là *compare-and-set* hoặc khóa lạc quan:

```sql
UPDATE sessions
SET last_seen_at = :now,
    idle_expires_at = :new_idle_deadline,
    revision = revision + 1
WHERE session_ref = :session_ref
  AND revision = :expected_revision
  AND idle_expires_at > :now
  AND absolute_expires_at > :now;
```

Thao tác thành công khi đúng một bản ghi bị cập nhật. Với không bản ghi được cập nhật, có thể phiên đã đổi, hết hạn hoặc bị thu hồi. Không coi kết quả này là thành công. Cũng không lập tức tạo lại bản ghi vì “có lẽ cache vừa mất”.

Trường hợp quan trọng khác: một yêu cầu đang xử lý, trong lúc người dùng đăng xuất ở yêu cầu khác. Phần cuối của yêu cầu cũ không được dùng thao tác thêm-hoặc-cập-nhật để ghi lại session vừa xóa. Cập nhật phải đòi hỏi bản ghi vẫn tồn tại, chưa hết hạn và có phiên bản phù hợp. Đó là lý do thao tác gia hạn không nên dùng `upsert`.

### Phạm vi nguyên tử

- Với cơ sở dữ liệu quan hệ, dùng điều kiện `UPDATE`, kiểm tra số hàng bị ảnh hưởng và dùng giao dịch cho các thay đổi cần đi cùng nhau.
- Với kho khóa–giá trị, chọn thao tác nguyên tử hoặc giao dịch do kho hỗ trợ để kiểm tra bản ghi, hạn và phiên bản cùng với việc ghi dữ liệu và TTL.
- Một chuỗi “đọc, sửa ở Python, ghi, đặt TTL” gồm nhiều lệnh độc lập có thể bị yêu cầu khác chen vào. Khóa trong một worker không biến chuỗi đó thành nguyên tử giữa nhiều worker.

Không giữ giao dịch cơ sở dữ liệu mở suốt cả yêu cầu web chỉ để bảo vệ session. Giao dịch dài làm tăng tranh chấp và không giải quyết thay cho việc xác định đúng điểm cần kiểm tra quyền.

### Gia hạn có tiết chế

Ghi `last_seen_at` trên mọi yêu cầu có thể tạo nhiều lượt ghi. Có thể chỉ gia hạn khi hạn nhàn rỗi còn dưới một ngưỡng đã định. Tuy nhiên:

- Kiểm tra hiệu lực và thu hồi vẫn cần đúng theo chính sách đã công bố.
- Không kéo dài tuổi thọ tuyệt đối.
- Phải hiểu độ lệch của “hoạt động gần nhất” nếu chỉ ghi theo khoảng.
- Khi gặp xung đột phiên bản, chỉ đọc lại và thử lại có giới hạn nếu bản ghi mới vẫn hợp lệ. Phiên mất hoặc đã thu hồi thì dừng, không dựng lại từ dữ liệu đã đọc trước đó.

Cập nhật dữ liệu nghiệp vụ có xung đột, chẳng hạn số lượng mặt hàng, nên dùng mô hình lưu trữ và quy tắc đồng thời riêng. Nhét chúng vào một đối tượng session lớn làm mọi thay đổi tranh chấp trên cùng bản ghi.

## 6. Sản phẩm mẫu: hợp đồng lưu session bằng fixture cục bộ

**Bối cảnh và đầu vào:** Nhóm phát triển cần mô tả hợp đồng trước khi viết bộ điều hợp kho dùng chung. Sản phẩm mẫu là một mô-đun Python 3.10 trở lên, chẳng hạn `test_fixture_sessions.py`, gồm lớp dưới đây và hàm kiểm tra ở cuối mục. Ba bản ghi tổng hợp `fixture-expiry`, `fixture-update`, `fixture-cap` lần lượt minh họa biên hết hạn, cập nhật rồi thu hồi và chặn gia hạn tại hạn tuyệt đối. Không có bước đăng nhập, phát hành cookie hoặc kết nối mạng.

Ví dụ dưới đây chỉ biểu diễn ba điều: đọc có kiểm tra hạn, gia hạn có điều kiện và xóa không thể bị thao tác gia hạn tạo lại. Cơ sở dữ liệu SQLite `:memory:` chỉ tồn tại trong một kết nối cục bộ. **Nó không phải kho chung cho nhiều worker**, không có HTTP, cookie hay luồng đăng nhập. Hai đối tượng kho có hai cơ sở dữ liệu độc lập.

Các nhãn đầu vào phải bắt đầu bằng `fixture-`, chỉ dùng làm dữ liệu tổng hợp. Thời gian là số giây nguyên do tình huống kiểm thử cấp, không phải thời gian do người gọi web cung cấp. Một bản triển khai thật cần bộ điều hợp kho chung, quản lý kết nối và thời gian tin cậy phù hợp.

```python
from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class SessionSnapshot:
    session_ref: str
    subject_ref: str
    last_seen_at: int
    idle_expires_at: int
    absolute_expires_at: int
    revision: int


class FixtureSessionStore:
    """Mô hình cục bộ, dữ liệu giả; không dùng làm middleware xác thực."""

    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute(
            """
            CREATE TABLE sessions (
                session_ref TEXT PRIMARY KEY,
                subject_ref TEXT NOT NULL,
                last_seen_at INTEGER NOT NULL,
                idle_expires_at INTEGER NOT NULL,
                absolute_expires_at INTEGER NOT NULL,
                revision INTEGER NOT NULL,
                CHECK (last_seen_at <= idle_expires_at),
                CHECK (idle_expires_at <= absolute_expires_at),
                CHECK (revision >= 1)
            )
            """
        )

    @staticmethod
    def _fixture_ref(value: str) -> None:
        if not value.startswith("fixture-"):
            raise ValueError("Chỉ nhận nhãn fixture tổng hợp")

    @staticmethod
    def _clock(now: int) -> None:
        if type(now) is not int or now < 0:
            raise ValueError("Thời điểm fixture phải là số giây nguyên không âm")

    def create_fixture(
        self,
        session_ref: str,
        subject_ref: str,
        *,
        now: int,
        idle_seconds: int,
        absolute_seconds: int,
    ) -> None:
        self._fixture_ref(session_ref)
        self._fixture_ref(subject_ref)
        self._clock(now)
        if idle_seconds <= 0 or absolute_seconds <= 0:
            raise ValueError("Thời hạn phải dương")
        absolute_end = now + absolute_seconds
        idle_end = min(now + idle_seconds, absolute_end)
        # INSERT thông thường: không thay thế một bản ghi đã có.
        with self.db:
            self.db.execute(
                """
                INSERT INTO sessions
                    (session_ref, subject_ref, last_seen_at,
                     idle_expires_at, absolute_expires_at, revision)
                VALUES (?, ?, ?, ?, ?, 1)
                """,
                (session_ref, subject_ref, now, idle_end, absolute_end),
            )

    def load_valid(
        self, session_ref: str, *, now: int
    ) -> SessionSnapshot | None:
        self._fixture_ref(session_ref)
        self._clock(now)
        row = self.db.execute(
            """
            SELECT session_ref, subject_ref, last_seen_at,
                   idle_expires_at, absolute_expires_at, revision
            FROM sessions
            WHERE session_ref = ?
              AND last_seen_at <= ?
              AND idle_expires_at > ?
              AND absolute_expires_at > ?
            """,
            (session_ref, now, now, now),
        ).fetchone()
        if row is None:
            return None
        return SessionSnapshot(**dict(row))

    def touch(
        self,
        session_ref: str,
        *,
        expected_revision: int,
        now: int,
        idle_seconds: int,
    ) -> bool:
        self._fixture_ref(session_ref)
        self._clock(now)
        if expected_revision < 1 or idle_seconds <= 0:
            raise ValueError("Phiên bản và thời hạn phải dương")
        with self.db:
            result = self.db.execute(
                """
                UPDATE sessions
                SET last_seen_at = ?,
                    idle_expires_at = min(?, absolute_expires_at),
                    revision = revision + 1
                WHERE session_ref = ?
                  AND revision = ?
                  AND last_seen_at <= ?
                  AND idle_expires_at > ?
                  AND absolute_expires_at > ?
                """,
                (
                    now, now + idle_seconds, session_ref,
                    expected_revision, now, now, now,
                ),
            )
            return result.rowcount == 1

    def revoke(self, session_ref: str) -> bool:
        self._fixture_ref(session_ref)
        with self.db:
            result = self.db.execute(
                "DELETE FROM sessions WHERE session_ref = ?",
                (session_ref,),
            )
            return result.rowcount == 1

    def close(self) -> None:
        self.db.close()
```

### Đọc mô hình đúng phạm vi

- `create_fixture` chỉ nạp tình huống học tập, không chứng minh một người dùng đã đăng nhập. Nó không phải chức năng tạo session của sản phẩm.
- Tham số SQL được truyền riêng, không ghép nhãn vào câu lệnh.
- `load_valid` không trả bản ghi đã hết hạn, kể cả bản ghi đó chưa bị xóa vật lý. Kiểm tra `last_seen_at <= now` khiến mô hình không tiếp tục chấp nhận khi đồng hồ fixture bị lùi về trước lần ghi gần nhất.
- `touch` không có nhánh chèn mới. Bản ghi bị xóa vẫn bị xóa; phiên bản cũ không ghi đè phiên bản mới.
- Mô hình luôn dùng một khoảng gia hạn cố định cho cùng chính sách. Khi đổi chính sách thời hạn, phải xác định riêng có được rút ngắn hay kéo dài các phiên hiện tại hay không.
- Kết quả `False` của `touch` chỉ nói rằng không đáp ứng điều kiện cập nhật. Muốn phân loại lỗi chi tiết cần bước đọc hiện thời phù hợp, không được tiếp tục dùng ảnh chụp cũ để cho phép hành động.
- `revoke` trả `False` nếu không còn bản ghi. Ở tầng nghiệp vụ, trạng thái “không tồn tại” vẫn đạt mục tiêu không còn phiên hoạt động; không cần tạo lại bản ghi để báo thành công.
- Việc chọn và đọc một bản ghi không khóa trạng thái đó suốt phần còn lại của yêu cầu. Mô hình không hứa hẹn hủy các công việc đã được chấp nhận trước lúc thu hồi.

Bản triển khai có nhiều worker phải giữ được các tính chất này trên **một kho thật sự dùng chung**. Không chỉ thay tên lớp rồi tiếp tục dùng `:memory:` hoặc một kết nối được chia sẻ sai cách giữa các tiến trình.

### Kịch bản đầu-cuối và đầu ra mong đợi

Các đoạn dưới là ví dụ kiểm thử cục bộ để đọc và tự đối chiếu. Chúng chỉ thao tác trên fixture trong bộ nhớ, không mô phỏng lưu lượng tới một dịch vụ thật và không dùng thông tin xác thực thật.

| Bước trong kịch bản | Dữ kiện và đầu ra cần có |
| --- | --- |
| 1. Nạp rồi đọc `fixture-expiry` | Tạo tại giây 0, hạn nhàn rỗi 10, hạn tuyệt đối 25; đọc ở giây 9 có bản ghi, ở giây 10 là `None` |
| 2. Nạp rồi cập nhật `fixture-update` | Hai ảnh chụp ở giây 5 cùng phiên bản 1; lần gia hạn thứ nhất thành công, lần ghi thứ hai bằng phiên bản 1 trả `False` |
| 3. Thu hồi `fixture-update` | Đọc phiên bản hiện thời, xóa bản ghi, rồi gia hạn từ ảnh chụp cũ trả `False`; lần đọc sau là `None` |
| 4. Nạp rồi gia hạn `fixture-cap` | Tạo tại giây 0, hạn nhàn rỗi 20, hạn tuyệt đối 25; gia hạn ở giây 18 với khoảng 10 chỉ đưa hạn mới đến 25, đọc tại giây 25 là `None` |

Hàm kiểm tra bên dưới kết thúc bằng đóng kết nối trong `finally`. Đầu ra mong đợi là toàn bộ khẳng định đều đạt; hàm không in dữ liệu và không tạo tệp cơ sở dữ liệu. Nhánh biên thu hồi ở bước 3 phải giữ bản ghi ở trạng thái không tồn tại, không chỉ báo lỗi phiên bản rồi âm thầm chèn lại.

### Kiểm tra bằng dữ liệu giả

```python
# Đặt cùng mô-đun với FixtureSessionStore khi dùng làm bài kiểm thử cục bộ.
# Không có kết nối mạng, trình duyệt hoặc thông tin đăng nhập thật.
def test_local_session_contract() -> None:
    store = FixtureSessionStore()
    try:
        store.create_fixture(
            "fixture-expiry", "fixture-user-a",
            now=0, idle_seconds=10, absolute_seconds=25,
        )
        assert store.load_valid("fixture-expiry", now=9) is not None
        assert store.load_valid("fixture-expiry", now=10) is None

        store.create_fixture(
            "fixture-update", "fixture-user-b",
            now=0, idle_seconds=10, absolute_seconds=25,
        )
        first = store.load_valid("fixture-update", now=5)
        second = store.load_valid("fixture-update", now=5)
        assert first is not None and second is not None
        assert store.touch(
            "fixture-update", expected_revision=first.revision,
            now=5, idle_seconds=10,
        )
        assert not store.touch(
            "fixture-update", expected_revision=second.revision,
            now=6, idle_seconds=10,
        )

        current = store.load_valid("fixture-update", now=6)
        assert current is not None
        assert store.revoke("fixture-update")
        assert not store.touch(
            "fixture-update", expected_revision=current.revision,
            now=6, idle_seconds=10,
        )
        assert store.load_valid("fixture-update", now=6) is None

        store.create_fixture(
            "fixture-cap", "fixture-user-c",
            now=0, idle_seconds=20, absolute_seconds=25,
        )
        before = store.load_valid("fixture-cap", now=18)
        assert before is not None
        assert store.touch(
            "fixture-cap", expected_revision=before.revision,
            now=18, idle_seconds=10,
        )
        after = store.load_valid("fixture-cap", now=24)
        assert after is not None
        assert after.idle_expires_at == 25
        assert after.absolute_expires_at == 25
        assert store.load_valid("fixture-cap", now=25) is None
    finally:
        store.close()
```

### Giải thích kết quả

Tình huống 1 dùng so sánh nghiêm ngặt `deadline > now`, nên phiên đã hết hạn tại giây 10. Tình huống 2 thất bại ở lần ghi thứ hai vì phiên bản đã thay đổi. Tình huống 3 không chèn dữ liệu nên việc xóa được giữ nguyên. Tình huống 4 lấy giá trị nhỏ hơn giữa 28 và 25, vì hoạt động không được vượt tuổi thọ tuyệt đối.

Đây là kiểm tra hợp đồng theo thứ tự gọi, không chứng minh một bộ điều hợp kho phân tán đã đúng. Khi triển khai bộ điều hợp thật, cần kiểm thử tích hợp trong môi trường cô lập với nhiều tiến trình cùng dùng một kho thử nghiệm và các tình huống đồng thời được điều phối xác định. Không đưa tài khoản, cookie hoặc dữ liệu của hệ thống thật vào bộ kiểm thử.

## 7. Chọn và cấu hình kho chung

### Cơ sở dữ liệu quan hệ

Ưu điểm là các ràng buộc, cập nhật có điều kiện, giao dịch và cơ chế vận hành thường đã có trong ứng dụng. Nhược điểm là tần suất tra cứu và gia hạn có thể tăng đáng kể số lượt truy cập.

Những điểm cần thiết kế:

- Khóa duy nhất cho tham chiếu session; chỉ mục phục vụ dọn hết hạn nếu cần.
- Điều kiện thời hạn và thu hồi ở phía truy vấn hoặc giao dịch, không chỉ trong đối tượng Python.
- Dọn bản ghi hết hạn theo lô nhỏ, có giới hạn để tránh khóa lâu.
- Ngân sách kết nối và thời gian chờ theo tổng số worker của mọi bản sao.

Nếu mỗi worker có pool tối đa `P` kết nối và tổng cộng có `W` worker, riêng ứng dụng có thể cần tới `W × P` kết nối, chưa tính tác vụ nền, triển khai chồng phiên bản và công cụ vận hành. Tăng worker mà không tính lại ngân sách này dễ làm kho quá tải.

### Kho khóa–giá trị, chẳng hạn Redis

Kho kiểu này phù hợp với tra cứu theo khóa và quản lý thời gian sống. Tuy nhiên, cần phân biệt **TTL vật lý của khóa** với **hạn hợp lệ của session**:

- TTL giúp tự dọn và giới hạn thời gian tồn tại, nhưng ứng dụng vẫn nên có hợp đồng rõ về hạn nhàn rỗi và hạn tuyệt đối.
- Đặt lại TTL không được vô tình kéo dài tuổi thọ tuyệt đối.
- Ghi payload mà quên TTL có thể tạo phiên sống quá lâu. Đặt TTL và cập nhật payload phải nằm trong thao tác được thiết kế nguyên tử.
- Chính sách loại bỏ khóa do thiếu bộ nhớ ảnh hưởng trực tiếp tới trải nghiệm đăng nhập. Cần dự phòng dung lượng và giám sát, không chỉ đếm số khóa.
- Đọc bản sao có độ trễ có thể thấy trạng thái cũ sau thu hồi. Đường kiểm tra xác thực cần mức nhất quán đáp ứng cam kết thu hồi của ứng dụng.

Cấu hình độ bền, sao chép và chuyển đổi khi lỗi quyết định trạng thái nào có thể bị mất hoặc xuất hiện lại sau sự cố. Không hứa “đăng xuất ngay trên mọi worker” nếu đường đọc hoặc cơ chế phục hồi vẫn cho phép dữ liệu cũ được dùng.

### Không dùng đối tượng Python tùy ý làm định dạng lưu

Ưu tiên cấu trúc dữ liệu đơn giản có lược đồ, giới hạn kích thước và kiểm tra kiểu. Không dùng định dạng giải tuần tự có thể khởi tạo đối tượng hoặc chạy hành vi tùy ý để nạp payload session. Khi đổi lược đồ, định nghĩa rõ phiên bản nào còn được hỗ trợ. Nếu không thể chuyển đổi an toàn, yêu cầu xác thực lại thay vì tự lấp trường quyền còn thiếu.

## 8. Cookie, thay tham chiếu và thu hồi tập trung

Dù kho chung đúng, lớp giao tiếp với trình duyệt vẫn phải bảo vệ tham chiếu session:

- Truyền qua HTTPS; dùng thuộc tính cookie `Secure` phù hợp.
- Dùng `HttpOnly` cho cookie mà mã phía trình duyệt không cần đọc.
- Chọn `SameSite`, `Path` và `Domain` theo luồng sử dụng thực tế, giữ phạm vi hẹp cần thiết. Các luồng qua nhiều site cần được đánh giá riêng.
- Đồng bộ hạn cookie với vòng đời phía máy chủ, nhưng luôn coi kiểm tra phía máy chủ là bắt buộc. Cookie còn đó không chứng minh session còn hiệu lực.
- Bảo vệ các thao tác thay đổi trạng thái trước yêu cầu không được người dùng chủ động cho phép. `SameSite` không thay thế toàn bộ thiết kế chống CSRF.
- Không đưa tham chiếu session vào URL, log, thông báo lỗi hoặc hệ thống phân tích hành vi.

Khi hoàn tất đăng nhập hoặc khi mức đặc quyền thay đổi theo chính sách, ứng dụng nên thay tham chiếu bằng cơ chế vòng đời của framework hoặc thành phần session tin cậy. Trình tự cần bảo đảm trạng thái cũ bị vô hiệu hóa, trạng thái mới được lưu thành công và cookie được phát hành theo kết quả đã xác nhận. Nếu thao tác gồm nhiều bản ghi, dùng giao dịch hoặc cơ chế nguyên tử phù hợp. Cần xác định cách xử lý yêu cầu đang chạy thay vì âm thầm giữ cả hai tham chiếu có hiệu lực vô thời hạn.

### Thu hồi một phiên và thu hồi mọi phiên

Xóa một bản ghi phù hợp với thu hồi một phiên. Thu hồi toàn bộ phiên của một tài khoản cần thêm thiết kế, chẳng hạn:

- Một chỉ mục quan hệ từ tài khoản tới các phiên để thu hồi theo nhóm trong phạm vi giao dịch phù hợp.
- Một số thế hệ hoặc mốc thu hồi của tài khoản, được session ghi nhận và được so sánh với giá trị có thẩm quyền ở mỗi lần kiểm tra theo chính sách.

Chỉ lưu “thế hệ của tài khoản lúc đăng nhập” bên trong session mà không đối chiếu với trạng thái hiện thời thì không có tác dụng thu hồi. Nếu cache mốc thu hồi ở từng worker, thời gian cache sẽ trở thành độ trễ thu hồi. Phải công bố và đánh giá độ trễ đó, không gọi nó là thu hồi tức thời.

Cũng không nên giữ danh sách quyền trong session quá lâu nếu quyền có thể đổi. Việc phiên còn hiệu lực chỉ trả lời một phần câu hỏi về danh tính, không tự cho phép mọi hành động về sau.

## 9. Tích hợp vào ứng dụng WSGI hoặc ASGI

Đặt xử lý session ở lớp dùng chung của ứng dụng, chẳng hạn middleware hoặc dependency của framework, để các đường xử lý cần đăng nhập không tự triển khai quy tắc khác nhau. Cấu hình phải nhất quán giữa các bản sao: kho nào, namespace nào, chính sách thời hạn nào và phiên bản dữ liệu nào được chấp nhận.

Với worker WSGI, bộ điều hợp đồng bộ cần thời gian chờ hữu hạn cho kết nối và truy vấn. Với ứng dụng ASGI, thao tác I/O chặn có thể làm nghẽn vòng lặp sự kiện; dùng trình điều khiển bất đồng bộ phù hợp hoặc cơ chế tách I/O chặn được framework hỗ trợ. Đổi cú pháp hàm thành `async def` không tự làm trình điều khiển đồng bộ trở thành không chặn.

Quản lý pool theo vòng đời worker. Không giả định kết nối mạng đã mở trước lúc tạo tiến trình có thể được nhiều worker kế thừa và dùng chung an toàn. Khởi tạo, kiểm tra và đóng tài nguyên theo hướng dẫn của máy chủ ứng dụng và trình điều khiển đang dùng.

Tách namespace giữa phát triển, kiểm thử và sản xuất. Khi hai ứng dụng cùng dùng một hệ thống lưu trữ, không để khóa session của chúng vô tình giao nhau. Phân quyền kết nối với phạm vi tối thiểu, bảo vệ đường truyền và quản lý bí mật kết nối bằng cơ chế cấu hình thích hợp, không ghi chúng vào mã nguồn hoặc tài liệu học tập.

Trong lúc triển khai nhiều phiên bản ứng dụng cùng tồn tại, cả hai phải đọc được lược đồ session được phép dùng trong khoảng chuyển tiếp. Nếu thay đổi không tương thích, lập kế hoạch yêu cầu đăng nhập lại có chủ đích. Không để từng worker tự diễn giải payload theo một cách khác nhau.

## 10. Khi kho session chậm hoặc không sẵn sàng

Thiết kế chế độ lỗi trước khi hệ thống gặp sự cố:

1. Đặt thời gian chờ hữu hạn. Một yêu cầu không nên giữ worker vô thời hạn trong lúc chờ kho.
2. Giới hạn số lần thử lại. Thử lại đồng loạt có thể làm một kho đang chậm càng quá tải.
3. Phân biệt không tìm thấy, hết hạn, xung đột phiên bản và lỗi hạ tầng trong nội bộ. Không cần tiết lộ chi tiết nhận dạng ra phản hồi công khai.
4. Khi chưa kiểm tra được session, không cho phép hành động cần xác thực. Có thể trả lỗi tạm thời thay vì buộc mọi người đăng nhập lại trong một sự cố ngắn.
5. Với thao tác tạo mới hoặc thay tham chiếu có kết quả chưa chắc chắn do mất kết nối, không tự phát hành cookie rồi hy vọng dữ liệu đã được lưu. Thiết kế kết quả xác nhận và cách xử lý lặp cho từng thao tác.

Cache cục bộ “phiên hợp lệ” có thể giảm lượt đọc nhưng đồng thời tạo một cửa sổ mà worker chưa thấy thu hồi. Nếu yêu cầu sản phẩm là kiểm tra trạng thái hiện thời mỗi lần, không dùng cache này làm đường dự phòng khi kho hỏng. Việc lưu tạm dữ liệu không nhạy cảm cho hiển thị là quyết định khác với việc cache quyết định xác thực.

Phục hồi từ bản sao lưu cũng cần chính sách vòng đời. Một bản sao lưu cũ có thể chứa phiên đã bị thu hồi sau thời điểm sao lưu. Cần cơ chế vô hiệu hóa những phiên được phục hồi không còn đáng tin, chẳng hạn thay thế thế hệ phiên được kiểm tra tập trung và yêu cầu đăng nhập lại theo kế hoạch. Không chỉ khôi phục bảng rồi coi tất cả phiên còn hạn trong bản sao là hợp lệ.

## 11. Quan sát và tiêu chí nghiệm thu

Theo dõi tối thiểu:

- Độ trễ và tỷ lệ lỗi đọc, gia hạn, tạo mới, thu hồi.
- Số lần hết hạn, không tìm thấy và xung đột phiên bản, tách khỏi lỗi kho.
- Số kết nối đang dùng, số lượt chờ pool, dung lượng và số khóa bị loại bỏ nếu kho có cơ chế đó.
- Tỷ lệ đăng nhập lại tăng bất thường sau triển khai hoặc chuyển đổi kho.

Log nên ghi loại sự kiện, mã lỗi nội bộ, mã tương quan yêu cầu và định danh worker cần thiết. Không ghi cookie, tham chiếu session thô, payload đầy đủ hoặc bí mật kết nối. Không dùng tham chiếu session làm nhãn metric có số lượng giá trị không giới hạn. Các log và công cụ hỗ trợ cũng cần giới hạn người được xem.

Bộ kiểm thử nghiệm thu trong môi trường cô lập nên bao phủ các tính chất sau:

| Tính chất cần chứng minh | Kết quả mong đợi |
| --- | --- |
| Hai worker dùng cùng kho fixture tích hợp | Worker sau đọc được trạng thái hợp lệ do worker trước đã cam kết |
| Worker bị dừng rồi khởi động lại | Không phụ thuộc bộ nhớ tiến trình cũ; kiểm tra lại qua kho chung |
| Đọc tại đúng hạn nhàn rỗi hoặc tuyệt đối | Từ chối phiên |
| Gia hạn khi gần hạn tuyệt đối | Không vượt hạn tuyệt đối |
| Hai cập nhật từ cùng phiên bản | Không ghi đè âm thầm; xử lý được kết quả xung đột |
| Gia hạn từ ảnh chụp đã cũ sau thu hồi | Không tạo lại phiên |
| Kho không sẵn sàng | Không tự cấp danh tính, không chấp nhận bản sao lỗi thời làm dự phòng |
| Payload sai kiểu hoặc lược đồ không hỗ trợ | Không tạo quyền mặc định |
| Thu hồi toàn bộ phiên nếu sản phẩm yêu cầu | Mọi đường kiểm tra liên quan cùng áp dụng trạng thái thu hồi |
| Chuyển đổi hoặc phục hồi kho | Không chấp nhận lại phiên đã bị vô hiệu hóa ngoài chính sách |

Các kiểm thử nhiều worker phải dùng kho thử nghiệm riêng, nhãn tổng hợp và thời gian được kiểm soát. Không dùng môi trường thật làm nơi thử hành vi vòng đời. Kết quả của mô hình SQLite trong bài chỉ là nền tảng để hiểu điều kiện, không thay thế bằng chứng tích hợp của bộ điều hợp dùng trong sản phẩm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `dict` riêng rồi ghim người dùng vào worker | Đổi tuyến hoặc khởi động lại làm mất trạng thái; thu hồi không đồng bộ | Dùng cùng một kho có thẩm quyền cho mọi worker; nghiệm thu việc đọc sau khi đổi worker |
| Kho lỗi thì tin ảnh chụp “vừa hợp lệ” trong worker | Không biết ảnh chụp đã bị thu hồi hay chưa nhưng vẫn cấp danh tính | Từ chối hành động cần xác thực, trả lỗi tạm thời theo hợp đồng; không dùng cache cục bộ làm đường dự phòng |
| Chấp nhận bản ghi còn trên đĩa tại đúng hạn hết hiệu lực | Nhầm dọn dữ liệu với kiểm tra hạn, khiến phiên được dùng quá thời hạn | Kiểm tra cả hai điều kiện `now < idle_expires_at` và `now < absolute_expires_at` ngay trên đường đọc/cập nhật |
| Lưu lại toàn bộ snapshot bằng `upsert` sau xử lý | Snapshot cũ ghi đè cập nhật khác hoặc tạo lại phiên đã thu hồi | Dùng `UPDATE` có điều kiện tồn tại, phiên bản và thời hạn; chỉ thành công khi đúng một hàng đổi, không chèn khi thất bại |
| Đăng xuất chỉ xóa cookie rồi báo hoàn tất | Bản ghi có thẩm quyền vẫn tồn tại hoặc chưa xác nhận được kết quả xóa | Thu hồi ở kho chung và kiểm tra xác nhận; xóa cookie đúng phạm vi, báo riêng nếu chỉ hoàn tất phần cục bộ |

## Bài thực hành

Mỗi bài là một ca độc lập; chỉ lập bảng hoặc viết khẳng định trên dữ liệu tổng hợp, không dùng tài khoản, token, dịch vụ hay lưu lượng thật.

1. **Tính hiệu lực:** `fixture-a` được tạo tại giây 0, khoảng nhàn rỗi 12 giây, tuổi thọ tuyệt đối 40 giây, chưa gia hạn. Lập bảng kết quả `load_valid` tại giây 11, 12, 13 và giải thích việc bản ghi chưa được dọn có đổi kết quả không.
2. **Theo dõi cập nhật đồng thời:** `fixture-b` được tạo tại giây 100, khoảng nhàn rỗi 20, tuổi thọ tuyệt đối 60; hai ảnh chụp ở giây 105 cùng có phiên bản 1. A gia hạn tại 106 với khoảng 20; B gia hạn tại 107 bằng phiên bản cũ, cũng với khoảng 20. Ghi kết quả hai lần cập nhật và bộ `(revision, last_seen_at, idle_expires_at, absolute_expires_at)` sau đó.
3. **Giữ kết quả thu hồi:** `fixture-c` được tạo tại giây 0, khoảng nhàn rỗi 15, tuổi thọ tuyệt đối 20. Ảnh chụp tại giây 4 có phiên bản 1; bản ghi bị thu hồi ngay sau đó. Ghi khẳng định mong đợi cho gia hạn ở giây 5 bằng ảnh chụp ấy và lần đọc tại giây 5; nêu vì sao không được gọi lại `create_fixture` để “sửa” kết quả.
4. **Thiết kế tiêu chí nhiều worker:** Trong một bản thiết kế có A và B cùng đọc kho có thẩm quyền, nhóm cần xét ba ca: A đã xác nhận thu hồi trước lần kiểm tra mới của B; kho hết thời gian chờ; payload có `schema_version` không được hỗ trợ. Lập bảng ba dòng gồm kết quả cho hành động cần đăng nhập và bằng chứng nghiệm thu phải có. Nêu một giới hạn khiến mẫu SQLite trong bài chưa chứng minh được tiêu chí nhiều worker.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Giây 11 trả snapshot; giây 12 và 13 trả `None`, vì điều kiện hạn dùng so sánh nghiêm ngặt. Bản ghi chưa dọn vẫn không hợp lệ; dọn chỉ giải phóng tài nguyên.
2. A trả `True`, B trả `False`; trạng thái cuối là `(2, 106, 126, 160)`. A tăng phiên bản và đặt hạn thành `min(106 + 20, 160)`; B không khớp phiên bản nên không đổi bất kỳ trường nào.
3. Hai khẳng định là `touch` trả `False` và `load_valid` trả `None`. Sau xóa không còn hàng đáp ứng `UPDATE`; gọi lại hàm tạo fixture sẽ làm thay đổi tình huống và phá tính chất thu hồi cần chứng minh. Trong sản phẩm, chỉ quy trình tạo phiên mới được cho phép mới có thể tạo trạng thái mới.
4. Bảng nghiệm thu có thể là:

   | Ca | Kết quả cần có | Bằng chứng cần có trên fixture cô lập |
   | --- | --- | --- |
   | Thu hồi đã xác nhận | B không xác thực từ phiên ấy | Ghi nhận thứ tự cam kết thu hồi trước lần kiểm tra mới của B và kết quả đọc không có phiên hợp lệ |
   | Kho hết thời gian chờ | Không cho hành động cần đăng nhập; trả lỗi tạm thời theo hợp đồng | Kết quả lỗi có giới hạn thời gian, không đi qua nhánh chấp nhận snapshot cũ |
   | Lược đồ không hỗ trợ | Không cấp danh tính hay quyền mặc định | Kết quả giải mã/kiểm tra lược đồ bị từ chối trước khi gọi phần hành động |

   Hai đối tượng `FixtureSessionStore` có hai kho `:memory:` riêng, nên mẫu chỉ minh họa hợp đồng trong một kết nối. Nó không cung cấp bằng chứng về chia sẻ giữa tiến trình, nhất quán sao chép hoặc thu hồi sau chuyển đổi kho.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sticky session không thay thế kho session dùng chung?
2. TTL dọn khóa khác gì với hạn hiệu lực mà ứng dụng kiểm tra?
3. Session còn hiệu lực có tự cho phép mọi hành động của tài khoản không?
4. Vì sao khôi phục bản sao lưu session cũ cần thêm chính sách vô hiệu hóa?
5. Vì sao đặt hàm truy vấn đồng bộ bên trong `async def` chưa đủ cho ứng dụng ASGI?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Ghim tuyến chỉ ưu tiên cùng worker, không giữ được bộ nhớ khi worker dừng và không bảo đảm mọi lần kiểm tra thấy quyết định thu hồi. Nguồn chung mới tách tính đúng đắn khỏi việc định tuyến.
2. TTL phục vụ vòng đời vật lý của khóa; hạn hiệu lực là điều kiện chấp nhận bản ghi. Dọn có thể muộn, còn gia hạn TTL không được vượt tuổi thọ tuyệt đối.
3. Không. Session góp phần xác định danh tính; quyền của từng hành động vẫn phải được kiểm tra theo trạng thái và chính sách hiện thời.
4. Bản sao có thể chứa phiên đã bị thu hồi sau thời điểm sao lưu. Cần chính sách như thế hệ phiên có thẩm quyền và yêu cầu đăng nhập lại để không chấp nhận lại dữ liệu không còn đáng tin.
5. Cú pháp bất đồng bộ không đổi đặc tính I/O của trình điều khiển. Truy vấn chặn vẫn giữ vòng lặp sự kiện; cần trình điều khiển bất đồng bộ hoặc cách tách I/O chặn được framework hỗ trợ.

</details>

## Checklist trước khi xuất bản

Trước khi tăng số worker, nhóm phát triển nên trả lời bằng cấu hình và kiểm thử cụ thể:

- [ ] Xác nhận cấu hình mọi worker đọc cùng nguồn session có thẩm quyền và cùng namespace của môi trường.
- [ ] Ghi nhận kết quả từ chối tại đúng hạn nhàn rỗi và hạn tuyệt đối, kể cả bản ghi chưa được dọn.
- [ ] Kiểm chứng gia hạn nguyên tử, kiểm tra phiên bản và không chèn lại bản ghi sau thu hồi trên fixture cô lập.
- [ ] Xác định kết quả xác nhận cho đăng xuất, thay tham chiếu và thu hồi toàn bộ phiên nếu tính năng này được yêu cầu.
- [ ] Kiểm tra đường lỗi kho từ chối hành động cần đăng nhập, không dùng snapshot cũ để cấp quyền.
- [ ] Đối chiếu chính sách sao chép và phục hồi với cam kết thu hồi; có quy tắc vô hiệu hóa dữ liệu phục hồi không còn đáng tin.
- [ ] Rà cookie, payload, log và nhãn metric để không chứa bí mật hay tham chiếu session thô không cần thiết.
- [ ] Tính ngân sách pool theo toàn bộ worker, đặt thời gian chờ hữu hạn và chọn trình điều khiển phù hợp WSGI hoặc ASGI.

## Tổng kết

Điểm cốt lõi là tách **nơi chạy mã** khỏi **nơi quyết định trạng thái phiên**. Worker có thể được thêm, bớt và khởi động lại; nguồn session dùng chung phải giữ cùng một quy tắc về tồn tại, thời hạn và thu hồi. Tính đúng đắn đến từ hợp đồng vòng đời và thao tác có điều kiện, không chỉ từ việc đưa một đối tượng Python vào một hệ thống lưu trữ khác.

## Tài liệu tham khảo

- [Django: How to use sessions](https://docs.djangoproject.com/en/stable/topics/http/sessions/)
  Tra cứu session phía máy chủ, lựa chọn backend, giới hạn của local-memory cache và vòng đời session trong framework.
- [Redis: Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/)
  Tra cứu giao dịch và kiểm soát cập nhật đồng thời khi xây dựng bộ điều hợp kho khóa–giá trị dùng chung.
- [Python: sqlite3 — DB-API 2.0 interface for SQLite databases](https://docs.python.org/3/library/sqlite3.html)
  Tra cứu kết nối `:memory:`, truyền tham số SQL, giao dịch và đóng kết nối của mô hình fixture trong bài.
