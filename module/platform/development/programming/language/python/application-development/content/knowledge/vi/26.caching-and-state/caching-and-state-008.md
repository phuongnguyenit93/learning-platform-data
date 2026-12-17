# Đánh giá tính nhất quán và hành vi khi hệ thống cache không khả dụng

> **Trọng tâm bài học:** Đánh giá dữ liệu cache theo hợp đồng về tuổi, phiên bản và hành vi khi từng thành phần lỗi, thay vì chỉ nhìn hit rate. **Nguyên tắc cốt lõi:** Nguồn có thẩm quyền quyết định trạng thái nghiệp vụ; chỉ dùng bản cũ trong giới hạn đã công bố và không che giấu việc chưa xác minh được dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Viết hợp đồng nhất quán cho từng loại dữ liệu thay vì dùng một cấu hình cache chung.
- Phân biệt cache miss, bản ghi hết hạn, dữ liệu cũ hợp lệ và lỗi truy cập cache.
- Lần theo các khoảng đua giữa đọc, ghi nguồn dữ liệu và vô hiệu hóa cache.
- Chọn giữa bỏ qua cache, dùng bản cũ có giới hạn hoặc từ chối thao tác khi không xác minh được dữ liệu.
- Thiết kế ma trận kiểm tra lỗi đọc, ghi, xóa cache, lỗi nguồn và phục hồi.
- Đọc fixture Python có kết quả xác định để đối chiếu hành vi với hợp đồng.

## 1. Bối cảnh và giới hạn đánh giá

Một cache nhanh nhưng trả dữ liệu sai quy tắc nghiệp vụ có thể làm ứng dụng kém tin cậy hơn việc không dùng cache. Ngược lại, coi mọi lỗi cache là lỗi toàn bộ ứng dụng sẽ biến một thành phần tăng tốc thành phụ thuộc bắt buộc. Đánh giá cache vì vậy phải trả lời đồng thời hai câu hỏi: **người đọc được phép nhìn thấy trạng thái nào** và **ứng dụng làm gì khi không thể dùng cache**.

Bài này đặt cache trong ứng dụng Python có nguồn dữ liệu chính như cơ sở dữ liệu hoặc dịch vụ nội bộ. Các nguyên tắc áp dụng cho công cụ dòng lệnh, tiến trình nền và dịch vụ web chạy qua WSGI hoặc ASGI. Phần thực hành chỉ dùng dữ liệu tổng hợp nhỏ, trạng thái trong một tiến trình và đồng hồ giả. Không kết nối máy chủ, không tạo tải và không thực hiện thử nghiệm trên hệ thống thật.

Không đánh đồng việc cache chạy được với việc hệ thống đúng. Một lần lấy được giá trị không chứng minh rằng giá trị ấy đủ mới, thuộc đúng người dùng hoặc phản ánh giao dịch đã hoàn tất. Bài này tập trung vào tính nhất quán và khả năng suy giảm có kiểm soát, không tái hiện lỗ hổng hay hướng dẫn tác động vào cache của hệ thống khác.

## 2. Xác định nguồn sự thật và hợp đồng của người đọc

### 2.1. Cache có thể tái tạo hay trạng thái không thể mất?

Trước tiên hãy phân loại dữ liệu:

| Loại trạng thái | Ví dụ | Hệ quả khi không truy cập được |
| --- | --- | --- |
| Bản sao có thể tái tạo | Mô tả sản phẩm lấy từ cơ sở dữ liệu | Có thể bỏ qua cache và đọc nguồn nếu còn ngân sách |
| Kết quả tính toán có thể tái tạo nhưng đắt | Bản tổng hợp báo cáo | Có thể dùng bản cũ được phép, tính lại có giới hạn hoặc trả chưa sẵn sàng |
| Trạng thái nghiệp vụ duy nhất | Giỏ hàng chỉ lưu trong một kho nhớ tạm | Mất truy cập có thể là mất khả năng thực hiện nghiệp vụ, không chỉ chậm hơn |
| Trạng thái quyết định an toàn | Quyền truy cập, hiệu lực phiên, hạn mức bắt buộc | Không được suy luận rằng không đọc được đồng nghĩa với được phép |

Nếu thông tin chỉ tồn tại trong một kho được gọi là “cache”, tên gọi không làm cho nó có thể mất an toàn. Cần đánh giá độ bền, sao lưu và phục hồi như một kho trạng thái. Không mặc định đổi sang từ điển cục bộ vì một request sang worker khác sẽ nhìn thấy trạng thái khác.

### 2.2. Viết hợp đồng trước khi chọn TTL

Một hợp đồng hữu ích chỉ rõ:

1. **Nguồn quyết định cuối cùng:** kho nào xác nhận giá trị và phiên bản đã commit?
2. **Phạm vi:** từng khóa, từng người dùng hay một nhóm bản ghi liên quan?
3. **Độ cũ được phép:** tính từ lúc chụp dữ liệu nguồn hay từ lần thay đổi nghiệp vụ?
4. **Đọc sau ghi:** người vừa ghi có phải nhìn thấy thay đổi ngay không?
5. **Khi lỗi:** bản cũ nào được dùng, trong bao lâu và với loại thao tác nào?
6. **Khi không chứng minh được:** bỏ qua cache, chờ có hạn hay từ chối?

Ví dụ hợp đồng cho trang mô tả sản phẩm:

> Nguồn dữ liệu chính là kho sản phẩm. Bản chụp được xem là còn mới trong 10 giây kể từ khi lấy thành công từ nguồn. Chỉ khi nguồn tạm thời không khả dụng, được dùng bản chụp có tổng tuổi dưới 30 giây. Một lần đọc yêu cầu dữ liệu mới phải đi tới nguồn. Không dùng bản chụp này để quyết định giá thanh toán hoặc số lượng được bán.

Đây là giới hạn **tuổi của bản chụp**, không phải cam kết phản ánh mọi thay đổi nguồn trong mọi tình huống. Nếu nguồn đọc là bản sao đang trễ, bản chụp mới lấy vẫn có thể chứa dữ liệu nghiệp vụ cũ. Nếu một lần đọc kéo dài qua thời điểm hết hạn, cần quy định giới hạn được kiểm tại lúc chọn kết quả hay lúc gửi phản hồi. Fixture bên dưới dùng nguồn tức thời và kiểm ở thời điểm trả kết quả.

### 2.3. Những mức bảo đảm thường gặp

| Bảo đảm | Điều người dùng có thể kỳ vọng | Điều cache đơn giản chưa tự bảo đảm |
| --- | --- | --- |
| Chấp nhận dữ liệu cũ có giới hạn | Đọc một bản chụp trong ngân sách tuổi đã công bố | Không tự có nhất quán giữa nhiều khóa |
| Read-your-writes | Sau ghi thành công, chính người ghi đọc được thay đổi đó | TTL ngắn vẫn có thể trả bản cũ ngay sau ghi |
| Monotonic reads | Cùng luồng làm việc không lùi về phiên bản cũ hơn đã thấy | Chuyển worker hoặc replica có thể làm phiên bản lùi |
| Đọc trạng thái mới nhất theo hợp đồng nguồn | Đọc đi qua cơ chế xác nhận phù hợp của nguồn | Chỉ bỏ qua cache chưa đủ nếu nguồn cũng đọc bản sao trễ |
| Snapshot nhiều giá trị | Các trường liên quan phản ánh cùng một ảnh chụp | Nhiều lần get riêng lẻ có thể trộn các phiên bản |

“Eventual consistency” không phải lời hứa “sẽ sớm đúng” nếu không có cơ chế hội tụ. Phải biết sự kiện cập nhật được chuyển đi thế nào, có thử lại không và bản cũ cuối cùng bị loại bằng điều kiện nào. TTL có thể giới hạn thời gian tồn tại của một bản cache, nhưng không tự giải quyết mọi lỗi ghi hoặc độ trễ của nguồn.

## 3. Mô hình thời gian và các trạng thái cần phân biệt

Giả sử một bản chụp được lấy tại `t0`:

- `fresh_until = t0 + fresh_for`: trước mốc này có thể trả trực tiếp.
- `discard_after = fresh_until + stale_for`: trước mốc này chỉ được dùng bản cũ theo điều kiện suy giảm đã công bố.
- Tại hoặc sau `discard_after`: không được trả bản này, kể cả khi nguồn lỗi.

Trong bài, `fresh_for = 10` và `stale_for = 20` nghĩa là **tổng tuổi tối đa dưới 30 giây**, không phải 10 + 30 giây. Khoảng thời gian dùng bất đẳng thức nghiêm: `now < deadline`; tại đúng mốc thì quyền sử dụng đã hết.

| Quan sát | Ý nghĩa | Phản ứng có thể chấp nhận |
| --- | --- | --- |
| Cache hit còn mới | Có giá trị và còn trong hạn trả trực tiếp | Trả nếu hợp đồng cho phép đọc cache |
| Cache hit đã cũ nhưng chưa tới hạn loại bỏ | Chỉ có ứng viên dự phòng | Thử nguồn trước; chỉ dùng khi đúng loại lỗi và chính sách cho phép |
| Cache miss | Cache trả lời thành công nhưng không có bản dùng được | Đọc nguồn, có thể điền cache |
| Cache không khả dụng | Không biết cache có bản gì | Không giả thành miss trong số liệu; áp dụng đường suy giảm |
| Nội dung không phù hợp schema | Có dữ liệu nhưng không dùng được | Bỏ bản cache, ghi nhận riêng; không đoán lại nội dung |
| Nguồn không khả dụng | Không xác minh được bản mới | Chỉ dùng ứng viên cũ hợp lệ hoặc báo không sẵn sàng |

Không gia hạn `discard_after` chỉ vì vừa phục vụ bản cũ. Nếu cứ mỗi lần đọc lỗi lại đặt TTL mới, một bản chụp có thể được giữ mãi. Tương tự, không được lấy dữ liệu cũ rồi ghi lại với dấu thời gian “mới” nếu không xác minh lại từ nguồn.

Đồng hồ đơn điệu phù hợp để đo khoảng thời gian trong cùng tiến trình vì không phụ thuộc việc chỉnh giờ hệ thống. Mốc đơn điệu không phải dấu thời gian chung để đưa từ máy này sang máy khác hoặc phục hồi sau khởi động. Khi cache dùng chung giữa nhiều máy, phải thiết kế tuổi dữ liệu, TTL phía kho và sai lệch đồng hồ nhất quán với hợp đồng đã chọn.

## 4. Theo dõi đường đọc và đường ghi

### 4.1. Đường đọc cache-aside

Đường đọc thông thường là `đọc cache → nếu cần thì đọc nguồn → thử ghi cache`. Nguồn mới là nơi xác nhận dữ liệu. Ghi cache thất bại sau khi đã đọc nguồn thành công thường không nên làm mất kết quả đọc, miễn cache thật sự chỉ là bản sao tăng tốc.

Đường đọc yêu cầu mới không được âm thầm rơi về cache khi nguồn lỗi. Nếu API có lựa chọn `require_fresh`, tên lựa chọn phải có ý nghĩa quan sát được: bỏ qua cache và báo không sẵn sàng khi không thể đọc nguồn phù hợp. Trả bản cũ rồi gắn cờ “fresh” sẽ phá hợp đồng.

Sơ đồ đường đọc của fixture phân biệt lỗi cache với việc không có bản chụp, nhưng cả hai đều có thể dẫn tới nguồn:

```mermaid
flowchart TD
    A["Nhận yêu cầu đọc"] --> B{"Yêu cầu mới?"}
    B -->|Có| F["Đọc nguồn có thẩm quyền"]
    B -->|Không| C["Đọc cache"]
    C -->|Lỗi hoặc không có bản| F
    C -->|Có bản chụp| D{"Còn trong hạn mới?"}
    D -->|Có| E["Trả cache_fresh"]
    D -->|Không| F
    F -->|Thành công| G["Trả source; chỉ thử điền cache nếu đọc thường"]
    F -->|SourceUnavailable| H{"Đọc thường và có ứng viên chưa tới hạn loại bỏ?"}
    H -->|Có| I["Trả stale_if_error; giữ nguyên hạn"]
    H -->|Không| J["Báo ReadUnavailable"]
    F -->|Lỗi ngoài dự kiến| K["Để lỗi nổi lên; không giả thành dữ liệu"]
```

Khi get lỗi, fixture không có ứng viên để dự phòng, dù cache có thể vẫn giữ dữ liệu bên trong. Sơ đồ mô tả quyết định tuần tự trong một tiến trình, không phải mô hình đồng thuận phân tán.

### 4.2. Ghi nguồn rồi vô hiệu hóa cache

Một trình tự phổ biến là:

1. Ghi và commit vào nguồn.
2. Xóa hoặc cập nhật cache.
3. Trả kết quả ghi từ nguồn cho người gọi.

Nếu bước 2 lỗi, giao dịch nguồn **không tự rollback**. Không nên báo “chưa ghi” chỉ vì xóa cache không thành công, vì người dùng có thể thử lại thao tác đã được commit. Cần phân biệt kết quả ghi nguồn với tình trạng đồng bộ cache và bảo đảm thao tác thử lại không tạo hiệu ứng nghiệp vụ ngoài ý muốn.

Tuy nhiên, commit rồi xóa thành công cũng chưa loại bỏ mọi bản cũ:

| Thứ tự trong ví dụ mô phỏng | Sự kiện |
| --- | --- |
| A | Người đọc lấy phiên bản 1 từ nguồn, chưa điền cache |
| B | Người ghi commit phiên bản 2 |
| C | Người ghi xóa khóa cache |
| D | Người đọc trước đó điền phiên bản 1 vào cache |

Ở cuối trình tự, cache lại chứa phiên bản 1. Đây là khoảng đua điền lại bản cũ. Bài học không yêu cầu tái hiện bằng luồng đồng thời; có thể đánh giá bằng cách liệt kê trạng thái và thứ tự sự kiện trên giấy.

Một số hướng giảm rủi ro, tùy hợp đồng:

- TTL hữu hạn để bản cũ không tồn tại vô hạn; đây không phải bảo đảm đọc sau ghi.
- Phiên bản tăng đơn điệu và thao tác cập nhật cache có điều kiện để không thay bản mới bằng bản cũ. Nếu khóa đã xóa, vẫn cần thông tin phiên bản hoặc cơ chế phối hợp phù hợp; so sánh với một khóa không tồn tại chưa đủ.
- Sự kiện vô hiệu hóa bền vững gắn với giao dịch nguồn, chẳng hạn outbox. Cần xử lý trùng lặp, thứ tự và độ trễ, không chỉ gửi một thông điệp rồi coi như hoàn tất.
- Bỏ qua cache cho đường đọc nhạy cảm sau ghi, hoặc mang một ngưỡng phiên bản tối thiểu mà đường đọc có thể kiểm chứng.
- Tạo ảnh chụp nguyên khối hoặc phiên bản chung cho một nhóm dữ liệu cần nhất quán cùng nhau.

Không chọn các biện pháp chỉ vì quen thuộc. Trước hết phải chứng minh chúng đáp ứng hợp đồng cụ thể, kể cả khi tiến trình dừng giữa các bước.

## 5. Chọn cách suy giảm khi cache lỗi

### 5.1. Bỏ qua cache không có nghĩa là bỏ kiểm tra nghiệp vụ

Với bản sao nội dung có thể tái tạo, “fail open” thường có nghĩa là **mở đường tới nguồn**, không phải cho phép mọi thao tác. Nếu cache kiểm tra quyền không dùng được, có thể hỏi nguồn quyền chính thức. Nếu nguồn quyền cũng không dùng được, từ chối hoặc báo tạm không xác minh được theo chính sách, không cho phép chỉ vì thiếu thông tin.

Với giao dịch ghi, kiểm tra tồn kho hay quyết định tài chính, dữ liệu để hiển thị có thể được cache nhưng quyết định cuối phải dùng cơ chế nhất quán của nguồn. Một giao diện chấp nhận mô tả sản phẩm cũ không đồng nghĩa với việc được xác nhận thanh toán bằng bản giá cũ đó.

### 5.2. Ma trận chính sách mẫu

| Tình huống | Nội dung mô tả chấp nhận cũ | Thao tác yêu cầu xác minh mới |
| --- | --- | --- |
| Cache lỗi, nguồn tốt | Đọc nguồn và trả kết quả | Đọc nguồn phù hợp |
| Cache miss, nguồn lỗi | Báo chưa sẵn sàng, vì không có bản dự phòng | Báo không xác minh được |
| Có bản cũ còn hạn, nguồn lỗi | Trả bản cũ nếu đã cho phép, kèm trạng thái suy giảm | Không dùng bản cũ |
| Có bản cũ quá hạn, nguồn lỗi | Báo chưa sẵn sàng | Báo không xác minh được |
| Đọc nguồn tốt, ghi cache lỗi | Trả dữ liệu nguồn, ghi nhận cache suy giảm | Trả dữ liệu nguồn nếu hợp đồng nguồn đạt |
| Ghi nguồn tốt, xóa cache lỗi | Xác nhận nguồn đã ghi, kích hoạt cơ chế hội tụ đã thiết kế | Không nói toàn bộ hệ thống đã đồng bộ |
| Cache phục hồi | Kiểm tra tuổi và phiên bản như bình thường | Không tự tin hơn chỉ vì kết nối đã sống lại |

Lỗi timeout còn gây bất định: một lệnh ghi hoặc xóa có thể đã được thực hiện dù client không nhận kết quả. Chọn thao tác có tính lặp lại an toàn khi phù hợp, nhưng đừng suy ra mọi trình tự gồm nhiều lệnh cũng có tính chất ấy. Trong báo cáo, tách “đã nhận xác nhận” với “có thể đã áp dụng”.

### 5.3. Giới hạn chi phí của đường dự phòng

Cache mất khả dụng có thể làm nhiều request chuyển về nguồn. Đường dự phòng chỉ hữu ích nếu nguồn còn khả năng phục vụ trong ngân sách tài nguyên:

- Đặt hạn chót tổng cho request, rồi phân bổ thời gian cho cache và nguồn. Không cộng nhiều timeout độc lập vượt hạn chót.
- Chỉ thử lại lỗi được phân loại là tạm thời và còn ngân sách; tránh thử lại ở mọi tầng.
- Giới hạn số tác vụ tái tạo đồng thời. Có thể gộp các yêu cầu cùng khóa trong một tiến trình, nhưng cần dọn tác vụ chờ khi lỗi hoặc bị hủy.
- Circuit breaker có thể tạm ngừng gọi cache đang lỗi. Khi thử phục hồi, dùng số lần thăm dò hữu hạn, không mở đồng loạt mọi đường gọi.
- Tách tài nguyên để đường dự phòng không chiếm hết kết nối cơ sở dữ liệu của tác vụ thiết yếu.

Không dùng các kiểm tra trong bài để suy ra sức chịu tải. Bài chỉ kiểm tra quyết định logic bằng vài lần gọi tuần tự. Dung lượng, mạng và pool kết nối cần quy trình đánh giá riêng đã được cấp phép.

## 6. Sản phẩm mẫu: fixture Python xác định

Bối cảnh là màn hình mô tả công khai của một sản phẩm tổng hợp, không phải đường quyết định thanh toán hay quyền truy cập. Đầu vào là khóa `demo`, tiêu đề ban đầu `Mô tả A`, phiên bản 1 và ngân sách mới/cũ 10/20 giây. Sản phẩm gồm lớp đọc có chính sách rõ ràng, adapter trong bộ nhớ và bộ assertion dưới đây; hai khối Python ghép theo thứ tự tạo thành mã nguồn hoàn chỉnh cho mô hình trên Python 3.10 trở lên. Bài chỉ yêu cầu đọc và đối chiếu, không yêu cầu thực thi.

### 6.1. Hợp đồng của mô hình

Mô hình sau cố ý nhỏ:

- Nguồn có một sản phẩm tổng hợp `demo`, kèm phiên bản.
- Đồng hồ không trôi tự động; từng phép kiểm chủ động tiến thời gian.
- `require_fresh=True` bỏ qua cache hoàn toàn. Trong mô hình, nguồn là nguồn có thẩm quyền và trả tức thời.
- Bản mới được cache 10 giây; bản cũ có thể dùng thêm 20 giây **chỉ khi nguồn báo không khả dụng**.
- Lỗi đọc, ghi và xóa cache là ba cờ độc lập. Đây là lỗi tổng hợp, không cần dừng tiến trình hay cắt mạng.
- Không thử lại, không tạo luồng, không chờ thật và không có dịch vụ bên ngoài.
- Lỗi không thuộc nhóm đã dự kiến không bị nuốt bởi `except Exception`.

Kết quả trả về có nhãn để kiểm tra đường đi. Nhãn là dữ liệu chẩn đoán nội bộ; ứng dụng thật chỉ nên công bố phần phù hợp cho người gọi.

```python
from dataclasses import dataclass
from typing import Literal


class CacheUnavailable(Exception):
    pass


class SourceUnavailable(Exception):
    pass


class ReadUnavailable(Exception):
    pass


@dataclass
class FakeClock:
    now: float = 0.0

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("time cannot move backwards")
        self.now += seconds


@dataclass(frozen=True)
class Snapshot:
    title: str
    version: int


@dataclass(frozen=True)
class Entry:
    snapshot: Snapshot
    fresh_until: float
    discard_after: float


@dataclass(frozen=True)
class Result:
    snapshot: Snapshot
    via: Literal["cache_fresh", "source", "stale_if_error"]


class Source:
    def __init__(self) -> None:
        self.current = Snapshot("Mô tả A", 1)
        self.available = True
        self.reads = 0

    def read(self, key: str) -> Snapshot:
        self.reads += 1
        if not self.available:
            raise SourceUnavailable("synthetic source failure")
        if key != "demo":
            raise KeyError(key)
        return self.current

    def update(self, title: str) -> Snapshot:
        if not self.available:
            raise SourceUnavailable("synthetic source failure")
        self.current = Snapshot(title, self.current.version + 1)
        return self.current


class MemoryCache:
    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.entries: dict[str, Entry] = {}
        self.fail_get = False
        self.fail_put = False
        self.fail_delete = False

    def get(self, key: str) -> Entry | None:
        if self.fail_get:
            raise CacheUnavailable("synthetic get failure")
        entry = self.entries.get(key)
        if entry is not None and self.clock.now >= entry.discard_after:
            self.entries.pop(key, None)
            return None
        return entry

    def put(self, key: str, entry: Entry) -> None:
        if self.fail_put:
            raise CacheUnavailable("synthetic put failure")
        self.entries[key] = entry

    def delete(self, key: str) -> None:
        if self.fail_delete:
            raise CacheUnavailable("synthetic delete failure")
        self.entries.pop(key, None)


class CatalogReader:
    def __init__(
        self,
        clock: FakeClock,
        cache: MemoryCache,
        source: Source,
        fresh_for: float = 10.0,
        stale_for: float = 20.0,
    ) -> None:
        if fresh_for <= 0 or stale_for < 0:
            raise ValueError("invalid age budget")
        self.clock = clock
        self.cache = cache
        self.source = source
        self.fresh_for = fresh_for
        self.stale_for = stale_for
        self.cache_failures = {"get": 0, "put": 0, "delete": 0}

    def read(self, key: str, require_fresh: bool = False) -> Result:
        candidate = None
        if not require_fresh:
            try:
                candidate = self.cache.get(key)
            except CacheUnavailable:
                self.cache_failures["get"] += 1

            if candidate is not None:
                if self.clock.now < candidate.fresh_until:
                    return Result(candidate.snapshot, "cache_fresh")

        try:
            snapshot = self.source.read(key)
        except SourceUnavailable as exc:
            if (
                not require_fresh
                and candidate is not None
                and self.clock.now < candidate.discard_after
            ):
                return Result(candidate.snapshot, "stale_if_error")
            raise ReadUnavailable("no acceptable snapshot") from exc

        # Chỉ ảnh chụp vừa xác minh ở nguồn mới được nhận hạn mới.
        if not require_fresh:
            now = self.clock.now
            entry = Entry(
                snapshot=snapshot,
                fresh_until=now + self.fresh_for,
                discard_after=now + self.fresh_for + self.stale_for,
            )
            try:
                self.cache.put(key, entry)
            except CacheUnavailable:
                self.cache_failures["put"] += 1
        return Result(snapshot, "source")

    def update(self, title: str) -> tuple[Snapshot, bool]:
        snapshot = self.source.update(title)
        # True chỉ có nghĩa là lệnh xóa được xác nhận trong fixture này.
        try:
            self.cache.delete("demo")
        except CacheUnavailable:
            self.cache_failures["delete"] += 1
            return snapshot, False
        return snapshot, True


def fixture() -> tuple[FakeClock, Source, MemoryCache, CatalogReader]:
    clock = FakeClock()
    source = Source()
    cache = MemoryCache(clock)
    reader = CatalogReader(clock, cache, source)
    return clock, source, cache, reader
```

`Snapshot` và `Entry` bất biến để một người đọc không sửa ngược đối tượng đang nằm trong cache. Trong ứng dụng thật, dữ liệu lồng nhau cũng phải được xử lý phù hợp; `frozen=True` không tự làm mọi đối tượng con bất biến.

Các bộ đếm lỗi cache chỉ phục vụ đối chiếu trong fixture. Chúng không thay cho hệ thống quan sát có khả năng tổng hợp nhiều tiến trình. Đường `require_fresh` không làm mới cache để giữ hợp đồng và phạm vi ví dụ đơn giản; lựa chọn này có thể làm các lần đọc thường tiếp tục thấy bản cũ trong ngân sách cho phép.

### 6.2. Các phép kiểm nhỏ, không dùng thời gian chờ

Đoạn dưới dùng các lớp ở trên, với mỗi phép kiểm tạo fixture mới. Không có vòng sinh request, không có gọi mạng và không kiểm tra dung lượng. Mỗi tình huống chỉ tác động lên một khóa tổng hợp. Các giá trị kỳ vọng nằm trong assertion để người học đối chiếu hợp đồng mà không cần suy luận từ log.

```python
import unittest


class CachePolicyTests(unittest.TestCase):
    def test_fresh_hit_does_not_read_source_again(self):
        clock, source, cache, reader = fixture()
        first = reader.read("demo")
        second = reader.read("demo")
        self.assertEqual(first.via, "source")
        self.assertEqual(second.via, "cache_fresh")
        self.assertEqual(source.reads, 1)

    def test_cache_read_failure_uses_source(self):
        clock, source, cache, reader = fixture()
        cache.fail_get = True
        result = reader.read("demo")
        self.assertEqual(result.via, "source")
        self.assertEqual(reader.cache_failures["get"], 1)

    def test_cache_write_failure_keeps_source_result(self):
        clock, source, cache, reader = fixture()
        cache.fail_put = True
        result = reader.read("demo")
        self.assertEqual(result.snapshot.version, 1)
        self.assertEqual(result.via, "source")
        self.assertEqual(reader.cache_failures["put"], 1)
        self.assertEqual(cache.entries, {})

    def test_stale_is_allowed_only_inside_error_window(self):
        clock, source, cache, reader = fixture()
        reader.read("demo")
        clock.advance(10)
        source.available = False
        result = reader.read("demo")
        self.assertEqual(result.via, "stale_if_error")
        self.assertEqual(result.snapshot.version, 1)

    def test_stale_reads_do_not_extend_hard_deadline(self):
        clock, source, cache, reader = fixture()
        reader.read("demo")
        source.available = False
        clock.advance(11)
        self.assertEqual(reader.read("demo").via, "stale_if_error")
        self.assertEqual(cache.entries["demo"].discard_after, 30)
        clock.advance(19)
        with self.assertRaises(ReadUnavailable):
            reader.read("demo")
        self.assertNotIn("demo", cache.entries)

    def test_no_candidate_and_no_source_means_unavailable(self):
        clock, source, cache, reader = fixture()
        source.available = False
        with self.assertRaises(ReadUnavailable):
            reader.read("demo")

    def test_fresh_request_never_falls_back_to_cache(self):
        clock, source, cache, reader = fixture()
        reader.read("demo")
        source.available = False
        with self.assertRaises(ReadUnavailable):
            reader.read("demo", require_fresh=True)

    def test_failed_invalidation_does_not_undo_commit(self):
        clock, source, cache, reader = fixture()
        reader.read("demo")
        cache.fail_delete = True
        written, invalidated = reader.update("Mô tả B")
        self.assertEqual(written.version, 2)
        self.assertFalse(invalidated)
        self.assertEqual(source.current.version, 2)
        self.assertEqual(reader.read("demo").snapshot.version, 1)
        fresh = reader.read("demo", require_fresh=True)
        self.assertEqual(fresh.snapshot.version, 2)
        self.assertEqual(fresh.via, "source")

    def test_expired_fresh_window_refreshes_from_source(self):
        clock, source, cache, reader = fixture()
        reader.read("demo")
        cache.fail_delete = True
        reader.update("Mô tả B")
        clock.advance(10)
        result = reader.read("demo")
        self.assertEqual(result.snapshot.version, 2)
        self.assertEqual(result.via, "source")

    def test_successful_invalidation_removes_previous_snapshot(self):
        clock, source, cache, reader = fixture()
        reader.read("demo")
        written, invalidated = reader.update("Mô tả B")
        self.assertTrue(invalidated)
        self.assertNotIn("demo", cache.entries)
        self.assertEqual(reader.read("demo").snapshot, written)

    def test_cache_recovers_without_hiding_source_changes(self):
        clock, source, cache, reader = fixture()
        reader.read("demo")
        cache.fail_get = True
        cache.fail_put = True
        source.update("Mô tả B")
        during = reader.read("demo")
        self.assertEqual(during.snapshot.version, 2)
        cache.fail_get = False
        cache.fail_put = False
        # Bản cũ còn mới theo TTL, không tự biến thành phiên bản 2.
        after = reader.read("demo")
        self.assertEqual(after.snapshot.version, 1)
        clock.advance(10)
        self.assertEqual(reader.read("demo").snapshot.version, 2)

    def test_unexpected_errors_are_not_treated_as_outage(self):
        clock, source, cache, reader = fixture()
        with self.assertRaises(KeyError):
            reader.read("unknown")
```

Các assertion mô tả **kết quả mong đợi**, không phải báo cáo rằng đã thực thi bài. Điểm đáng chú ý là phép kiểm phục hồi: trong lúc cache lỗi, người đọc thấy phiên bản 2 từ nguồn; khi cache trở lại, người đọc thường có thể thấy lại phiên bản 1 còn trong hạn. Chính sách này đạt ngân sách tuổi của bản chụp nhưng **không đạt monotonic reads**. Phát hiện khác biệt đó là kết quả đánh giá có giá trị, không phải lý do đổi assertion để che hành vi.

### 6.3. Kịch bản đầu-cuối và phân tích thiết kế

Xét một fixture mới duy nhất cho toàn bộ bảng này. Đồng hồ giả đi từ `t = 0` đến `t = 30`; không có chờ thật. Đầu ra là kết quả mong đợi khi lần theo mã, không phải biên bản chạy thử:

| Mốc | Đầu vào hoặc thao tác | Đầu ra hoàn chỉnh cần đối chiếu |
| --- | --- | --- |
| 0 | Đọc thường `demo` khi cache trống | `Result(Snapshot("Mô tả A", 1), "source")`; cache có hạn mới 10 và hạn loại bỏ 30 |
| 2 | Đặt `fail_delete = True`, cập nhật thành `Mô tả B` | `(Snapshot("Mô tả B", 2), False)`; nguồn đã commit, cache vẫn có bản 1 |
| 3 | Đọc với `require_fresh=True`, nguồn còn tốt | `Result(Snapshot("Mô tả B", 2), "source")`; cache không được làm mới bởi đường này |
| 3 | Đọc thường cùng khóa | `Result(Snapshot("Mô tả A", 1), "cache_fresh")`; đạt ngân sách tuổi nhưng phiên bản đã lùi so với lần đọc ngay trước |
| 10 | Đặt `source.available = False`, đọc thường | `Result(Snapshot("Mô tả A", 1), "stale_if_error")`; hạn loại bỏ vẫn là 30 |
| 30 | Đọc thường trong khi nguồn vẫn lỗi | `ReadUnavailable`; cache loại bản 1 vì đã chạm hạn cứng |

Ba lựa chọn thiết kế giải thích kết quả:

1. **Tách nguồn khỏi bản sao:** `update` trả cả snapshot nguồn và trạng thái xóa cache, nên lỗi xóa không bị hiểu thành rollback. Người gọi biết giao dịch đã thành công nhưng cache chưa được xác nhận đồng bộ.
2. **Tách hai hạn và chỉ gia hạn sau xác minh nguồn:** nhánh ở mốc 10 giữ nguyên hạn 30, do đó nguồn lỗi kéo dài không làm dữ liệu cũ tồn tại mãi. Tại đúng mốc 30, nhánh ngoại lệ phải báo chưa sẵn sàng thay vì tiếp tục phục vụ.
3. **Giữ snapshot bất biến và lỗi có kiểu:** người đọc không sửa ngược bản cache; chỉ `SourceUnavailable` kích hoạt dự phòng. Lỗi không thuộc hợp đồng, như khóa không tồn tại trong fixture khi nguồn khả dụng, không bị đổi thành kết quả nghiệp vụ giả.

Kịch bản cho thấy giới hạn có chủ ý: đường yêu cầu mới không điền lại cache, nên lần đọc thường tiếp theo vẫn có thể lùi phiên bản. Nếu nghiệp vụ đòi monotonic reads, phải bổ sung cơ chế xác minh ngưỡng phiên bản hoặc thay hợp đồng, không gọi hành vi hiện tại là đã đạt.

### 6.4. Mô hình chưa chứng minh điều gì?

Fixture không có mạng, timeout, chia cắt kết nối, nhiều tiến trình, replica trễ, giới hạn bộ nhớ hoặc đồng thời. Nó cũng không triển khai outbox, circuit breaker hay cơ chế chống điền lại bản cũ. Cờ lỗi chỉ nói một phương thức thất bại trước khi thay đổi dữ liệu; chưa mô hình hóa trường hợp thao tác đã áp dụng nhưng mất xác nhận.

Do đó, kết luận hợp lệ là “quyết định của đường đọc trong những trạng thái đã liệt kê phù hợp với hợp đồng mẫu”. Không được suy rộng thành “ứng dụng phân tán đã nhất quán”, “không có khoảng đua” hay “nguồn chịu được cache ngừng hoạt động”.

## 7. Xây dựng ma trận đánh giá đầy đủ hơn

Đánh giá nên đi từ bất biến nghiệp vụ tới các nhánh hành vi, không bắt đầu bằng một danh sách lỗi ngẫu nhiên.

### 7.1. Các chiều cần bao phủ

| Chiều | Các giá trị nên cân nhắc |
| --- | --- |
| Tuổi bản chụp | Chưa có, còn mới, đúng mốc hết mới, cũ được phép, đúng hạn loại bỏ |
| Cache | Đọc được, lỗi đọc, lỗi ghi, lỗi xóa, phục hồi nhưng còn bản cũ |
| Nguồn | Trả bản mới, báo không tồn tại, tạm không khả dụng, lỗi không thuộc nhóm dự phòng |
| Kiểu đọc | Đọc thường, yêu cầu mới, yêu cầu ít nhất phiên bản đã thấy |
| Đường ghi | Chưa commit, đã commit, xác nhận xóa thành công, xóa lỗi hoặc chưa rõ kết quả |
| Phạm vi trạng thái | Cùng worker, đổi worker, nhiều khóa cần một ảnh chụp |
| Vòng đời | Khởi động lạnh, hoạt động ổn định, suy giảm, phục hồi |

Không cần nhân tất cả các chiều thành một bộ khổng lồ. Chọn các tổ hợp liên quan đến bất biến, đặc biệt là điểm biên và đường lỗi kép. Với bài này chỉ cần suy luận hoặc vài fixture riêng biệt, không cần biến ma trận thành chương trình tạo tải.

### 7.2. Phân biệt “không tồn tại” với “không đọc được”

Nếu triển khai negative caching, chỉ lưu kết quả “không tồn tại” khi nguồn xác nhận điều đó. Không lưu lỗi nguồn thành “không có dữ liệu”, vì các lần đọc sau sẽ bị trả sai như một kết quả nghiệp vụ hợp lệ.

Khi một bản ghi vừa được tạo, cache âm cũ có thể làm nó tiếp tục vô hình. Khi một bản ghi vừa bị xóa, một bản chụp dương cũ có thể tiếp tục xuất hiện. Cần xác định TTL, vô hiệu hóa và phiên bản cho cả hai hướng. Dữ liệu đã bị thu hồi quyền hoặc xóa theo một nghĩa không cho phép hiển thị lại không nên dùng chung chính sách stale của mô tả công khai.

Fixture chỉ dùng sản phẩm tồn tại để tránh trộn thêm chính sách âm vào ví dụ. `KeyError` trong đó được để nổi lên; không phải mọi ứng dụng đều nên ánh xạ nó giống nhau ở lớp giao diện.

### 7.3. Các bất biến nên ghi thành tiêu chí đạt

- Không trả bản cũ tại hoặc sau hạn loại bỏ.
- Không gia hạn tuổi chỉ vì đã phục vụ dự phòng.
- Không dùng bản cũ khi người gọi yêu cầu xác minh mới.
- Không biến lỗi nguồn thành giá trị rỗng hoặc kết quả không tồn tại.
- Không làm mất xác nhận ghi nguồn chỉ vì cache lỗi.
- Không khẳng định đã đồng bộ chỉ dựa vào việc cache kết nối lại.
- Không nuốt lỗi lập trình bằng một khối bắt ngoại lệ quá rộng.
- Không chia sẻ kết quả giữa các phạm vi người dùng, tenant hoặc quyền khác nhau.

Bất biến cuối cùng thuộc tính đúng đắn của khóa và phạm vi dữ liệu: mọi yếu tố làm thay đổi kết quả phải có mặt trong định danh hoặc cơ chế cô lập phù hợp. Chỉ đánh giá bằng dữ liệu tổng hợp thuộc các phạm vi giả lập, không đưa dữ liệu cá nhân vào fixture.

## 8. Diễn giải kết quả cho ứng dụng Python

### 8.1. WSGI, ASGI và tiến trình nền

Từ điển ở cấp module chỉ thuộc một tiến trình. Nhiều worker có nhiều bản sao; xóa ở một worker không xóa ở worker khác. Khi worker khởi động lại, cache cục bộ mất nhưng các worker còn lại có thể giữ bản cũ. Vì thế, một phép kiểm đơn tiến trình chỉ xác nhận logic cục bộ.

Trong ứng dụng ASGI, client cache hoặc nguồn đồng bộ có thể chặn vòng lặp sự kiện. Việc chọn client, giới hạn đồng thời và hủy tác vụ phải phù hợp mô hình thực thi. Không bỏ qua tín hiệu hủy để cố thử lại vô hạn, vì request đã hết hạn mà công việc vẫn có thể chiếm tài nguyên. Trong WSGI, thời gian chờ quá dài giữ worker bận. Cả hai đều cần ngân sách chờ gắn với hạn chót của thao tác.

Tiến trình nền cũng cần phân biệt giao dịch nghiệp vụ đã thành công với việc làm mới cache chưa thành công. Khi tác vụ được thực hiện lại, phải tránh lặp hiệu ứng nguồn chỉ để sửa một bản cache. Đường ghi nguồn và đường sửa cache nên có tín hiệu kết quả riêng.

### 8.2. Không biến fixture thành thư viện sản xuất

Mẫu có chủ ý bỏ bớt cấu hình, đồng bộ, tuần tự hóa, xác thực dữ liệu đầu vào, quản lý kết nối và quan sát phân tán. Khi tích hợp thật, nên đặt chính sách đọc trong lớp ứng dụng, để adapter cache chịu trách nhiệm chuyển lỗi thư viện thành nhóm lỗi có ý nghĩa. Không để mọi tầng tự diễn giải timeout khác nhau.

Một giá trị mặc định cũng phải có kiểu và nghĩa rõ ràng. Ví dụ, `None` có thể là dữ liệu hợp lệ, cache miss hoặc trạng thái “không đọc được”. Dùng kiểu kết quả hoặc sentinel riêng nếu miền dữ liệu có các giá trị đó, thay vì dựa vào `if not value` khiến `0`, `False` và chuỗi rỗng bị coi là miss.

## 9. Quan sát suy giảm và phục hồi

Hit rate cao không chứng minh nhất quán. Một hệ thống có thể hit liên tục vào bản cũ, trong khi người dùng không bao giờ thấy giao dịch mới. Bộ chỉ số tối thiểu cần phản ánh các đường quyết định:

| Tín hiệu | Câu hỏi giúp trả lời |
| --- | --- |
| Kết quả đọc cache: hit, miss, lỗi | Kho thiếu dữ liệu hay bản thân kho không truy cập được? |
| Số lần dùng nguồn do cache lỗi | Đường dự phòng có đang hoạt động không? |
| Số lần trả stale và tuổi bản chụp | Người dùng đang nhận mức suy giảm nào? |
| Lỗi điền cache và lỗi vô hiệu hóa | Cache có nguy cơ lạnh hoặc giữ bản trước commit không? |
| Thời gian từng chặng và tổng thao tác | Chờ cache có ăn hết ngân sách dành cho nguồn không? |
| Kết quả yêu cầu mới và kiểm tra phiên bản | Có vi phạm đường đọc nhạy cảm không? |
| Trạng thái breaker và tác vụ tái tạo đang chờ | Phục hồi có bị dồn công việc không? |

Không dùng khóa cache, mã người dùng hoặc dữ liệu nghiệp vụ làm nhãn metric có số lượng giá trị không giới hạn. Log có chọn lọc cần che thông tin nhạy cảm; dùng mã tương quan phù hợp để lần theo yêu cầu, không ghi nguyên payload chỉ để chẩn đoán tuổi dữ liệu.

Một tiêu chí phục hồi có thể là: kết nối cache ổn định trở lại, dữ liệu phục vụ vẫn nằm trong hạn, đường mới đọc nguồn đúng hợp đồng và lỗi điền/vô hiệu hóa không tiếp tục tích tụ. “Ping thành công” chỉ chứng minh một thao tác nhỏ được trả lời, không chứng minh mọi đường dữ liệu đã đồng bộ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Coi TTL 10 giây là bảo đảm đọc được thay đổi vừa ghi | TTL giới hạn tuổi bản chụp, không chứng minh read-your-writes; người ghi có thể thấy lại bản 1 | Tách yêu cầu đọc sau ghi; đọc nguồn phù hợp hoặc kiểm chứng ngưỡng phiên bản tối thiểu |
| Mỗi lần trả stale lại đặt `discard_after = now + 30` | Dùng dự phòng bị nhầm với xác minh lại; bản cũ có thể sống vô hạn | Giữ deadline gốc; chỉ đặt hạn mới sau khi lấy snapshot thành công từ nguồn |
| Bắt `Exception` rồi trả rỗng hoặc xem như miss | Lỗi lập trình và lỗi nguồn bị biến thành kết quả hợp lệ, gây che giấu lỗi hoặc negative cache sai | Chỉ bắt nhóm lỗi khả dụng đã định nghĩa; để lỗi bất ngờ nổi lên, tách miss khỏi lỗi trong số liệu |
| Báo cập nhật thất bại khi nguồn đã commit nhưng xóa cache lỗi | Trộn hai kết quả; người gọi có thể thử lại thao tác nghiệp vụ đã thành công | Trả trạng thái commit riêng như `(snapshot, False)`; sửa đồng bộ cache mà không lặp hiệu ứng nguồn |
| Dùng bản cache còn trong TTL cho `require_fresh` khi nguồn lỗi | Nhầm còn mới theo tuổi với đã xác minh mới; phá hợp đồng đường đọc nhạy cảm | Không lấy ứng viên cache ở đường này; trả `ReadUnavailable` khi nguồn không xác minh được |
| Coi cache phục hồi là mọi người đọc đã thấy bản mới | Bản cũ có thể còn hạn trong cache cục bộ hoặc worker khác; phiên bản có thể lùi | Đối chiếu tuổi và phiên bản sau phục hồi, ghi rõ thiếu monotonic reads; không lấy ping hay hit rate làm tiêu chí đồng bộ |

## Bài thực hành

Chỉ suy luận trên dữ liệu tổng hợp, không dùng hệ thống thật và không cần thực thi mã. Mỗi bài bắt đầu với fixture mới: `fresh_for = 10`, `stale_for = 20`, một lần đọc nguồn thành công tại `t = 0` lưu phiên bản 1. Các nhánh trong từng bài cũng độc lập nếu không ghi rõ là nối tiếp.

1. **Cơ bản, phân loại tuổi:** Với cache đọc được và nguồn không khả dụng, xét riêng `t = 10` và `t = 30`. Thêm một nhánh riêng: tại `t = 11`, một lần đọc thường trả dự phòng. Lập bảng kết quả gồm phiên bản, nhãn hoặc lỗi, và hạn loại bỏ sau thao tác; giải thích vì sao hạn không phải 41.
2. **Ghi thành công, xóa lỗi:** Tại `t = 2`, cập nhật nguồn lên phiên bản 2 nhưng xóa cache thất bại. Tại `t = 3`, so sánh đọc thường và đọc yêu cầu mới trong hai nhánh nguồn còn tốt và nguồn không khả dụng. Đầu ra là bảng bốn kết quả cùng kết luận nguồn đã commit hay chưa; không gọi lại update để sửa cache.
3. **Lỗi kép và bằng chứng sẵn có:** Tại `t = 4`, cả get cache và đọc nguồn đều báo không khả dụng. Biết rằng kho cache thực tế vẫn giữ phiên bản 1. Ghi kết quả đường đọc theo mã, lý do có hoặc không có ứng viên, và điều kiện cần có nếu thiết kế thêm tầng dự phòng cục bộ riêng.
4. **Thiết kế tổng hợp:** Một màn hình lấy hai trường từ hai khóa, cả hai đều còn trong hạn mới nhưng không có phiên bản nhóm. Trong một luồng làm việc độc lập, người dùng từng thấy phiên bản 2 rồi có thể chuyển worker và thấy bản 1 còn hạn. Viết hai tiêu chí nghiệm thu: cùng ảnh chụp cho hai trường và không lùi phiên bản cho luồng đọc. Với mỗi tiêu chí, kết luận fixture đã chứng minh được chưa, đề xuất cơ chế cần thêm và nêu ít nhất một giới hạn của mô hình đơn tiến trình.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Tại 10: bản 1 với `stale_if_error`, hạn 30; tại 30: `ReadUnavailable` và bản bị loại, vì điều kiện cho phép là `now < discard_after`. Nhánh tại 11 vẫn trả bản 1 dự phòng nhưng hạn giữ ở 30, không phải 41: trả bản cũ không xác minh lại nguồn và không tạo bản chụp mới.
2. Nguồn tốt: đọc thường trả bản 1 với `cache_fresh`, đọc yêu cầu mới trả bản 2 với `source`. Nguồn lỗi: đọc thường vẫn có thể trả bản 1 với `cache_fresh`, còn đọc yêu cầu mới báo `ReadUnavailable`, không dùng cache kể cả khi còn TTL. Cả bốn trường hợp đều có nguồn đã commit phiên bản 2 ở mốc 2; lỗi xóa chỉ làm trạng thái cache chưa đồng bộ.
3. Kết quả là `ReadUnavailable`. Get lỗi không cung cấp ứng viên, nên việc kho có thể giữ dữ liệu không đủ để ứng dụng trả dữ liệu mà nó không lấy được. Một tầng dự phòng cục bộ riêng phải có cách truy cập snapshot thực tế, giới hạn tuổi, nguồn gốc và phạm vi người dùng rõ ràng; không thể giả lập bằng cách đổi lỗi get thành hit.
4. Tiêu chí ảnh chụp: chỉ hiển thị hai trường khi cùng phiên bản nhóm hoặc cùng snapshot đã xác nhận; hai TTL riêng lẻ chưa đủ. Có thể cache một ảnh chụp nguyên khối lấy từ cơ chế snapshot phù hợp của nguồn. Tiêu chí không lùi: chỉ chấp nhận phiên bản ít nhất bằng phiên bản đã thấy, nếu không thì đọc nguồn đủ mới hoặc báo không sẵn sàng. Cần mang ngưỡng phiên bản qua worker và kiểm chứng ở đường đọc. Fixture chưa triển khai cả hai cơ chế, không mô hình hóa nguồn replica trễ, nhiều worker hay đồng thời; vì vậy không được tuyên bố đã đạt từ các assertion cục bộ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hit rate cao không đủ để kết luận cache nhất quán?
2. Khi một trạng thái nghiệp vụ chỉ lưu duy nhất trong kho được gọi là cache, có thể coi mất kho là chỉ mất tăng tốc không?
3. Cache miss khác cache không khả dụng ở bằng chứng quan sát được và số liệu chẩn đoán như thế nào?
4. Nếu lệnh xóa timeout, vì sao không được suy ra chắc chắn rằng lệnh chưa áp dụng? Fixture hiện tại có mô hình hóa điều này không?
5. Vì sao đồng hồ đơn điệu hữu ích trong một tiến trình nhưng không được coi mốc của nó là timestamp dùng chung qua máy hoặc khởi động lại?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Hit rate chỉ cho biết tỷ lệ lấy được bản cache, không chứng minh tuổi, phiên bản hay quan hệ với giao dịch nguồn. Hit liên tục vào bản cũ có thể đạt tỷ lệ cao nhưng vẫn vi phạm hợp đồng đọc sau ghi.
2. Không. Khi không thể tái tạo từ nguồn khác, đó là kho trạng thái nghiệp vụ thực sự; cần đánh giá độ bền và phục hồi, không mặc định bỏ qua cache hoặc thay bằng từ điển của từng worker.
3. Miss là lần truy cập thành công nhưng không tìm được bản dùng được; lỗi khả dụng nghĩa là không biết kho có bản gì. Tách hai nhóm giúp phân biệt thiếu dữ liệu với lỗi phụ thuộc và kiểm soát đường dự phòng đúng nguyên nhân.
4. Kho có thể đã thực hiện lệnh nhưng xác nhận không đến client, nên kết quả là chưa biết chứ không chắc thất bại. Các cờ lỗi của fixture luôn báo lỗi trước khi thay đổi dữ liệu, vì vậy chưa bao phủ trường hợp mất xác nhận.
5. Nó phù hợp đo khoảng thời gian vì không lùi do chỉnh giờ hệ thống. Mốc tham chiếu không phải thời gian lịch có thể lưu và chia sẻ tùy ý; tuổi dữ liệu qua máy hoặc sau khởi động cần cơ chế TTL, dấu thời gian và giả định đồng hồ riêng đã công bố.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ nguồn có thẩm quyền, ngân sách tuổi và yêu cầu đọc sau ghi cho loại dữ liệu đang xét.
- [ ] Đối chiếu đúng kết quả tại hai mốc 10 và 30; dùng bất đẳng thức nghiêm với deadline.
- [ ] Xác nhận trả stale không thay đổi hạn loại bỏ và chỉ được dùng khi nguồn báo đúng nhóm lỗi cho phép.
- [ ] Xác nhận đường yêu cầu mới không lấy cache dự phòng khi nguồn không xác minh được dữ liệu.
- [ ] Phân biệt lỗi get, put, delete; giữ kết quả commit nguồn riêng với trạng thái vô hiệu hóa cache.
- [ ] Với lỗi kép, không tạo ứng viên giả; với lỗi ngoài dự kiến, không nuốt thành miss hay dữ liệu rỗng.
- [ ] Kết luận phục hồi nêu rõ nguy cơ lùi phiên bản và thiếu snapshot nhiều khóa, không đồng nhất kết nối sống với đồng bộ.
- [ ] Mọi đối chiếu chỉ dùng fixture nhỏ trong tiến trình, đồng hồ giả và dữ liệu tổng hợp; báo cáo không khẳng định đã kiểm tra mạng, tải hay hệ phân tán.

## 10. Mẫu kết luận đánh giá

Một kết luận tốt nêu rõ **đạt điều gì, dưới giả định nào, còn thiếu điều gì**. Chẳng hạn:

> Với một khóa tổng hợp trong một tiến trình, đường đọc thường chấp nhận bản chụp còn mới dưới 10 giây và chỉ dùng bản cũ dưới 30 giây khi nguồn báo không khả dụng. Lỗi ghi cache không làm mất dữ liệu nguồn đã đọc; lỗi xóa cache không làm mất giao dịch nguồn đã commit. Đường yêu cầu mới không trả dự phòng. Chính sách chưa bảo đảm monotonic reads, nhất quán nhiều khóa hoặc loại bỏ khoảng đua điền lại bản cũ. Chưa có kết luận về sức chứa của nguồn, thời gian mạng hoặc vận hành nhiều worker.

Không đổi một giới hạn đã phát hiện thành câu chữ mơ hồ như “cache cuối cùng sẽ ổn”. Nếu read-your-writes là yêu cầu bắt buộc mà đường đọc thường vẫn trả phiên bản trước ghi, kết quả là **không đạt yêu cầu đó**, dù mọi phép kiểm theo hợp đồng tuổi đều đúng.

## 11. Tổng kết

Đánh giá cache bắt đầu từ hợp đồng của dữ liệu, không bắt đầu từ hit rate. Hãy xác định nguồn sự thật, tuổi dữ liệu được phép, yêu cầu đọc sau ghi và ý nghĩa của thất bại ở từng bước. Tách cache miss khỏi cache lỗi, tách ghi nguồn khỏi vô hiệu hóa, và không kéo dài tuổi dữ liệu chỉ vì đường dự phòng vẫn đang phục vụ.

Một cache đáng tin không phải cache không bao giờ lỗi. Đó là cache mà khi lỗi, ứng dụng vẫn chọn kết quả có thể giải thích, giới hạn được dữ liệu cũ và không che giấu việc chưa thể xác minh trạng thái cần thiết.

## Tài liệu tham khảo

- [Django: Cache framework](https://docs.djangoproject.com/en/stable/topics/cache/): Tra cứu cache cấp thấp, timeout, phiên bản khóa và phạm vi cache bộ nhớ cục bộ; đối chiếu giới hạn của từng worker trong ứng dụng Python.
- [Redis: EXPIRE](https://redis.io/docs/latest/commands/expire/): Tra cứu thời hạn của khóa và tác động của thao tác cập nhật lên expiration. TTL của kho không thay thế hợp đồng tuổi và phiên bản ở lớp ứng dụng.
- [Python: time.monotonic](https://docs.python.org/3/library/time.html#time.monotonic): Tra cứu đồng hồ không đi lùi và mốc tham chiếu chỉ có ý nghĩa khi lấy chênh lệch; dùng để phân biệt khoảng thời gian với timestamp lịch.
- [Python: unittest](https://docs.python.org/3/library/unittest.html): Tra cứu fixture, TestCase và các assertion về kết quả hoặc ngoại lệ để mô tả các nhánh lỗi nhỏ, độc lập, có kỳ vọng rõ ràng.
