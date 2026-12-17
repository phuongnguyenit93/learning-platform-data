# Xác định nguồn được phép, điều khoản, robots policy, tài khoản và phạm vi truy cập

> **Trọng tâm bài học:** xác định bằng chứng cho phép và chuyển phạm vi đã duyệt thành điều kiện kiểm tra trước khi ứng dụng Python đọc dữ liệu. **Nguyên tắc cốt lõi:** quyền phải đủ rõ ở mọi lớp, chỉ dùng quyền tối thiểu và dừng khi bị từ chối hoặc chưa đủ căn cứ; khả năng truy cập kỹ thuật không tạo ra quyền sử dụng.

## Mục tiêu học tập

- Phân biệt quyền sử dụng nguồn, điều khoản, robots policy, xác thực và phân quyền bằng các tình huống cụ thể.
- Lập hồ sơ nguồn nêu rõ phương thức, đường dẫn, vai trò, trường dữ liệu, hạn mức và điều kiện dừng.
- Áp dụng quyền tối thiểu khi chuyển một công cụ Python thành tác vụ nền hoặc dịch vụ web.
- Dự đoán quyết định `ALLOW_MOCK`, `DENY` hoặc `REVIEW` của bộ kiểm tra chính sách giả lập cục bộ.
- Thiết kế cách dừng và báo cáo không chứa bí mật khi kế hoạch vượt phạm vi hoặc chính sách chưa rõ.

Một ứng dụng Python đọc dữ liệu web có thể chạy đúng về mặt kỹ thuật nhưng vẫn sai về phạm vi được phép. Trang mở được trong trình duyệt không có nghĩa là được tự động thu thập; đăng nhập thành công không có nghĩa là tài khoản được dùng cho mọi tác vụ. Trước khi chọn thư viện HTTP, trình duyệt tự động hay tác vụ nền, cần trả lời câu hỏi: **ai cho phép ứng dụng làm gì, với dữ liệu nào và dưới những điều kiện nào?**

Bài này thuộc chương **Dữ liệu web và trình duyệt** của nội dung xây dựng và phát hành ứng dụng Python. Trọng tâm là thiết lập ranh giới cho một công cụ dòng lệnh, dịch vụ web hoặc tác vụ nền trước khi viết phần truy cập nguồn. Những ranh giới này phải tiếp tục có hiệu lực khi ứng dụng được đóng gói, chạy theo lịch hoặc chuyển sang môi trường triển khai.

Sau bài học, người học có thể lập hồ sơ nguồn, phân biệt các lớp chính sách, giới hạn quyền của tài khoản và xác định khi nào phải dừng. Mọi ví dụ thực hành bên dưới đều là **chính sách giả lập cục bộ**, không gửi yêu cầu tới website hay tài khoản bên ngoài.

## 1. Chọn nguồn trước, chọn công cụ sau

### 1.1. Nguồn được phép là một lựa chọn có bằng chứng

Một nguồn phù hợp cần có cả giá trị sử dụng lẫn căn cứ cho cách sử dụng dự kiến. Với mỗi nguồn, cần xác định:

- Đơn vị cung cấp hoặc chủ sở hữu chịu trách nhiệm về dữ liệu.
- Kênh cung cấp chính thức: API, tệp xuất, kho dữ liệu, trang công khai hoặc hệ thống nội bộ đã được phê duyệt.
- Căn cứ cho tác vụ cụ thể: tài liệu cho phép, giấy phép dữ liệu, thỏa thuận hoặc phê duyệt nội bộ của người có thẩm quyền.
- Những giới hạn đi kèm: đối tượng dữ liệu, mục đích, tài khoản, phương thức truy cập, tần suất, thời hạn lưu và quyền chia sẻ lại.

Không thay thế bằng chứng bằng nhận xét như “ai cũng xem được”, “không thấy bị chặn” hoặc “chỉ lấy ít dữ liệu”. Một lần chạy nhỏ vẫn phải nằm trong phạm vi được phép.

Ví dụ, nhóm phát triển cần cập nhật danh mục sản phẩm cho một ứng dụng Python. Nếu nhà cung cấp có tệp xuất chính thức dành cho khách hàng hoặc API phù hợp với quyền của nhóm, nên đánh giá kênh đó trước khi định tự động đọc giao diện web. Việc chọn API không tự giải quyết mọi vấn đề về quyền; vẫn phải kiểm tra tài khoản, quyền trên dữ liệu và điều kiện sử dụng API.

### 1.2. Thứ tự đánh giá nguồn

| Lựa chọn | Điều cần xác minh | Cách xử lý khi chưa rõ |
|---|---|---|
| Dữ liệu mẫu do nhóm tự tạo | Không chứa dữ liệu thật hoặc thông tin bí mật; dùng đúng mục đích học tập | Giữ bài tập ở chế độ cục bộ |
| Tệp xuất hoặc API chính thức | Tài liệu, quyền tài khoản, giấy phép và hạn mức phù hợp | Xin làm rõ với người phụ trách trước khi tích hợp |
| Trang công khai có hướng dẫn tự động hóa | Điều khoản, robots policy và phạm vi dữ liệu đều phù hợp | Chưa chạy nếu thiếu một lớp kiểm tra |
| Hệ thống nội bộ | Phê duyệt của chủ hệ thống, vai trò tài khoản và môi trường được giao | Nhờ chủ hệ thống xác nhận, không tự mở rộng quyền |
| Nguồn không rõ chủ thể hoặc chỉ biết qua bản sao | Không đủ căn cứ về nguồn gốc hay quyền sử dụng | Chọn nguồn chính thức khác hoặc dữ liệu giả lập |

Nếu nguồn phù hợp không cho phép phương thức dự kiến, thay đổi thiết kế thay vì tìm đường khác để tiếp tục cùng một hành vi bị cấm. Có thể dùng dữ liệu mẫu, nhận tệp xuất được cấp hoặc bỏ tính năng phụ thuộc vào nguồn đó.

## 2. Tách riêng các lớp cho phép

Quyết định truy cập không phải một nút bật duy nhất. Hãy tách ít nhất năm lớp sau.

| Lớp | Câu hỏi cần trả lời | Không được suy diễn thành |
|---|---|---|
| Quyền đối với nguồn | Chủ nguồn có cho phép tác vụ và mục đích này không? | Cho phép mọi dữ liệu của cùng tổ chức |
| Điều khoản và giấy phép | Được tự động truy cập, lưu, biến đổi hoặc chia sẻ theo điều kiện nào? | Trang công khai thì được tái sử dụng không giới hạn |
| Robots policy | Hướng dẫn dành cho robot áp dụng cho tác nhân và đường dẫn nào? | `Allow` là giấy phép sử dụng dữ liệu hoặc quyền đăng nhập |
| Tài khoản và quyền dữ liệu | Vai trò nào được xem đối tượng nào, trong môi trường nào? | Nhìn thấy trong giao diện thì được xuất hàng loạt |
| Phạm vi tác vụ | Ứng dụng được dùng phương thức, trường dữ liệu và khối lượng nào? | Đã được chạy một lần thì được chạy liên tục |

### 2.1. Xác thực khác với phân quyền

**Xác thực** trả lời “đang dùng danh tính nào?”. **Phân quyền** trả lời “danh tính đó được làm gì trên đối tượng nào?”. Đăng nhập thành công chỉ giải quyết câu hỏi đầu tiên.

Một tài khoản nội bộ có thể được xem bản ghi do chính nhóm phụ trách nhưng không được xuất bản ghi của nhóm khác. Một tài khoản thử nghiệm có thể đọc dữ liệu giả nhưng không được dùng trên môi trường vận hành. Giao diện trình duyệt và API cũng có thể có các điều kiện sử dụng khác nhau.

Ứng dụng chỉ được dùng tài khoản đã được cấp rõ ràng cho tác vụ. Không dùng tài khoản khác để tiếp tục khi tài khoản được giao bị từ chối; không tìm, sao chép hoặc trích xuất thông tin đăng nhập. Việc đăng nhập, nếu cần trong hệ thống thực, phải đi qua quy trình chính thức được chủ hệ thống cho phép.

### 2.2. Điều khoản cần được đọc theo hành vi dự kiến

Đừng chỉ ghi “đã đọc điều khoản”. Hãy tìm câu trả lời cho các hành vi thực sự sẽ thực hiện:

- Có cho phép truy cập tự động bằng phương thức dự kiến không?
- Có cho phép tải nhiều bản ghi, tạo bản sao cục bộ hoặc lưu vào cơ sở dữ liệu không?
- Dữ liệu được dùng nội bộ hay được phép đưa vào sản phẩm cung cấp cho người khác?
- Có yêu cầu ghi công, giới hạn thời gian lưu, xóa dữ liệu hoặc hạn chế chia sẻ không?
- Có điều kiện riêng cho API, tài khoản tổ chức hoặc loại dữ liệu đang dùng không?

Một quyền đọc không mặc nhiên bao gồm quyền xuất bản lại. Việc thay đổi từ “xem báo cáo nội bộ” sang “cung cấp dữ liệu cho khách hàng” là thay đổi mục đích và cần đánh giá lại.

Bài học này không kết luận về hiệu lực pháp lý của một điều khoản trong từng quốc gia. Khi có điểm không rõ hoặc mâu thuẫn, ghi lại câu hỏi và chuyển cho người có thẩm quyền của dự án; không dùng suy đoán pháp lý làm lý do để tiếp tục.

## 3. Hiểu đúng robots policy

### 3.1. Robots policy không phải cơ chế cấp quyền

Tệp `robots.txt` thường thể hiện chỉ dẫn dành cho robot theo tác nhân và đường dẫn. Nó không thay thế điều khoản, giấy phép dữ liệu, cơ chế xác thực hay phân quyền của máy chủ.

Hai nguyên tắc cần giữ đồng thời:

1. Một đường dẫn không bị robots policy cấm vẫn có thể nằm ngoài quyền sử dụng dữ liệu hoặc ngoài phạm vi của tài khoản.
2. Quyền xem bằng trình duyệt không tự làm mất hiệu lực của một chỉ dẫn không cho phép robot truy cập đường dẫn đó.

Theo quy trình thận trọng của bài học, nếu robots policy không cho phép thì không tự động truy cập. Nếu các lớp chính sách có vẻ mâu thuẫn, dừng để chủ nguồn và người phụ trách làm rõ. Không tự chọn cách diễn giải thuận tiện nhất.

### 3.2. Ví dụ robots giả lập

Đây là nội dung chính sách do nhóm học tập tự tạo, chỉ để đọc và thảo luận:

```text
User-agent: *
Disallow: /internal/
Allow: /catalog/public/
```

Trong tình huống học tập, nhóm ghi nhận `/internal/` là khu vực robot không được truy cập và chỉ xét các trang công khai được chỉ định trong `/catalog/public/`. Tuy nhiên, chính sách trên **không đủ** để kết luận rằng được lấy toàn bộ danh mục, lưu vĩnh viễn hay chia sẻ lại. Hồ sơ cho phép ở các lớp khác vẫn phải tồn tại.

Ví dụ này không dạy đầy đủ cú pháp và thuật toán đối sánh robots. Khi xây dựng một tích hợp thực đã được cho phép, phải dùng tài liệu chuẩn và bộ phân tích phù hợp, kiểm tra đúng tác nhân cũng như đúng nguồn. Không quyết định chính sách bằng cách chỉ tìm chuỗi `Allow` trong nội dung tệp.

### 3.3. Trạng thái không rõ không phải là được phép

Có ba kết quả vận hành hữu ích:

- **Cho phép trong phạm vi đã duyệt:** mọi lớp kiểm tra cần thiết đều rõ và kế hoạch truy cập nằm trong phạm vi đó.
- **Bị từ chối:** ít nhất một điều kiện bắt buộc không được đáp ứng hoặc có chỉ dẫn cấm.
- **Chờ làm rõ:** không đủ bằng chứng, tài liệu không đọc được, thông tin đã cũ hoặc các chính sách mâu thuẫn.

Ở hai trường hợp sau, ứng dụng không gửi yêu cầu thu thập. Đây là lựa chọn an toàn của quy trình dự án, không phải khẳng định rằng mọi tình huống kỹ thuật đều có cùng ý nghĩa theo chuẩn robots.

Nếu cần xác minh robots hoặc điều khoản của một nguồn thật, hoạt động kiểm tra ban đầu đó cũng phải nằm trong phạm vi dự án cho phép. Không viết một công cụ dò nhiều website chỉ để tự tìm nơi có vẻ dễ truy cập.

## 4. Lập hồ sơ phạm vi có thể kiểm tra

Một hồ sơ tốt đủ cụ thể để người khác trả lời được: “Yêu cầu này có nằm trong phần đã duyệt không?”. Hồ sơ không chứa mật khẩu, mã truy cập hoặc dữ liệu phiên đăng nhập.

### 4.1. Những thông tin tối thiểu

| Nhóm thông tin | Nội dung nên ghi |
|---|---|
| Định danh nguồn | Tên nguồn, đơn vị quản lý, kênh chính thức và môi trường |
| Căn cứ cho phép | Người phê duyệt có thẩm quyền, mã tham chiếu, nội dung được duyệt, thời điểm xem lại |
| Điều khoản | Tài liệu áp dụng, phiên bản hoặc ngày kiểm tra, các hạn chế liên quan |
| Robots policy | Kết quả đã kiểm tra, tác nhân dự kiến và các đường dẫn liên quan |
| Danh tính chạy | Không đăng nhập hay vai trò tài khoản được cấp; không ghi bí mật |
| Phạm vi kỹ thuật | Nguồn/host, đường dẫn hoặc endpoint, phương thức, tham số được phép |
| Phạm vi dữ liệu | Loại bản ghi, tập trường, giới hạn số lượng, dữ liệu bị loại trừ |
| Phạm vi vận hành | Chạy thủ công hay theo lịch, hạn mức, thời gian được chạy, điều kiện dừng |
| Lưu trữ và sử dụng | Nơi lưu, người được xem, thời hạn giữ, mục đích và quyền chia sẻ |

Với nguồn thật, một URL bắt đầu ở nơi được phép nhưng chuyển hướng sang nguồn khác không làm nguồn mới tự động được duyệt. Tương tự, một trang có liên kết đến khu vực khác không mở rộng phạm vi. Nếu kế hoạch chạm sang host, đường dẫn, vai trò hoặc loại dữ liệu mới, dừng phần đó và xem xét lại hồ sơ.

### 4.2. Hồ sơ giả lập cho bài học

Nhóm học tập xây dựng một danh mục hoàn toàn giả. Không có máy chủ, website hay tài khoản bên ngoài trong tình huống này. Các đường dẫn chỉ là chuỗi để mô phỏng việc ra quyết định.

```yaml
source_id: catalog_lab
source_kind: local_mock
owner: Nhom hoc tap gia lap
approval_reference: LAB-READ-01
purpose: Hien thi hai san pham mau trong bai hoc Python
review_state: approved_for_current_lab
terms_state: reviewed_and_compatible
robots_state: reviewed_local_fixture
account_mode: anonymous
allowed_method: GET
allowed_paths:
  - /catalog/public/P001
  - /catalog/public/P002
allowed_fields:
  - id
  - name
  - price
max_items_per_plan: 2
storage: Chi giu trong bo nho cua buoi thuc hanh
redistribution: Khong co dich vu chia se du lieu
stop_when:
  - Ke hoach khac pham vi tren
  - Chinh sach thay doi hoac chua ro
  - Co du lieu that hoac can dang nhap
```

Đây là **hồ sơ giả lập**, không phải giấy phép áp dụng cho một website thật. Mã `LAB-READ-01` cũng chỉ là dữ liệu học tập.

Giới hạn theo từng kế hoạch không thay thế hạn mức tổng của một tác vụ thực. Khi triển khai, phải xác định thêm tổng khối lượng, số lần chạy và cách theo dõi hạn mức đã được cấp; không lặp nhiều kế hoạch nhỏ để vượt giới hạn chung.

## 5. Áp dụng quyền tối thiểu cho ứng dụng Python

Quyền tối thiểu nghĩa là chỉ cấp những gì cần cho tác vụ, trong đúng thời gian và môi trường cần dùng. Với ứng dụng dữ liệu web, nguyên tắc này áp dụng cho cả truy cập nguồn lẫn xử lý sau khi đọc.

### 5.1. Thu hẹp theo từng chiều

- **Nguồn:** chỉ kết nối nguồn đã duyệt; không tự đi theo mọi liên kết tìm được.
- **Hành động:** nếu cần đọc thì không cấp quyền tạo, sửa hoặc xóa.
- **Đối tượng:** chỉ đọc nhóm bản ghi đã được giao, không mặc định toàn bộ tổ chức.
- **Trường dữ liệu:** lấy mã, tên và giá khi đó là đủ; không lấy thông tin cá nhân “để dành”.
- **Thời gian và số lượng:** bám sát thời hạn, hạn mức và lịch chạy đã được cấp.
- **Danh tính:** dùng vai trò thấp nhất đáp ứng tác vụ, không dùng tài khoản quản trị chỉ vì thuận tiện.
- **Đích lưu:** chỉ lưu ở nơi và trong thời hạn được phép; không tự thêm bản sao vào log hoặc bộ nhớ đệm lâu dài.

Không thu thập trước rồi mới quyết định có được giữ dữ liệu hay không. Việc tối thiểu hóa phải bắt đầu từ kế hoạch yêu cầu.

### 5.2. Quyền phải đi cùng đường chạy thực tế

Một ứng dụng có thể khởi đầu là công cụ dòng lệnh rồi được chuyển thành tác vụ nền hoặc dịch vụ web. Mỗi hình thức có nguy cơ thay đổi phạm vi:

| Thay đổi | Cần kiểm tra lại |
|---|---|
| Chạy tay thành chạy theo lịch | Số lần chạy, hạn mức tổng, thời hạn cho phép và người chịu trách nhiệm |
| Chạy trên máy học tập thành máy chủ | Môi trường, danh tính chạy, nơi lưu và người có quyền xem kết quả |
| Đọc một lần thành đồng bộ định kỳ vào cơ sở dữ liệu | Khối lượng, thời hạn giữ, cập nhật và xóa dữ liệu |
| Xử lý nội bộ thành trả dữ liệu qua API của ứng dụng | Quyền chia sẻ lại và đối tượng nhận |
| Một người dùng thành nhiều người dùng | Phân tách quyền dữ liệu giữa các người dùng |

Quyền đọc của tiến trình nền không phải là quyền cho mọi người dùng của API xem mọi kết quả. Khi ứng dụng cung cấp dữ liệu cho người khác, còn phải kiểm tra quyền ở phía nhận.

### 5.3. Tách ranh giới trong thiết kế

Có thể tổ chức ứng dụng theo luồng sau:

```mermaid
flowchart TD
    A["Kế hoạch dữ liệu cần dùng"] --> B["Kiểm tra hồ sơ, điều khoản và robots policy"]
    B --> C{"Mọi điều kiện đều rõ và phù hợp?"}
    C -->|Không hoặc chưa rõ| D["Dừng và ghi lý do không nhạy cảm"]
    C -->|Có| E["Kiểm tra danh tính và phạm vi yêu cầu"]
    E --> F{"Nằm trong quyền tối thiểu đã duyệt?"}
    F -->|Không| D
    F -->|Có| G["Bộ đọc nguồn được duyệt"]
    G --> H["Chọn đúng trường và lưu đúng mục đích"]
    H --> I["Cung cấp cho đúng người được nhận"]
```

Bộ kiểm tra đặt trước phần truy cập nguồn, không chỉ nằm trong tài liệu hướng dẫn. Tuy nhiên, nó không thay thế cơ chế phân quyền của hệ thống nguồn. Chính sách phía ứng dụng và kiểm soát của máy chủ là hai lớp khác nhau.

Không cho người dùng cuối nhập một nguồn bất kỳ rồi dùng quyền của dịch vụ để đọc hộ. Nếu sản phẩm thật cần thêm nguồn, mỗi nguồn phải đi qua quy trình đánh giá và phê duyệt riêng.

## 6. Sản phẩm mẫu: kiểm tra kế hoạch trước khi đọc dữ liệu mẫu

### 6.1. Kịch bản và sản phẩm đầu ra

Nhóm cần hiển thị sản phẩm giả `P001` từ danh mục `catalog_lab`. Hồ sơ `LAB-READ-01` ở trên chỉ duyệt hai đường dẫn chính xác, ba trường `id`, `name`, `price`, phương thức `GET`, danh tính `anonymous` và tối đa hai mục cho một kế hoạch. Đầu ra cần có quyết định cho năm kế hoạch kiểm tra và một bản ghi đã chọn đúng trường; không có bước truy cập nguồn thật.

Đoạn chương trình sau chỉ dùng thư viện chuẩn Python và các biến trong bộ nhớ. Nó không mở kết nối mạng, không điều khiển trình duyệt, không đăng nhập và không đọc thông tin xác thực. Có thể lưu nguyên khối mã vào một tệp trong môi trường thực hành của người học.

Mục tiêu là biến các điều kiện đã duyệt thành quyết định rõ ràng. Phần `robots_decisions` là **kết quả chính sách giả lập đã được nhóm xác định**, không phải bộ phân tích `robots.txt`.

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Plan:
    source_id: str
    method: str
    path: str
    account_mode: str
    fields: frozenset[str]
    max_items: int


POLICY = {
    "source_id": "catalog_lab",
    "authorization_confirmed": True,
    "terms_compatible": True,
    "review_current": True,
    "account_mode": "anonymous",
    "allowed_method": "GET",
    "allowed_paths": frozenset({
        "/catalog/public/P001",
        "/catalog/public/P002",
    }),
    "allowed_fields": frozenset({"id", "name", "price"}),
    "max_items_per_plan": 2,
    "robots_decisions": {
        "/catalog/public/P001": "allow",
        "/catalog/public/P002": "allow",
        "/internal/report": "deny",
    },
}


def assess(plan, policy):
    """Chi danh gia du lieu cuc bo; khong gui yeu cau mang."""
    if policy["authorization_confirmed"] is not True:
        return "DENY", "authorization_not_confirmed"
    if policy["terms_compatible"] is not True:
        return "DENY", "terms_not_compatible"
    if policy["review_current"] is not True:
        return "REVIEW", "policy_needs_review"
    if plan.source_id != policy["source_id"]:
        return "DENY", "source_out_of_scope"
    if plan.method != policy["allowed_method"]:
        return "DENY", "method_out_of_scope"
    if plan.account_mode != policy["account_mode"]:
        return "DENY", "account_out_of_scope"

    robots = policy["robots_decisions"].get(plan.path, "unknown")
    if robots == "deny":
        return "DENY", "robots_disallows"
    if robots != "allow":
        return "REVIEW", "robots_not_confirmed"

    if plan.path not in policy["allowed_paths"]:
        return "DENY", "path_out_of_scope"
    if not plan.fields or not plan.fields <= policy["allowed_fields"]:
        return "DENY", "fields_out_of_scope"
    if not 1 <= plan.max_items <= policy["max_items_per_plan"]:
        return "DENY", "item_limit_out_of_scope"
    return "ALLOW_MOCK", "within_reviewed_mock_scope"


base_plan = Plan(
    source_id="catalog_lab",
    method="GET",
    path="/catalog/public/P001",
    account_mode="anonymous",
    fields=frozenset({"id", "name", "price"}),
    max_items=1,
)

cases = {
    "public": base_plan,
    "internal": replace(base_plan, path="/internal/report"),
    "extra_field": replace(base_plan, fields=frozenset({"id", "email"})),
    "write": replace(base_plan, method="POST"),
    "unknown_path": replace(base_plan, path="/catalog/new"),
}

for label, plan in cases.items():
    decision, reason = assess(plan, POLICY)
    print(f"{label}: {decision} ({reason})")

# Du lieu hoan toan gia, tao san cho bai hoc.
MOCK_DATA = {
    "/catalog/public/P001": {
        "id": "P001",
        "name": "So tay mau",
        "price": 25000,
    },
    "/catalog/public/P002": {
        "id": "P002",
        "name": "But mau",
        "price": 10000,
    },
}

decision, reason = assess(base_plan, POLICY)
if decision == "ALLOW_MOCK":
    row = MOCK_DATA[base_plan.path]
    selected = {key: row[key] for key in sorted(base_plan.fields)}
    print(selected)
else:
    print(f"Stopped: {reason}")
```

Kết quả dự kiến:

```text
public: ALLOW_MOCK (within_reviewed_mock_scope)
internal: DENY (robots_disallows)
extra_field: DENY (fields_out_of_scope)
write: DENY (method_out_of_scope)
unknown_path: REVIEW (robots_not_confirmed)
{'id': 'P001', 'name': 'So tay mau', 'price': 25000}
```

### 6.2. Phân tích thiết kế và nhánh ngoại lệ

- **Chặn trước khi đọc:** nhánh đọc dữ liệu mẫu chỉ chạy sau khi kế hoạch nhận `ALLOW_MOCK`, để phần lấy dữ liệu không xảy ra trước quyết định về quyền. Trong năm ca kiểm tra, chương trình chỉ in quyết định; bước cuối mới đọc bản ghi của kế hoạch cơ sở.
- **Kiểm tra từng chiều độc lập:** quyền trên đường dẫn không cho phép thêm trường `email`. Tập trường con và danh sách đường dẫn chính xác giúp tránh lấy thừa dữ liệu chỉ vì cùng nguồn.
- **Giới hạn theo hành vi đã duyệt:** `POST` bị từ chối vì hồ sơ chỉ cho đọc bằng `GET`, không phải vì `POST` luôn đồng nghĩa với thay đổi dữ liệu ở mọi API. So sánh với hồ sơ cụ thể đáng tin cậy hơn suy đoán từ tên phương thức.
- **Không mặc định cho phép:** đường dẫn chưa được đánh giá trả về `REVIEW`; đường dẫn `/internal/report` trả về `DENY`. Cả hai đều không đi vào nhánh đọc. Đây là nhánh ngoại lệ của luồng học tập, không phải lời mời thử một đường dẫn hay danh tính khác.
- **Lý do tối thiểu, dễ kiểm tra:** nếu nhiều điều kiện không đạt, chương trình trả về lý do đầu tiên bằng mã ngắn, không kèm dữ liệu nguồn hoặc bí mật. Thứ tự kiểm tra không tạo ra thứ tự ưu tiên pháp lý giữa các lớp chính sách.

Mã này là mô hình học tập cho cấu hình tin cậy trong bộ nhớ. Nó chưa có xác thực cấu hình, kiểm tra thời hạn tự động, hạn mức tích lũy, phân tích URL hay tích hợp nguồn thật. Không thay nhãn `ALLOW_MOCK` bằng một lời gọi mạng rồi coi đó là bộ kiểm soát hoàn chỉnh. Mỗi phần tích hợp thực cần được thiết kế và duyệt trong phạm vi riêng.

## 7. Dừng đúng cách khi gặp giới hạn

### 7.1. Các tín hiệu cần xử lý

| Tín hiệu | Hành động trong phạm vi bài học | Điều không được làm |
|---|---|---|
| Điều khoản hoặc robots không cho phép | Dừng phần truy cập tự động; ghi nhận lý do; chọn nguồn chính thức phù hợp hoặc dữ liệu mẫu | Đổi cách truy cập để tiếp tục hành vi bị cấm |
| Thiếu phê duyệt hoặc hồ sơ hết hiệu lực | Không bắt đầu tác vụ; yêu cầu người phụ trách xác nhận lại | Suy ra quyền từ lần chạy cũ |
| Nguồn yêu cầu đăng nhập ngoài kế hoạch | Dừng; xem lại nguồn và vai trò đã được cấp | Dùng tài khoản khác hoặc tìm thông tin đăng nhập |
| `401` hoặc `403` | Dừng luồng bị từ chối, báo người phụ trách theo quy trình | Thử lặp để tìm cách được chấp nhận |
| `429` hoặc thông báo giới hạn | Dừng lượt thu thập hiện tại; xử lý theo hạn mức và hướng dẫn chính thức đã được duyệt | Tăng số tiến trình hoặc đổi danh tính để vượt hạn mức |
| CAPTCHA hoặc yêu cầu xác minh | Dừng tự động hóa ở bước đó | Vượt cơ chế xác minh hoặc tìm cách tránh nó |
| Chuyển hướng sang nguồn chưa được duyệt | Không tiếp tục sang nguồn mới; xem xét lại phạm vi | Coi chuyển hướng là giấy phép mở rộng nguồn |
| Xuất hiện dữ liệu nhạy cảm ngoài dự kiến | Không tiếp tục thu thập hoặc phát tán; xử lý theo quy trình dữ liệu của dự án | Đưa nội dung nhạy cảm vào báo lỗi, ảnh chụp hoặc ví dụ |

Mã trạng thái HTTP là tín hiệu vận hành, không tự xác định toàn bộ quyền pháp lý. Quy trình trên chọn dừng để tránh lặp lại một hành vi đang bị từ chối hoặc chưa được hiểu rõ. Không dùng mã phản hồi như một đề bài để thử những đường truy cập khác.

### 7.2. Ghi nhận đủ để xử lý, không ghi bí mật

Một báo cáo dừng có thể gồm:

```text
source_id: catalog_lab
plan_id: lab-case-02
result: DENY
reason: fields_out_of_scope
next_step: Giu tap truong da duyet hoac xin xem lai pham vi
```

Không đưa mật khẩu, token, cookie, tiêu đề xác thực hoặc dữ liệu cá nhân vào báo cáo. Với nguồn thật, ngay cả URL cũng có thể chứa thông tin nhạy cảm trong tham số; chỉ ghi phần định danh thực sự cần cho việc xử lý.

Khi cần làm rõ, trao đổi với người phụ trách dự án trước. Không tự liên hệ bên ngoài hoặc gửi dữ liệu nguồn cho một dịch vụ khác nếu việc đó chưa được cho phép.

### 7.3. Thay đổi hợp lệ đi qua đánh giá lại

Nếu có nhu cầu mới, hãy mô tả phần chênh lệch: thêm trường nào, thêm loại bản ghi nào, chạy thường xuyên hơn bao nhiêu hoặc đổi đích sử dụng ra sao. Người có thẩm quyền xem xét phần thay đổi rồi cập nhật hồ sơ. Chỉ tiếp tục sau khi có căn cứ phù hợp và cấu hình của ứng dụng phản ánh đúng phạm vi mới.

“Lần trước chạy được” không phải là bằng chứng chính sách hiện tại vẫn giữ nguyên. Việc xem lại cần diễn ra khi quyền tài khoản, điều khoản, robots policy, môi trường, mục đích hoặc cấu trúc nguồn thay đổi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “trang công khai, được lấy” trong hồ sơ | Nhầm khả năng xem với quyền tự động truy cập và tái sử dụng; không có căn cứ cho tác vụ | Thay kết luận bằng bằng chứng cho đúng nguồn, phương thức, mục đích và điều kiện sử dụng; chưa rõ thì giữ `REVIEW` |
| Coi dòng `Allow` là đủ, bỏ qua điều khoản và quyền dữ liệu | Nhầm chỉ dẫn robot với giấy phép và phân quyền; có thể đọc ngoài phạm vi | Kiểm tra riêng từng lớp trong bảng ở mục 2; chỉ cho chạy khi tất cả điều kiện bắt buộc đều đạt |
| Dùng vai trò quản trị cho tác vụ chỉ cần đọc | Chọn quyền theo sự tiện lợi, khiến tiến trình có thể tác động nhiều hơn nhu cầu | Chọn vai trò đọc đã được cấp cho tác vụ; trong mô hình này giữ `anonymous`, không thay bằng `administrator` |
| Cho mọi đường dẫn cùng nguồn đi qua bộ kiểm tra | Đồng nhất quyền đối với một trang với quyền trên cả nguồn; liên kết hoặc chuyển hướng có thể ra ngoài phạm vi | So khớp danh sách đường dẫn đã duyệt; đường dẫn mới hoặc nguồn chuyển hướng chưa duyệt phải dừng để xem lại |
| Lấy thêm `email` rồi mới lọc khi trả kết quả | Tối thiểu hóa quá muộn; dữ liệu thừa đã bị đọc và có thể lọt vào bộ đệm hoặc log | Loại trường không được phép ngay trong kế hoạch; `fields` phải là tập con không rỗng của `allowed_fields` |
| Coi `REVIEW` là cảnh báo có thể bỏ qua, hoặc lặp lại sau phản hồi từ chối | Không thiết kế trạng thái dừng; tác vụ vẫn chạy dù thiếu quyền hoặc bị hạn chế | Chỉ nhánh được phép mới đọc dữ liệu; `DENY` và `REVIEW` đều dừng, ghi lý do ngắn rồi theo quy trình làm rõ, không đổi danh tính hay cách truy cập để tiếp tục |
| Đưa kế hoạch hợp lệ chạy lặp theo lịch mà không xét tổng khối lượng | Nhầm giới hạn một kế hoạch với hạn mức toàn tác vụ; nhiều lượt nhỏ có thể vượt phần được cấp | Đánh giá lại lịch, hạn mức tích lũy và thời hạn trước khi bật tác vụ nền; không chia nhỏ để tránh giới hạn |

## Bài thực hành

Chỉ dùng mô hình và dữ liệu trong bộ nhớ ở mục 6. Mỗi bài bắt đầu lại từ `base_plan` và `POLICY` gốc, không cộng dồn thay đổi giữa các bài, không gọi mạng, đăng nhập hoặc thử trên nguồn bên ngoài. Có thể giải trên giấy bằng cách theo thứ tự điều kiện của `assess`.

1. **Giới hạn số lượng:** giữ nguyên kế hoạch cơ sở nhưng đặt `max_items=3`; hồ sơ vẫn giới hạn hai mục. Viết cặp `(decision, reason)`, nêu nhánh có được đọc dữ liệu mẫu không và cách đưa yêu cầu về đúng giới hạn mà không chia thành nhiều lượt để vượt tổng hạn mức.
2. **Vai trò tài khoản:** giữ nguyên kế hoạch cơ sở nhưng đặt `account_mode="administrator"`; hồ sơ vẫn chỉ duyệt `anonymous`. Viết cặp kết quả và một câu giải thích vì sao quyền mạnh hơn không đáp ứng điều kiện này.
3. **Hồ sơ cần xem lại:** giữ nguyên kế hoạch cơ sở, chỉ đổi `review_current=False` trong một bản sao `POLICY`. Viết cặp kết quả và một báo cáo dừng gồm `source_id`, `result`, `reason`, `next_step`, không chứa dữ liệu bản ghi hay bí mật.
4. **Thiếu căn cứ cho phép:** giữ nguyên kế hoạch cơ sở, chỉ đổi `authorization_confirmed=False` trong một bản sao `POLICY`. Viết cặp kết quả, xác định có cần kiểm tra tiếp các trường còn lại để được đọc không, và chỉ ra phần việc cục bộ vẫn có thể làm trong lúc chờ làm rõ.
5. **Thiết kế thay đổi phạm vi:** người quản lý bài tập muốn thêm trường `email`, trong khi dữ liệu mẫu lẫn hồ sơ đều không có trường này. Lập bảng hai hàng cho hai phương án: giữ nhu cầu hiện tại với ba trường đã duyệt; đề xuất nhu cầu mới để đánh giá lại. Mỗi hàng phải có quyết định hiện tại, phần được làm ngay và điều kiện cần trước khi đổi bộ đọc. Không bổ sung dữ liệu cá nhân thật hoặc tìm nguồn khác để bù.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. `("DENY", "item_limit_out_of_scope")`; không đọc dữ liệu vì `3` vượt `max_items_per_plan=2`. Nếu nhu cầu chỉ cần một bản ghi thì giữ `max_items=1`; nếu cần đủ ba mục thì phải xem lại nhu cầu và phạm vi, không lặp nhiều kế hoạch nhỏ để vượt hạn mức chung.
2. `("DENY", "account_out_of_scope")`; không đọc dữ liệu. Hồ sơ kiểm tra đúng danh tính được duyệt, không xếp hạng quyền mạnh/yếu rồi chấp nhận mọi quyền mạnh hơn. Giữ `anonymous` cho đúng bài giả lập.
3. `("REVIEW", "policy_needs_review")`; không đọc dữ liệu vì bằng chứng chưa còn được xác nhận là hiện hành. Báo cáo tối thiểu:

   ```text
   source_id: catalog_lab
   result: REVIEW
   reason: policy_needs_review
   next_step: Nho nguoi phu trach xem lai ho so truoc khi doc du lieu
   ```

   Báo cáo chỉ chứa định danh và lý do xử lý nên không làm lộ bản ghi hoặc thông tin đăng nhập.
4. `("DENY", "authorization_not_confirmed")`; bộ kiểm tra trả về ngay, không thể dùng các điều kiện khác đạt để bù cho thiếu quyền. Không đọc nguồn; vẫn có thể phát triển giao diện hoặc kiểm thử biến đổi trên dữ liệu mẫu đã tạo sẵn trong phạm vi học tập. Phần đó không cấp quyền cho kế hoạch đang bị từ chối.
5. Bảng quyết định có thể viết như sau:

   | Phương án | Quyết định hiện tại | Được làm ngay | Điều kiện trước khi đổi bộ đọc |
   |---|---|---|---|
   | Giữ ba trường `id`, `name`, `price` | Kế hoạch cơ sở vẫn `ALLOW_MOCK` | Hoàn thiện tính năng với dữ liệu giả hiện có | Không cần mở rộng; vẫn phải giữ các điều kiện của hồ sơ |
   | Đề xuất thêm `email` | Kế hoạch yêu cầu thêm trường bị `DENY` với `fields_out_of_scope` | Ghi nhu cầu, lý do, nơi dùng và thời hạn lưu để người có thẩm quyền đánh giá | Làm rõ nhu cầu và có phạm vi mới được duyệt; trong bài này tiếp tục dùng ba trường hoặc điều chỉnh yêu cầu, không tự thêm thông tin cá nhân |

   Không sửa bộ đọc trước rồi mới xin quyền, vì thao tác đó đưa dữ liệu ngoài phạm vi vào luồng xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đăng nhập thành công không chứng minh tài khoản được xuất mọi bản ghi nhìn thấy?
2. Robots policy cho phép một đường dẫn nhưng điều khoản chưa rõ về lưu trữ. Luồng thu thập nên ở trạng thái nào, và vì sao?
3. `DENY` và `REVIEW` khác nhau ở căn cứ quyết định nhưng giống nhau thế nào ở hành vi đọc dữ liệu?
4. Khi URL được duyệt chuyển hướng sang một nguồn khác, quyền đối với URL ban đầu có tự áp dụng cho nguồn đích không?
5. Vì sao chuyển công cụ chạy tay thành tác vụ nền có thể làm thay đổi phạm vi dù đoạn mã đọc dữ liệu không đổi?
6. Bảng `robots_decisions` trong sản phẩm mẫu có thay thế bộ phân tích `robots.txt` hoặc quyền do chủ nguồn cấp không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đăng nhập là xác thực danh tính; xuất bản ghi còn phụ thuộc phân quyền, quyền sử dụng dữ liệu và phạm vi tác vụ. Khả năng xem không mặc nhiên bao gồm quyền xuất hàng loạt hoặc chia sẻ.
2. `REVIEW` và không thu thập cho đến khi được làm rõ. `Allow` chỉ giải quyết lớp chỉ dẫn robot, không bổ sung điều kiện lưu trữ còn thiếu trong các lớp khác.
3. `DENY` thể hiện điều kiện bị từ chối hoặc không đạt; `REVIEW` thể hiện thiếu thông tin hiện hành hoặc cần làm rõ. Cả hai đều không đi vào nhánh đọc, chỉ khác loại vấn đề cần giải quyết trước khi đánh giá lại.
4. Không. Nguồn đích chưa được duyệt không thừa hưởng quyền từ nguồn ban đầu; phải dừng phần chuyển tiếp và xem lại hồ sơ trước khi tiếp tục.
5. Tác vụ nền thay đổi số lượt, tổng khối lượng, danh tính chạy, nơi lưu hoặc thời hạn hoạt động. Các thay đổi này có thể vượt phần đã duyệt cho một lượt thủ công nên phải được đánh giá lại.
6. Không. Đây chỉ là kết quả chính sách giả lập cho vài đường dẫn cố định. Nó không tải hay phân tích robots, không liên hệ chủ nguồn và không tạo quyền trên hệ thống thật.

</details>

## Checklist trước khi xuất bản

Trước khi phát hành cấu hình truy cập hoặc bắt đầu một lượt chạy đã dự kiến, xác nhận từng điều kiện sau bằng hồ sơ hoặc kết quả kiểm tra cục bộ:

- [ ] Ghi được tên nguồn, chủ thể quản lý, kênh chính thức và môi trường đã được chọn.
- [ ] Dẫn được bằng chứng cho phép đúng tác vụ và mục đích; ghi người có thẩm quyền, tham chiếu và thời điểm xem lại.
- [ ] Ghi riêng kết quả điều khoản, giấy phép và robots policy cho tác nhân, phương thức và đường dẫn dự kiến; không có điểm chưa rõ bị coi là cho phép.
- [ ] Xác định danh tính chạy và kiểm tra đó là vai trò thấp nhất đã được cấp cho tác vụ; hồ sơ và log không chứa thông tin đăng nhập.
- [ ] Liệt kê rõ nguồn, đường dẫn, thao tác, loại bản ghi và trường được phép; ca đường dẫn hoặc trường ngoài phạm vi bị dừng.
- [ ] Xác định hạn mức tổng, số lượt, lịch chạy và thời hạn hiệu lực; không dùng nhiều kế hoạch nhỏ để vượt giới hạn.
- [ ] Ghi nơi lưu, thời hạn giữ, người được nhận và quyền chia sẻ kết quả, kể cả khi ứng dụng cung cấp API.
- [ ] Kiểm tra `DENY` và `REVIEW` đều không gọi bộ đọc; phản hồi từ chối, giới hạn hoặc yêu cầu xác minh có bước dừng, không có nhánh vượt hạn chế.
- [ ] Kiểm tra chuyển hướng hoặc thay đổi nguồn, tài khoản, mục đích phải quay lại đánh giá; báo cáo dừng không kèm dữ liệu nhạy cảm.
- [ ] Đối chiếu kết quả các ca cục bộ với đầu ra dự kiến; bài học này không gửi yêu cầu đến website hay tài khoản bên ngoài.

Không đạt một tiêu chí bắt buộc thì không chạy phần thu thập liên quan. Có thể tiếp tục phát triển phần giao diện, biến đổi dữ liệu hoặc kiểm thử với dữ liệu mẫu trong lúc chờ làm rõ quyền.

## Ghi nhớ

Khi cần tra cứu thêm cho một dự án đã được giao, ưu tiên tài liệu chính thức của chủ nguồn, điều khoản và giấy phép đi kèm bộ dữ liệu, hướng dẫn API chính thức và chuẩn Robots Exclusion Protocol. Không dùng bài viết hướng dẫn thu thập dữ liệu của bên thứ ba như bằng chứng rằng một nguồn cụ thể đã cho phép truy cập.

**Điểm cốt lõi:** một tích hợp Python đáng tin cậy bắt đầu bằng nguồn có căn cứ sử dụng rõ ràng, phạm vi đủ hẹp để kiểm tra và cơ chế dừng thực sự. Công cụ tự động hóa giúp thực hiện quyền đã được cấp, không tạo ra quyền mới.

## Tài liệu tham khảo

- [RFC 9309 — Robots Exclusion Protocol](https://www.rfc-editor.org/rfc/rfc9309): tra cứu cấu trúc, quy tắc đối sánh và giới hạn của robots policy; không coi robots là cơ chế cấp quyền truy cập.
- [Python — `urllib.robotparser`](https://docs.python.org/3/library/urllib.robotparser.html): tra cứu giao diện bộ phân tích robots chính thức của thư viện chuẩn cho một tích hợp đã được cho phép; ví dụ trong bài chỉ dùng quyết định giả lập, không gọi công cụ này để truy cập nguồn thật.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): tra cứu các kiểm soát AC-3 về thực thi truy cập và AC-6 về quyền tối thiểu để thiết kế ranh giới tài khoản và ứng dụng.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): tra cứu ý nghĩa xác thực và từ chối trong phản hồi HTTP, đặc biệt `401` và `403`; mã phản hồi không thay thế đánh giá quyền sử dụng nguồn.
