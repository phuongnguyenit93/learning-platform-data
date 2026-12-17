# Giới hạn tốc độ, tài nguyên và các thao tác tốn chi phí

> **Trọng tâm bài học:** Phối hợp giới hạn tốc độ, số việc đồng thời, kích thước công việc và ngân sách để ứng dụng Python phục vụ ổn định, công bằng. **Nguyên tắc cốt lõi:** Kiểm tra trước khi phát sinh chi phí, giữ mọi công việc hữu hạn và chỉ trả tài nguyên hoặc khoản giữ chỗ khi trạng thái thực tế cho phép.

## Mục tiêu học tập

- Phân biệt rate limit, concurrency limit, backlog, quota và ngân sách chi phí bằng đơn vị và vòng đời của chúng.
- Tính quyết định token bucket có trọng số và thời gian chờ bằng vài sự kiện trên đồng hồ giả.
- Thiết kế trần công việc theo tenant và trần tổng, bao gồm kích thước, thời hạn và số lần thử lại.
- Kiểm chứng bất biến ngân sách khi giữ chỗ, chốt mức dùng và gặp kết quả chưa rõ.
- Đánh giá phạm vi bảo vệ của bộ đếm cục bộ khi phát hành nhiều process và lựa chọn phản hồi phù hợp.

Một ứng dụng Python có thể xác thực người dùng đúng, kiểm tra quyền đúng và vẫn phục vụ thiếu ổn định nếu mỗi thao tác được phép dùng tài nguyên không giới hạn. Một báo cáo hợp lệ có thể giữ kết nối cơ sở dữ liệu quá lâu. Một tác vụ nền có thể tiếp tục phát sinh phí sau khi HTTP request đã kết thúc. Nhiều khách hàng cùng làm việc bình thường cũng có thể làm đầy hàng đợi.

Bài này trình bày cách đặt giới hạn phòng vệ khi xây dựng và phát hành công cụ dòng lệnh, dịch vụ web WSGI/ASGI và hệ thống tác vụ nền bằng Python. Mục tiêu là bảo vệ khả năng phục vụ, giữ công bằng giữa người dùng và giữ chi phí trong ngân sách đã duyệt. Ví dụ chỉ dùng trạng thái trong tiến trình, đồng hồ giả và vài thao tác dữ liệu nhỏ; không gọi endpoint, không tạo tải và không dùng đầu vào làm cạn tài nguyên.

## 1. Xác định thứ cần bảo vệ trước khi chọn bộ giới hạn

Không có một con số “request mỗi phút” phù hợp cho mọi chức năng. Trước hết, lập danh mục thao tác và tài nguyên mà nó sử dụng.

| Nhóm thao tác | Tài nguyên quan trọng | Giới hạn cần cân nhắc |
|---|---|---|
| Đọc một bản ghi theo quyền | Kết nối cơ sở dữ liệu, thời gian phản hồi | Tốc độ theo danh tính, thời gian truy vấn, số kết nối |
| Tìm kiếm và phân trang | Công việc truy vấn, số hàng trả về | Kích thước trang, phạm vi tìm kiếm, thời hạn truy vấn |
| Xuất báo cáo | CPU, bộ nhớ, lưu trữ, hàng đợi | Số hàng, kích thước đầu ra, số job đồng thời, thời gian lưu |
| Gửi thông báo qua nhà cung cấp | Số lần gọi, hạn mức nhà cung cấp, chi phí | Ngân sách mỗi khách hàng, ngân sách toàn dịch vụ, chống thực hiện trùng |
| Xử lý tệp | Dung lượng nhận vào, dung lượng sau xử lý, CPU, tệp tạm | Trần byte, số mục, thời gian xử lý, dung lượng tạm |
| Lệnh CLI xử lý lô | Bộ nhớ và công việc trên máy chạy lệnh | Số mục mỗi lô, mức song song, số lần thử lại, thời hạn toàn lệnh |

Mỗi chính sách nên trả lời được sáu câu hỏi:

1. **Chủ thể nào bị tính hạn mức?** Người dùng, tổ chức, ứng dụng tích hợp hay toàn dịch vụ?
2. **Đơn vị tính là gì?** Lượt, hàng dữ liệu, byte, giây CPU hay đơn vị chi phí nội bộ?
3. **Giới hạn áp dụng trong phạm vi nào?** Một tiến trình, một máy, một cụm hay tất cả vùng triển khai?
4. **Kiểm tra diễn ra trước chi phí nào?** Trước khi đọc body lớn, truy vấn, tạo job hay gọi dịch vụ tính phí?
5. **Khi không đủ ngân sách thì làm gì?** Từ chối sớm, trả kết quả nhỏ hơn, hoặc xếp vào hàng đợi có giới hạn?
6. **Ai sở hữu và được sửa chính sách?** Thay đổi phải có người chịu trách nhiệm, phiên bản và khả năng quay lui.

Các con số trong bài là dữ liệu học tập, không phải cấu hình mặc định để đưa nguyên vào môi trường thật. Cần chọn ngưỡng từ đặc tính nghiệp vụ, quan sát hợp lệ và phần tài nguyên dự phòng.

## 2. Phân biệt các loại giới hạn

### 2.1. Giới hạn tốc độ

Rate limiting kiểm soát lượng công việc được nhận trong một khoảng thời gian. Ví dụ: một tổ chức được nhận trung bình hai đơn vị xử lý mỗi giây, với khả năng nhận một đợt ngắn tối đa sáu đơn vị.

Đơn vị không nhất thiết là một HTTP request. Một lần đọc nhẹ có thể có trọng số 1, một lần lập bản xem trước có trọng số 3. Trọng số do máy chủ xác định theo loại thao tác và dữ liệu đã kiểm tra. Không lấy chi phí mà client tự khai làm căn cứ duy nhất.

### 2.2. Giới hạn đồng thời

Concurrency limiting giới hạn số công việc đang chiếm tài nguyên cùng lúc. Hạn mức hai lượt mỗi giây không đảm bảo chỉ có hai job đang chạy, vì một job có thể kéo dài nhiều giây.

Để minh họa, nếu hệ thống ổn định nhận trung bình 5 công việc/giây và mỗi công việc ở trong một bước xử lý trung bình 0,2 giây, số công việc trung bình tại bước đó xấp xỉ 1. Đây là phép ước lượng trung bình, không phải trần an toàn. Độ trễ biến động, hàng đợi và tài nguyên dùng chung vẫn cần giới hạn riêng.

### 2.3. Giới hạn kích thước và tổng công việc

Một yêu cầu đơn lẻ cũng cần hữu hạn: tối đa bao nhiêu hàng, bao nhiêu trang con, bao nhiêu byte đầu ra, bao nhiêu lần gọi phụ thuộc và bao nhiêu lần thử lại. Chỉ giới hạn đầu vào ở tầng HTTP không đảm bảo đầu ra hoặc dữ liệu trung gian cũng nhỏ.

### 2.4. Hạn ngạch và ngân sách

Quota thường là lượng sử dụng tối đa trong một kỳ nghiệp vụ, chẳng hạn số báo cáo trong một ngày hoặc tổng đơn vị xử lý trong một tháng. Ngân sách chi phí bổ sung ràng buộc về số tiền hoặc đơn vị chi phí quy đổi được phép cam kết.

Rate limit được nạp lại sau một khoảng ngắn không thay thế ngân sách tháng. Concurrency limit được trả lại khi job kết thúc không thay thế số lượt đã tiêu dùng.

### 2.5. Hàng đợi hữu hạn

Hàng đợi hấp thụ dao động ngắn, nhưng không làm tăng năng lực xử lý bền vững. Hàng đợi cần giới hạn cả số mục và kích thước mục; một giới hạn số lượng không kiểm soát đủ bộ nhớ nếu mỗi mục có kích thước khác nhau. Lưu tham chiếu đến dữ liệu đã được quản lý thay vì sao chép toàn bộ tệp vào thông điệp.

> Một chính sách đầy đủ thường kết hợp: tốc độ nhận việc, số việc đang chạy, số việc đang chờ, kích thước mỗi việc, thời hạn và tổng ngân sách.

## 3. Thiết kế giới hạn theo nhiều tầng

Một luồng điển hình có thể được bố trí như sau:

```mermaid
flowchart TD
    A["Cổng vào: trần kết nối, byte và thời gian đọc"] --> B["Kiểm tra nhỏ, xác thực và quyền truy cập"]
    B --> C["Xác định chủ thể và loại thao tác"]
    C --> D{"Đủ tốc độ, quota, ngân sách và chỗ chờ?"}
    D -->|Không| E["Chưa nhận: trả lý do và hướng xử lý"]
    D -->|Có| F["Ghi ý định và job nhất quán"]
    F --> G["Worker lấy chỗ chạy, kiểm tra deadline còn lại"]
    G --> H["Xử lý hữu hạn trong ngân sách đã cấp"]
    H --> I{"Đã xác nhận mức dùng?"}
    I -->|Có| J["Chốt mức dùng, trả phần dư và tài nguyên đã ngừng dùng"]
    I -->|Chưa| K["Giữ khoản cần đối soát, ghi trạng thái chưa rõ"]
```

Không phải mọi bước đều phải nằm trong cùng middleware:

- Cổng vào thích hợp cho giới hạn kết nối và kích thước giao thức trước khi ứng dụng đọc nhiều dữ liệu.
- Ứng dụng hiểu được danh tính, quyền và trọng số nghiệp vụ.
- Lớp lưu trữ ngân sách giữ trạng thái chung giữa các bản sao ứng dụng.
- Worker bảo vệ công việc thực tế, kể cả khi công việc được tạo từ CLI hoặc lịch chạy nội bộ thay vì HTTP.
- Cơ sở dữ liệu, pool kết nối và môi trường chạy có các giới hạn tài nguyên riêng để giảm phạm vi ảnh hưởng của lỗi ứng dụng.

Đặt kiểm tra trước khi phát sinh chi phí tương ứng. Nếu chỉ kiểm tra sau khi đã lấy toàn bộ dữ liệu và tạo xong báo cáo, giới hạn có thể bảo vệ số file trả về nhưng không bảo vệ truy vấn, CPU hay bộ nhớ.

Các đường vào khác nhau nên gọi chung một lớp chính sách nghiệp vụ. Không sao chép một giới hạn ở web rồi quên ở lệnh quản trị, tác vụ định kỳ hoặc consumer của hàng đợi.

## 4. Danh tính tính hạn mức và tính công bằng

### 4.1. Khóa tính hạn mức phải đáng tin cậy

Với người dùng đã đăng nhập, dùng định danh nội bộ đã được xác thực. Với hệ thống nhiều khách hàng, thường cần cả `tenant_id` và `user_id`: giới hạn cá nhân bảo vệ trải nghiệm trong tổ chức, còn giới hạn tổ chức giữ tổng phân bổ đúng hợp đồng.

Đối với truy cập chưa đăng nhập, tín hiệu mạng có thể hỗ trợ giới hạn thô, nhưng một địa chỉ mạng không đồng nghĩa với một người. Nhiều người có thể dùng chung đường ra mạng; địa chỉ cũng có thể thay đổi hợp lệ. Tránh coi nó là khóa duy nhất cho mọi chính sách nghiệp vụ. Chỉ sử dụng thông tin proxy đã được chuẩn hóa tại ranh giới tin cậy của hạ tầng.

Khóa nên có cấu trúc hữu hạn, chẳng hạn:

```text
policy-version / tenant-internal-id / operation-class
```

`operation-class` là nhóm do máy chủ định nghĩa, không phải toàn bộ URL có tham số. Không lưu token truy cập, email hoặc dữ liệu nhạy cảm trong khóa bộ đếm và nhãn metric.

### 4.2. Giới hạn tổng chưa đủ để công bằng

Nếu chỉ có một quota chung, một tenant có nhiều công việc hợp lệ có thể dùng hết phần dùng chung. Nếu chỉ có quota riêng từng tenant, tổng các tenant vẫn có thể vượt khả năng của dịch vụ.

Một thiết kế thường cần:

- Trần tổng cho cụm hoặc tài nguyên phụ thuộc.
- Trần mỗi tenant và, khi cần, mỗi người dùng trong tenant.
- Trần số job chờ lẫn số job chạy của từng tenant.
- Phần năng lực dành riêng cho thao tác nhẹ, điều khiển và dọn dẹp quan trọng.
- Cách chọn job chờ để tenant có ít công việc vẫn tiến triển.

FIFO toàn cục đơn thuần không cam kết công bằng theo tenant. Khi nghiệp vụ cần, dùng lịch luân phiên giữa các tenant đang có việc hoặc lịch có trọng số đã được xác định. Giới hạn kích thước mỗi job trước, vì một job quá lớn có thể giữ chỗ rất lâu dù lịch lấy việc công bằng.

Đơn vị công bằng cần phù hợp nghiệp vụ. Công bằng theo số lượt có thể khác nhiều với công bằng theo số hàng xử lý hoặc chi phí thực tế.

### 4.3. Chính bộ giới hạn cũng cần được giới hạn

Mỗi khóa mới có thể tạo thêm trạng thái. Do đó, cần kiểm soát số khóa hoạt động, độ dài khóa, thời gian giữ, kích thước bản ghi và công việc dọn dẹp. Không tạo cấu trúc trong bộ nhớ cho mọi giá trị tùy ý chưa được xác thực.

Với bucket có thời gian sống, chỉ xóa khi trạng thái có thể tái tạo mà không cấp thêm quyền sử dụng ngoài chính sách. Ví dụ, bucket rỗi đã được nạp đầy có thể tái tạo ở trạng thái đầy. Ngược lại, xóa một bucket chưa hồi đủ rồi tạo lại ở trạng thái đầy sẽ làm sai phép tính phân bổ. Dữ liệu ngân sách tài chính hoặc chi phí không được xử lý như cache có thể tự mất.

## 5. Chọn thuật toán theo hợp đồng phục vụ

| Cách tiếp cận | Ý nghĩa | Điều cần quyết định |
|---|---|---|
| Cửa sổ cố định | Đếm lượng dùng trong từng kỳ có mốc xác định | Phù hợp quota theo kỳ, nhưng phân bổ ngắn hạn có thể không đều tại ranh giới kỳ |
| Cửa sổ trượt | Xét mức dùng trong khoảng thời gian gần nhất | Độ chính xác, độ phân giải và lượng trạng thái cần lưu |
| Token bucket | Nạp quyền sử dụng theo tốc độ, tích lũy đến dung lượng tối đa | Tốc độ dài hạn, dung lượng đợt ngắn, trọng số thao tác |
| Bộ lập lịch có nhịp | Phân phối thời điểm bắt đầu công việc | Chỗ chờ hữu hạn, thời hạn chờ và độ trễ chấp nhận được |

Không nên đổi thuật toán chỉ để có nhãn “chính xác hơn”. Hãy viết hợp đồng trước: có cho phép một đợt nhỏ hay không, kỳ quota bắt đầu khi nào, lượng dùng được làm tròn ra sao và trạng thái nào được giữ qua triển khai.

### 5.1. Công thức token bucket

Gọi:

- `B`: dung lượng bucket, tính bằng đơn vị công việc.
- `r`: số đơn vị được nạp mỗi giây.
- `T`: số token còn tại lần cập nhật trước.
- `dt`: thời gian trôi qua kể từ lần cập nhật đó.
- `c`: trọng số của thao tác đang xét.

Khi có thao tác mới:

```text
T_mới = min(B, T + r * dt)

Nếu T_mới >= c:
    nhận thao tác và đặt T = T_mới - c
Ngược lại:
    không nhận thao tác
    ước lượng thời gian chờ = (c - T_mới) / r
```

Nếu `c > B`, thao tác không bao giờ đủ điều kiện chỉ bằng cách chờ. Cần từ chối theo hợp đồng kích thước/loại công việc hoặc chuyển sang quy trình phù hợp, không báo client chờ một thời gian hữu hạn rồi lặp lại.

Trong một tiến trình, dùng đồng hồ đơn điệu cho khoảng thời gian trôi qua. `time.monotonic()` không đi lùi và không bị điều chỉnh bởi việc đặt đồng hồ hệ thống; chỉ hiệu giữa các lần đọc có ý nghĩa cho mục đích này. Không lưu mốc monotonic thành lịch nghiệp vụ lâu dài. [Tài liệu Python về `time.monotonic`](https://docs.python.org/3.12/library/time.html#time.monotonic).

### 5.2. Ví dụ token bucket chỉ trong một tiến trình

Ví dụ sau dùng thư viện chuẩn Python, có thể đọc với Python 3.12 trở lên. Nó chỉ biểu diễn phép cấp quyền cục bộ cho **một bucket**. Không có mạng, kho lưu trữ chung, vòng lặp sinh tải hoặc ánh xạ khóa tăng tự do.

```python
from dataclasses import dataclass
from math import ceil, isfinite
from threading import Lock
from time import monotonic
from typing import Callable


@dataclass(frozen=True)
class Decision:
    allowed: bool
    retry_after_s: int


class TokenBucket:
    def __init__(
        self,
        capacity: float,
        refill_per_s: float,
        *,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if not isfinite(capacity) or capacity <= 0:
            raise ValueError("capacity must be finite and positive")
        if not isfinite(refill_per_s) or refill_per_s <= 0:
            raise ValueError("refill_per_s must be finite and positive")

        self._capacity = float(capacity)
        self._rate = float(refill_per_s)
        self._tokens = float(capacity)
        self._clock = clock
        self._updated_at = clock()
        if not isfinite(self._updated_at):
            raise ValueError("clock must return finite values")
        self._lock = Lock()

    def take(self, cost: float = 1.0) -> Decision:
        if not isfinite(cost) or not 0 < cost <= self._capacity:
            raise ValueError("cost must be positive and fit capacity")

        with self._lock:
            now = self._clock()
            if not isfinite(now) or now < self._updated_at:
                raise RuntimeError("clock must be finite and monotonic")

            elapsed = now - self._updated_at
            self._tokens = min(
                self._capacity,
                self._tokens + elapsed * self._rate,
            )
            self._updated_at = now

            if self._tokens >= cost:
                self._tokens -= cost
                return Decision(allowed=True, retry_after_s=0)

            wait_s = ceil((cost - self._tokens) / self._rate)
            return Decision(allowed=False, retry_after_s=max(1, wait_s))
```

Điểm cần đọc kỹ:

- Khóa bao trùm cả nạp, kiểm tra và trừ. Không tách thành một lần đọc rồi một lần ghi không được đồng bộ.
- Không giữ khóa khi thực hiện công việc thật. Bộ giới hạn chỉ quyết định nhận hay không nhận.
- Từ chối không trừ token, nhưng vẫn cập nhật lượng đã nạp theo thời gian.
- Mẫu này đếm **trọng số thao tác được nhận**. Nếu công việc đã được nhận rồi lỗi nghiệp vụ, token không tự được hoàn lại. Chính sách đếm nỗ lực gọi hay kết quả thành công phải được quy định riêng.
- `retry_after_s` là ước lượng tại thời điểm kiểm tra cho bucket này, không phải đặt chỗ và không đảm bảo mọi giới hạn khác sẽ cho phép lúc đó.
- Số thực thuận tiện cho minh họa. Với hệ thống cần tính toán chính xác, có thể quy đổi thành đơn vị nguyên và thời gian có độ phân giải xác định, kèm quy tắc làm tròn nhất quán.
- Khóa này chỉ bảo vệ các thread dùng cùng đối tượng. Hai process hoặc hai bản sao ứng dụng không chia sẻ bucket này.

### 5.3. Fixture đồng hồ giả và vài thao tác bình thường

Đoạn kiểm thử ghép sau phần định nghĩa trên. Nó không ngủ, không đợi thời gian thật, không gọi dịch vụ và chỉ quyết định ba thao tác nhỏ.

```python
class FakeClock:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        if not isfinite(seconds) or seconds < 0:
            raise ValueError("advance must be finite and non-negative")
        self.value += seconds


def test_small_weighted_sequence() -> None:
    clock = FakeClock()
    bucket = TokenBucket(3.0, 1.0, clock=clock)

    first = bucket.take(2.0)
    assert first == Decision(True, 0)

    second = bucket.take(2.0)
    assert second == Decision(False, 1)

    clock.advance(1.0)
    third = bucket.take(2.0)
    assert third == Decision(True, 0)
```

Tự tính trạng thái: ban đầu có 3 token, lần đầu còn 1, lần thứ hai vẫn còn 1 vì bị từ chối, sau một giây có 2, lần thứ ba còn 0. Kiểm thử này minh họa tính xác định của thời gian giả; nó không chứng minh an toàn phân tán, độ công bằng hoặc năng lực vận hành.

## Sản phẩm mẫu: bản xem trước hữu hạn cho hai tenant

Một công cụ nội bộ tạo bản xem trước từ đúng hai nhãn fixture `one`, `two`. Danh tính A và B đã được xác thực trước bước này; mỗi tenant có bucket riêng dung lượng 2, nạp 1 token/giây. Mỗi bản xem trước có trọng số 2 và tiêu dùng 2 đơn vị ngân sách nội bộ; ngân sách tổng ban đầu là 4. Đây không phải tiền hoặc lời gọi dịch vụ thật.

**Sản phẩm chạy được:** Ghép nguyên khối Python ở mục 5.2, khối ở mục 5.3 và khối dưới đây vào một tệp theo thứ tự. Chương trình dùng thư viện chuẩn, đồng hồ giả, bốn lần xét việc tuần tự và dữ liệu cố định; không mở mạng, ghi tệp hay tạo tác vụ nền.

```python
clock = FakeClock()
buckets = {
    "A": TokenBucket(2.0, 1.0, clock=clock),
    "B": TokenBucket(2.0, 1.0, clock=clock),
}
budget = {"remaining": 4}
fixture_rows = ("one", "two")


def create_preview(tenant: str) -> tuple[str, str, int]:
    if tenant not in buckets:
        raise ValueError("unknown fixture tenant")
    if budget["remaining"] < 2:
        return ("budget_unavailable", "", 0)
    decision = buckets[tenant].take(2.0)
    if not decision.allowed:
        return ("rate_limited", "", decision.retry_after_s)
    # Fixture tuần tự: tính mức dùng ngay khi nhận việc, trước biến đổi nhỏ.
    budget["remaining"] -= 2
    return ("ok", " | ".join(row.upper() for row in fixture_rows), 0)


results = [create_preview("A"), create_preview("A"), create_preview("B")]
clock.advance(2.0)
results.append(create_preview("A"))
assert results == [
    ("ok", "ONE | TWO", 0),
    ("rate_limited", "", 2),
    ("ok", "ONE | TWO", 0),
    ("budget_unavailable", "", 0),
]
assert budget["remaining"] == 0
for result in results:
    print(result)
```

Đầu ra là bốn tuple trong bảng sau; số cuối là giây chờ chỉ dành cho quyết định tốc độ, không phải thời điểm chắc chắn công việc được nhận.

| Sự kiện | Kết quả | Ngân sách còn | Giải thích |
|---|---|---:|---|
| A tại thời gian giả 0 | `("ok", "ONE \| TWO", 0)` | 2 | Đủ token riêng và ngân sách chung |
| A tiếp theo tại 0 | `("rate_limited", "", 2)` | 2 | Bucket A còn 0; từ chối không trừ ngân sách |
| B tại 0 | `("ok", "ONE \| TWO", 0)` | 0 | Bucket B độc lập với A; trần chung vẫn được kiểm tra |
| A sau khi tăng đồng hồ giả 2 giây | `("budget_unavailable", "", 0)` | 0 | Token đã có thể hồi nhưng ngân sách không tự nạp theo token |

Ba quyết định thiết kế cần lưu ý:

1. **Trạng thái danh tính hữu hạn:** Chỉ hai tenant đã biết có bucket; không cấp thêm trạng thái từ chuỗi tùy ý. Bucket riêng tránh việc A dùng trực tiếp phần tốc độ của B, nhưng không cam kết công bằng hàng đợi.
2. **Cận công việc rõ:** Hai nhãn hằng tạo chuỗi `ONE | TWO` dài 9 ký tự. Không có dữ liệu trung gian tăng tự do hoặc retry tự động; hàm không nhận một tập hàng tùy ý từ caller.
3. **Phạm vi và cách tính rõ:** Ngân sách nguyên là lượng đã nhận việc trong một fixture tuần tự, không phải sổ cái phân tán. Khi tích hợp công việc có phí, đồng thời hoặc kết quả chưa rõ, phải dùng giữ chỗ và chuyển trạng thái nhất quán như mục 8–9, không ghép các phép kiểm tra rời rạc này vào production.

**Nhánh biên:** Lần cuối không được nhận dù đã chờ đủ theo bucket, vì trần ngân sách tổng đã hết. Hàm trả lý do khác rate limit và không đưa ra thời gian hồi ngân sách giả. Tenant ngoài A/B bị từ chối bằng `ValueError` trước khi thay đổi trạng thái; trong ứng dụng thật, kiểm tra danh tính và quyền vẫn là lớp riêng bắt buộc.

## 6. Giữ số công việc đang chạy và đang chờ hữu hạn

### 6.1. Chỗ chạy phải được trả khi công việc thật kết thúc

Semaphore phù hợp để biểu diễn số chỗ chạy cục bộ. Có thể từ chối ngay khi không còn chỗ thay vì giữ thêm request chờ. `threading.BoundedSemaphore` còn phát hiện thao tác `release()` làm vượt giá trị khởi tạo. Nó không thay thế giới hạn liên tiến trình. [Tài liệu Python về semaphore](https://docs.python.org/3.12/library/threading.html#threading.BoundedSemaphore).

Ví dụ sau chỉ chuyển đổi một chuỗi nhỏ trong bộ nhớ. Hàm công việc không được thay bằng thao tác bên ngoài trong fixture này.

```python
from threading import BoundedSemaphore


class LocalBusy(Exception):
    pass


class PreviewFixture:
    def __init__(self) -> None:
        self._slots = BoundedSemaphore(1)

    def render(self, label: str) -> str:
        # Fixture chỉ chấp nhận một nhãn nhỏ, đã nằm trong bộ nhớ.
        if len(label) > 32:
            raise ValueError("label exceeds fixture limit")
        if not self._slots.acquire(blocking=False):
            raise LocalBusy("preview slot is occupied")
        try:
            return label.strip().upper()
        finally:
            self._slots.release()


def test_preview_slot_is_reusable() -> None:
    preview = PreviewFixture()
    assert preview.render(" report a ") == "REPORT A"
    assert preview.render(" report b ") == "REPORT B"
```

Hai lần gọi tuần tự kiểm tra chỗ chạy được trả về sau thao tác bình thường. Chúng không mô phỏng nhiều kết nối hoặc tạo áp lực lên hệ thống. Với worker thật, cũng phải bảo đảm giải phóng khi có ngoại lệ, nhưng chỉ sau khi tài nguyên thực sự được trả lại.

Nếu request ngừng chờ mà công việc bên dưới vẫn chạy, không được coi chỗ chạy là đã trống. Ví dụ, `Future.cancel()` không hủy một tác vụ đã bắt đầu chạy. Thời hạn chờ kết quả và thời điểm công việc ngừng tiêu thụ tài nguyên là hai sự kiện khác nhau. [Tài liệu Python về `Future.cancel`](https://docs.python.org/3.12/library/concurrent.futures.html#concurrent.futures.Future.cancel).

### 6.2. Không biến chỗ chờ thành bộ nhớ không giới hạn

Trong ASGI, một semaphore có thể giới hạn coroutine đang thực thi phần quan trọng, nhưng các coroutine chờ semaphore vẫn dùng bộ nhớ. Cần chặn số thao tác được nhận trước khi tạo vô hạn công việc chờ.

Với `asyncio.Queue`, giá trị `maxsize=0` mặc định là không giới hạn; `put_nowait()` báo `QueueFull` khi queue hữu hạn hết chỗ. Queue này dành cho async code và không an toàn cho truy cập trực tiếp từ nhiều thread. [Tài liệu Python về hàng đợi asyncio](https://docs.python.org/3.12/library/asyncio-queue.html).

Ví dụ cấu hình cục bộ để đọc, không phải chương trình gửi việc:

```python
import asyncio

# Giới hạn số thông điệp; mỗi thông điệp còn phải có kích thước hữu hạn.
pending_previews: asyncio.Queue[str] = asyncio.Queue(maxsize=4)
```

Khi tích hợp thật, thao tác đưa vào queue phải có kết quả rõ ràng: đã nhận hoặc chưa nhận. Không trả trạng thái “đã tạo job” trước khi việc ghi job và ghi nhận ngân sách được bảo đảm nhất quán. Với queue bền vững, cần trần backlog, tuổi tối đa, chính sách lưu giữ và quyền xem kết quả theo tenant.

Một timeout quanh `await queue.put(item)` chỉ giới hạn thời gian đợi chỗ; nó không tự giới hạn mọi request đang đợi được phép tồn tại. Giới hạn đầu vào vẫn cần đứng trước bước chờ.

## 7. Làm cho từng công việc có cận trên

Rate limit kiểm soát số công việc, còn bounded work kiểm soát độ lớn của mỗi công việc. Cần cả hai.

### 7.1. Dữ liệu vào, dữ liệu trung gian và dữ liệu ra

Đối với một quy trình báo cáo:

- Giới hạn byte ở cổng vào trước khi nạp toàn bộ body vào bộ nhớ.
- Kiểm tra schema, số trường và độ dài từng trường trước phần xử lý tốn kém.
- Xác định phạm vi ngày, số hàng và kích thước trang tối đa theo chính sách.
- Giới hạn số trang nội bộ, tổng hàng đã đọc và tổng byte đã tạo, không chỉ từng trang riêng lẻ.
- Chọn truy vấn, chỉ mục, kế hoạch phân trang và thời hạn ở cơ sở dữ liệu để giới hạn cả công việc truy vấn. `LIMIT` giới hạn hàng trả về nhưng không tự cam kết công việc quét hoặc sắp xếp cũng nhỏ.
- Giới hạn dung lượng tệp tạm, dung lượng lưu trữ theo tenant và thời gian giữ kết quả.
- Với biến đổi dữ liệu, đặt trần cho kết quả sau biến đổi, số mục và kích thước trung gian, không chỉ kích thước tệp gốc.

Dùng generator hoặc streaming có thể giảm bộ nhớ đỉnh, nhưng không đặt ra trần tổng công việc. Một generator không có điểm dừng vẫn có thể giữ kết nối và tạo dữ liệu quá lâu.

### 7.2. Thời hạn xuyên suốt

Phân biệt:

- Timeout kết nối: thời gian thiết lập kết nối tới phụ thuộc.
- Timeout đọc hoặc từng bước: thời gian chờ một phần kết quả theo semantics của thư viện.
- Deadline toàn thao tác: thời điểm muộn nhất mà công việc còn được phép tiếp tục.
- Timeout chờ hàng đợi: phần thời gian chờ trước khi bắt đầu thực thi.

Không cộng lại một timeout đầy đủ cho mọi bước hoặc mọi lần thử lại. Lấy phần ngân sách thời gian còn lại trước mỗi bước, chừa thời gian dọn dẹp và không bắt đầu bước mới khi không đủ.

Ví dụ học tập: tổng deadline 2 giây; xác thực và chờ chỗ đã dùng 0,3 giây. Trước truy vấn tiếp theo chỉ còn 1,7 giây, không phải một deadline mới dài 2 giây. Nếu quy định truy vấn tối đa 0,7 giây thì dùng mức nhỏ hơn giữa trần bước và phần còn lại sau dự phòng.

Trong cùng tiến trình, tính phần còn lại bằng đồng hồ monotonic. Khi công việc đi qua tiến trình hoặc máy khác, không chuyển nguyên mốc monotonic cục bộ làm timestamp chung. Dùng hợp đồng deadline/TTL có tính đến thời gian đã ở hàng đợi và sai lệch đồng hồ, rồi chuyển thành deadline cục bộ để thực thi. Không cấp lại toàn bộ thời lượng chỉ vì job đổi worker.

### 7.3. CPU, bộ nhớ, kết nối và tiến trình

- Chia lô có kích thước hữu hạn, kiểm tra thời hạn ở các ranh giới lô.
- Không chạy xử lý CPU kéo dài ngay trên event loop phục vụ các request khác.
- Giới hạn số worker, số công việc pending và số kết nối phụ thuộc theo cùng một kế hoạch năng lực.
- Giới hạn ở môi trường chạy giúp chứa lỗi, nhưng khi một process bị dừng cần có cơ chế phục hồi job và xử lý trạng thái đang giữ ngân sách.
- Dọn tệp tạm và đóng stream, cursor, session bằng phạm vi quản lý tài nguyên rõ ràng.
- Không chỉ nhìn bộ nhớ Python: driver, thư viện native, buffer và tệp tạm cũng tiêu thụ tài nguyên.

Nếu có 3 process và mỗi process có pool tối đa 4 kết nối, tổng có thể lên tới 12 kết nối trước khi tính các worker nền hoặc bản sao khác. Việc cấu hình “4” ở từng nơi không tạo ra giới hạn toàn dịch vụ là 4.

## 8. Quản lý thao tác có chi phí bằng giữ chỗ và đối soát

### 8.1. Tách đơn vị kỹ thuật khỏi ngân sách chi phí

Token tốc độ là quyền bắt đầu công việc trong thời gian ngắn. Ngân sách chi phí là lượng sử dụng đã phát sinh hoặc đã cam kết trong một kỳ. Hai loại trạng thái có vòng đời khác nhau.

Dùng số nguyên cho đơn vị chi phí nhỏ nhất mà hệ thống lựa chọn, hoặc kiểu số thập phân có quy tắc làm tròn rõ ràng. Không dùng số thực nhị phân để ghi sổ chi phí cần tính chính xác. Bảng giá hoặc hệ số quy đổi phải có phiên bản; ước lượng cũ không mặc nhiên đúng cho một loại thao tác mới.

Một bất biến hữu ích là:

```text
đã_chi + đang_giữ_chỗ <= ngân_sách

khả_dụng = ngân_sách - đã_chi - đang_giữ_chỗ
```

Chỉ nhận công việc mới nếu mức chi phí tối đa được cho phép cho công việc đó còn vừa ngân sách, đồng thời thỏa các giới hạn kỹ thuật khác. Một ước lượng trung bình không đủ để cam kết trần tuyệt đối nếu chi phí thực tế có thể cao hơn không giới hạn. Cần trần nhà cung cấp, giới hạn số đơn vị đầu ra hoặc chặn bước tiếp theo trước khi vượt mức đã cấp.

### 8.2. Vòng đời của một khoản giữ chỗ

```text
Chưa nhận
    -> Giữ chỗ thành công
    -> Chờ thực thi
    -> Đang thực thi
    -> Đã biết mức dùng cuối cùng: chốt chi phí, trả phần dư

Nếu chưa thực thi và xác nhận không phát sinh chi phí:
    -> hủy khoản giữ chỗ

Nếu kết quả bên ngoài chưa rõ:
    -> giữ trạng thái cần đối soát, chưa tự hoàn ngân sách
```

Ví dụ với đơn vị chi phí nội bộ, không phải tiền thực:

| Sự kiện | Đã chi | Đang giữ chỗ | Khả dụng trong ngân sách 12 |
|---|---:|---:|---:|
| Trước công việc mới | 3 | 2 | 7 |
| Giữ thêm tối đa 4 cho công việc mới | 3 | 6 | 3 |
| Công việc mới chốt dùng 3, trả phần dư 1 | 6 | 2 | 4 |

Nếu công việc mới có kết quả chưa rõ, trạng thái vẫn là đã chi 3 và giữ chỗ 6 cho đến khi đối soát, thay vì trả lại 4 chỉ vì request đã timeout. Nếu mức dùng xác nhận vượt khoản giữ chỗ, phải ghi nhận mức dùng thật và phát hiện vi phạm trần; không cắt số liệu cho vừa ngân sách. Ngăn tình trạng đó cần diễn ra trước và trong khi thực thi.

### 8.3. Giữ chỗ phải gắn với công việc định danh duy nhất

Một định danh thao tác hỗ trợ chống thực hiện trùng khi client hoặc worker thử lại. Phạm vi của nó phải gắn với tenant, loại thao tác và nội dung yêu cầu đã chuẩn hóa. Cùng định danh nhưng khác nội dung cần có kết quả lỗi rõ ràng, không coi là cùng công việc.

Quy trình cần bảo đảm:

1. Tạo định danh và xác định nội dung hữu hạn trước khi phát sinh chi phí.
2. Ghi bản ghi giữ chỗ có ràng buộc duy nhất, trạng thái và phiên bản chính sách.
3. Ghi job hoặc ý định phát hành job nhất quán với giữ chỗ, chẳng hạn bằng giao dịch và outbox.
4. Khi nhận lại cùng công việc, đọc trạng thái cũ thay vì giữ chỗ và gọi nhà cung cấp thêm một lần độc lập.
5. Chốt chi phí theo chuyển trạng thái chỉ có hiệu lực một lần, dù thông điệp hoàn tất được giao lại.

Cần phân biệt **thử lại việc nhận kết quả** với **thực hiện lại tác dụng phụ**. Nếu nhà cung cấp hỗ trợ định danh chống trùng, dùng đúng hợp đồng của họ. Nếu không, phải ghi nhận khả năng kết quả chưa chắc chắn và có luồng đối soát, không suy luận “không thấy phản hồi” thành “chưa tốn phí”.

Hết thời gian thuê hoặc hết TTL của bản ghi điều phối không chứng minh công việc bên ngoài chưa được thực hiện. Việc giải phóng khoản giữ chỗ phải dựa trên trạng thái nghiệp vụ đáng tin cậy. Ghi sổ cần bền vững, có dấu vết thay đổi và quy trình xử lý khoản giữ chỗ tồn lâu.

## 9. Giới hạn khi có nhiều process và nhiều bản sao

Bộ đếm trong bộ nhớ phù hợp cho fixture và bảo vệ cục bộ. Khi chạy nhiều WSGI worker, nhiều ASGI process hoặc nhiều máy, mỗi bản sao có trạng thái riêng. Một chính sách ghi “10 thao tác cho cả tenant” không thể được bảo đảm chỉ bằng mỗi process có bộ đếm 10.

### 9.1. Kiểm tra và cập nhật phải là một quyết định nhất quán

Với kho trạng thái dùng chung, không tách quy trình thành:

```text
đọc số dư -> quyết định trong ứng dụng -> ghi số dư mới
```

nếu nhiều bên có thể thực hiện đồng thời. Dùng cơ chế nguyên tử hoặc giao dịch phù hợp với kho lưu trữ, và kiểm tra kết quả chuyển trạng thái. Việc cần nguyên tử bao gồm cả kiểm tra giới hạn và ghi nhận lượng đã cấp, không chỉ phép tăng riêng lẻ.

Khi một thao tác đụng nhiều giới hạn, phải thiết kế ngữ nghĩa thất bại từng phần. Ví dụ, một khoản ngân sách đã giữ nhưng queue hết chỗ không được bỏ quên. Các lựa chọn gồm đặt các thay đổi trong cùng giao dịch, giữ chỗ có trạng thái và bù trừ có tính lặp an toàn, hoặc cấp phát theo mô hình điều phối đã được mô tả rõ. Không giả định vài lời gọi độc lập tạo thành một giao dịch.

### 9.2. Trạng thái nào có thể xấp xỉ?

- Bộ giới hạn cục bộ có thể là lớp bảo vệ bổ sung cho mỗi process.
- Một rate limit toàn cụm có thể chấp nhận sai số hữu hạn nếu sản phẩm ghi rõ sai số và tổng cấp phát vẫn có cận.
- Ngân sách chi phí cứng cần cơ chế cấp phát bảo thủ hơn, không tự coi dữ liệu cache cũ là số dư chính thức.
- Cấp ngân sách con cho từng worker chỉ an toàn trong trần tổng nếu tổng khoản đã cấp và phần dự phòng được quản lý nhất quán; worker mất kết nối không tự tạo ngân sách mới.

Cần tính đến khởi động lại, triển khai cuốn chiếu, mở rộng số bản sao và nhiều vùng. Reset trạng thái mỗi lần phát hành có thể cấp lại một lượng sử dụng không nằm trong hợp đồng. Không dùng kho dễ mất dữ liệu làm sổ cái duy nhất cho cam kết chi phí.

### 9.3. Dịch vụ giới hạn cũng có thể chậm hoặc lỗi

Lời gọi bộ giới hạn cần timeout ngắn hữu hạn, pool kết nối có giới hạn và chính sách lỗi. Nếu mọi request đều chờ vô thời hạn vào một dịch vụ điều phối, chính lớp phòng vệ trở thành điểm gây nghẽn.

| Tình huống | Chính sách minh họa |
|---|---|
| Không xác nhận được ngân sách trước thao tác có phí | Không bắt đầu tác dụng phụ; trả lỗi tạm thời hoặc giữ job ở trạng thái chưa được cấp phép |
| Không đọc được quota của báo cáo nặng | Tạm dừng nhận báo cáo mới, không giả định số dư bằng vô hạn |
| Đọc dữ liệu cache nhỏ, đã có quyền và không phát sinh thêm phí | Có thể phục vụ bằng nhánh suy giảm đã giới hạn cục bộ nếu chính sách cho phép |
| Tín hiệu điều phối chưa rõ khi job đã chạy | Không khởi động bản sao công việc mới; ghi nhận để phục hồi và đối soát |

Đây là lựa chọn theo nghiệp vụ, không phải công tắc “lỗi thì cho qua” áp dụng chung. Nếu có chế độ tiếp tục phục vụ, phải biết trần công việc và chi phí trong chế độ đó là bao nhiêu.

## 10. Trả phản hồi để client hợp tác

Với HTTP, `429 Too Many Requests` dùng cho trường hợp client đã vượt giới hạn tốc độ. Phản hồi có thể kèm `Retry-After`. RFC không ấn định một thuật toán đếm hoặc một khóa danh tính duy nhất cho mọi dịch vụ. [RFC 6585, mục 4](https://datatracker.ietf.org/doc/html/rfc6585#section-4).

Một hợp đồng ứng dụng có thể phân biệt:

| Lý do | Phản hồi minh họa | Điều client nên hiểu |
|---|---|---|
| Vượt phân bổ ngắn hạn của chủ thể | HTTP 429, mã lỗi ổn định | Giảm nhịp, thử sau theo hướng dẫn |
| Dịch vụ thiếu năng lực tạm thời | HTTP 503, thông báo tạm thời | Không coi đây là lỗi dữ liệu của người dùng |
| Body vượt giới hạn đã công bố | HTTP 413 | Giảm kích thước đầu vào, không gửi lại nguyên yêu cầu |
| Công việc vượt trần nghiệp vụ | Lỗi kiểm tra đầu vào theo hợp đồng API | Thu hẹp phạm vi hoặc chọn quy trình khác |
| Đã nhận job bền vững | HTTP 202 kèm tham chiếu job | Theo dõi trạng thái, không tạo lại cùng việc |

Các mã lỗi nghiệp vụ cần được định nghĩa nhất quán cho từng API. Không đổi một lỗi phụ thuộc thành 429 nếu thực chất không có việc vượt quota của client.

`Retry-After` có thể biểu diễn số giây chờ hoặc một thời điểm HTTP-date. Khi dùng dạng giây, trả số nguyên không âm; làm tròn lên khi tính từ lượng token còn thiếu. Với ngân sách kỳ dài, chỉ công bố thời điểm thử lại nếu hệ thống thực sự biết điều kiện phục hồi. [RFC 9110 về `Retry-After`](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after).

Ví dụ phản hồi minh họa, không phải lời gọi tới một dịch vụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 2

{"code":"operation_rate_limited","message":"Vui lòng thử lại sau.","retry_after_seconds":2}
```

Không trả chi tiết số dư, khóa nội bộ hoặc trạng thái tenant khác cho client không được phép xem. Nếu công bố giới hạn còn lại cho chính chủ thể, đảm bảo giá trị có cùng semantics với chính sách thực thi và không coi nó là một khoản giữ chỗ.

Client hợp tác nên có số lần thử lại tối đa, tổng deadline và khoảng đợi tăng dần có dao động nhỏ. Dừng khi yêu cầu không thể phù hợp trần công việc; chỉ thử lại tác dụng phụ khi có cơ chế chống trùng phù hợp. Bản thân mọi lần thử lại đều phải nằm trong ngân sách công việc đã định.

Với CLI, áp dụng cùng ý nghĩa bằng thông báo lỗi ngắn, trạng thái thoát được tài liệu hóa và tùy chọn giảm kích thước lô. Không tự động tăng song song hoặc lặp vô hạn khi nhận thông báo hạn mức.

## 11. Quan sát việc cấp phát, không chỉ đếm lỗi

Một bộ giới hạn cần cho biết nó đang bảo vệ tài nguyên nào và có làm giảm trải nghiệm hợp lệ quá mức hay không.

Các nhóm metric nên theo dõi:

- Số thao tác được nhận và bị từ chối theo nhóm thao tác, lý do và phiên bản chính sách.
- Độ trễ kiểm tra giới hạn, lỗi kho điều phối và số lần dùng chế độ suy giảm.
- Số job đang chạy, số job chờ, tuổi job chờ và thời gian chờ theo nhóm dịch vụ.
- Số lần công việc hết deadline, bị hủy hoặc vẫn tiếp tục sau khi caller đã ngừng chờ.
- Đơn vị đã chi, đang giữ chỗ, phần dư được trả và khoản cần đối soát.
- Ước lượng so với mức dùng thực tế để điều chỉnh trọng số và mức giữ chỗ.
- Mức sử dụng pool kết nối, bộ nhớ, CPU, lưu trữ tạm và dung lượng kết quả.

Không dùng mỗi user ID, tenant ID, job ID hoặc URL đầy đủ làm nhãn metric có số lượng giá trị không giới hạn. Phân tích chi tiết theo chủ thể nên nằm trong hệ thống ghi nhận có kiểm soát truy cập, lưu giữ hữu hạn và cách truy vấn phù hợp.

Log từ chối cũng cần lấy mẫu hoặc gộp có kiểm soát. Mỗi lần từ chối không nên tạo một bản ghi lớn, truy vấn bổ sung hoặc cuộc gọi tính phí. Giữ mã tương quan để điều tra, nhưng không ghi bí mật, nội dung tệp hoặc toàn bộ body.

Tỷ lệ 429 cao không tự chứng minh giới hạn đúng hoặc sai. Cần đối chiếu tài nguyên được bảo vệ, nhóm người dùng hợp lệ bị ảnh hưởng, thời gian chờ và chính sách phân bổ. Tương tự, không có 429 không chứng minh hệ thống có cận công việc.

## 12. Kiểm thử chính sách bằng fixture nhỏ, xác định được

Phạm vi kiểm thử của bài là các hàm trong tiến trình, dữ liệu nhỏ, đồng hồ giả và phụ thuộc giả. Không đo khả năng chịu tải, không mở kết nối mạng và không dùng dữ liệu làm cạn tài nguyên.

### 12.1. Các bất biến cần kiểm tra

| Thành phần | Bất biến hoặc hành vi cần đối chiếu |
|---|---|
| Token bucket | Token không âm, không vượt dung lượng, chỉ trừ khi nhận |
| Đồng hồ | Không phải ngủ thật để kiểm tra phục hồi theo thời gian |
| Trọng số | Chi phí thao tác được máy chủ xác định và phải vừa trần |
| Công bằng | Trạng thái riêng của tenant này không làm giảm phân bổ riêng của tenant kia |
| Chỗ chạy | Chỉ được trả khi công việc thực sự kết thúc; trả đúng một lần |
| Queue | Hết chỗ có kết quả chưa nhận rõ ràng, không âm thầm tạo công việc chờ khác |
| Ngân sách | Giữ chỗ và chốt chi phí không vượt quyền được cấp; không chốt trùng |
| Định danh thao tác | Cùng định danh hợp lệ trả cùng công việc; không thực hiện tác dụng phụ thêm |
| Kết quả chưa rõ | Giữ trạng thái cần đối soát thay vì tự hoàn ngân sách |
| Deadline | Chờ queue làm giảm thời gian còn lại, không reset tổng thời lượng |

Các thử nghiệm nhiều process và triển khai thật cần một kế hoạch kiểm thử được cho phép riêng; fixture cục bộ không thay thế việc xác nhận tính nguyên tử của kho trạng thái chung.

## Bài thực hành

Bốn bài độc lập dưới đây tăng từ đọc trạng thái đến thiết kế phối hợp. Chỉ tính trên giấy hoặc dùng vài thao tác trong tiến trình với dữ liệu nhỏ và đồng hồ giả; không gửi request, tạo tải hay chạy nhiều process.

1. **Bucket có trọng số:** Một bucket đầy có dung lượng 4, nạp 1 đơn vị/giây. Tại thời gian giả 0, xét thao tác trọng số 3 rồi thao tác trọng số 2. Tăng đồng hồ giả 1 giây và xét thao tác trọng số 2. Lập bảng ba dòng gồm quyết định, token còn lại và thời gian chờ nếu bị từ chối.
2. **Phạm vi bảo vệ:** Hai process độc lập đều khởi tạo một semaphore có 2 chỗ. Tính tổng số chỗ cục bộ. Giải thích vì sao cấu hình đó không cam kết trần toàn dịch vụ là 2 và đề xuất một cách phân bổ để tổng chỗ không vượt 2, không cần chạy process.
3. **Ngân sách và kết quả chưa rõ:** Ngân sách là 12, đã chi 3 và đang giữ 2 cho việc cũ. Giữ thêm 4 cho việc mới nhưng chưa biết kết quả. Có được nhận một việc khác cần giữ 4 không? Lập bộ ba `(đã chi, đang giữ, khả dụng)` trước và sau khi việc mới được xác nhận chỉ dùng 3; nêu cách xử lý nếu chỉ biết caller đã timeout.
4. **Phối hợp quota và công bằng:** Tại cùng thời gian giả, A còn 0 token, B còn 2; mỗi việc mới cần 1 token và giữ 1 đơn vị ngân sách. Ngân sách tổng khả dụng là 3, đã tính các khoản cũ. Queue chứa tối đa 2 việc và tối đa 1 việc/tenant, hiện có 1 việc của A, không có việc của B. Xét một việc mới của A rồi một việc của B, giả sử mọi trần khác đều đủ và chưa có worker lấy việc. Nêu quyết định, ngân sách khả dụng và thành phần queue cuối cùng; đề xuất lịch lấy việc để hai tenant đều tiến triển.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Lần đầu nhận trọng số 3, còn 1 token. Lần thứ hai từ chối trọng số 2, vẫn còn 1 và cần chờ 1 giây; từ chối không trừ token. Sau khi tăng đồng hồ giả 1 giây có 2, nhận trọng số 2 và còn 0. Thời gian chờ chỉ phản ánh bucket này, không đặt chỗ cho thao tác tương lai.
2. Có tổng cộng 4 chỗ cục bộ vì hai semaphore không chia sẻ trạng thái. Có thể phân bổ cứng 1 chỗ cho mỗi process để tổng là 2, nhưng process rỗi không tự cho process kia mượn chỗ. Nếu cần dùng chung linh hoạt, dùng cơ chế phối hợp với tổng cấp phát được kiểm soát; không cấu hình 2 độc lập ở mỗi process rồi gọi đó là trần chung.
3. Trước việc mới là `(3, 2, 7)`; sau giữ thêm 4 là `(3, 6, 3)`, không đủ để giữ thêm 4. Khi chốt mức dùng 3 của việc mới, chuyển thành `(6, 2, 4)`: tăng đã chi 3, bỏ khoản giữ 4 và trả phần dư 1. Nếu chỉ thấy timeout thì vẫn giữ `(3, 6, 3)` và đối soát, vì ngừng chờ không chứng minh chưa phát sinh chi phí.
4. A không được nhận vì hết token riêng và cũng đã đầy chỗ chờ riêng; không giữ thêm ngân sách cho A. B đủ token, còn một chỗ chung và chỗ riêng nên được nhận, giữ 1 đơn vị; cuối cùng khả dụng 2, queue gồm 1 A và 1 B. Bucket A không được làm giảm bucket B, nhưng B vẫn phải qua mọi trần chung. Lịch luân phiên giữa các tenant đang có việc, kết hợp cận kích thước/thời gian mỗi job, giúp tránh một tenant chiếm lượt mãi; một FIFO tổng đơn thuần không đủ cam kết này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ giới hạn số request không đủ khi các thao tác có kích thước rất khác nhau?
2. `Retry-After` có phải một khoản đặt chỗ đảm bảo được nhận khi hết thời gian chờ không?
3. Vì sao không truyền nguyên mốc `time.monotonic()` từ máy này sang máy khác làm deadline chung?
4. Nếu `Future.cancel()` không hủy được việc đã bắt đầu, khi nào mới được trả chỗ chạy?
5. TTL của bản ghi điều phối hết có đủ căn cứ để hoàn khoản giữ chỗ chi phí không?
6. Vì sao metric không nên dùng mỗi job ID làm một nhãn, và log từ chối cần được giới hạn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một request hợp lệ vẫn có thể giữ CPU, kết nối hoặc tạo kết quả lớn. Cần giới hạn trọng số, số hàng, byte, thời hạn và số lần gọi phụ thuộc để có cận cho từng việc, bên cạnh nhịp nhận việc.
2. Không. Nó hướng dẫn thời điểm thử lại theo trạng thái đã biết, không dành sẵn token, ngân sách hoặc chỗ chạy; lần xét sau vẫn phải kiểm tra các giới hạn đang có hiệu lực.
3. Mốc tham chiếu monotonic cục bộ không xác định như timestamp dùng chung. Chỉ hiệu các lần đọc trên cùng đồng hồ có ý nghĩa; cần hợp đồng deadline/TTL liên máy rồi chuyển thành hạn cục bộ, tính cả thời gian đã chờ và sai lệch đồng hồ.
4. Chỉ trả khi công việc thật đã ngừng dùng tài nguyên liên quan và chỉ trả đúng một lần. Caller hết thời gian chờ hoặc gọi hủy không thành công không làm tài nguyên của worker tự biến mất.
5. Không. TTL chỉ mô tả vòng đời bản ghi, không xác nhận tác dụng phụ bên ngoài. Cần trạng thái nghiệp vụ đáng tin cậy hoặc đối soát trước khi trả phần đã cam kết, nếu không có thể cấp lại ngân sách đã dùng.
6. Job ID tạo số lượng chuỗi metric tăng theo công việc, khiến hệ thống quan sát khó có cận tài nguyên. Dùng nhãn nhóm hữu hạn, còn chi tiết có quyền truy cập và thời gian lưu giữ; gộp hoặc lấy mẫu log để việc từ chối không tự tạo thêm chi phí lớn.

</details>

## 13. Đưa chính sách vào vận hành và phát hành

Khi phát hành ứng dụng Python, xem cấu hình giới hạn là một phần hợp đồng vận hành, không phải vài hằng số rải rác trong mã.

1. **Mô tả thao tác và trần công việc.** Liệt kê nguồn vào, phụ thuộc, cận kích thước, thời hạn và đơn vị chi phí.
2. **Tính tổng theo topology.** Gộp số process, số bản sao, worker nền và pool kết nối để biết trần tài nguyên thực tế.
3. **Định nghĩa khóa và vòng đời trạng thái.** Tách danh tính tin cậy, bộ đếm tạm và sổ ghi nhận bền vững.
4. **Chọn ngữ nghĩa lỗi.** Ghi rõ khi nào từ chối, khi nào suy giảm và khi nào phải đối soát.
5. **Kiểm tra bằng fixture nhỏ.** Dùng đồng hồ và phụ thuộc giả; kiểm tra từng chuyển trạng thái thay vì chờ thời gian thật.
6. **So sánh chính sách đề xuất với hoạt động hợp lệ đã có.** Có thể tính quyết định quan sát từ dữ liệu được phép sử dụng trước khi áp dụng từ chối; không cần sinh thêm lưu lượng. Chế độ quan sát không được bỏ qua trần chi phí bắt buộc.
7. **Áp dụng từng phạm vi có kiểm soát.** Theo dõi khả năng phục vụ, công bằng, thời gian chờ và ngân sách. Duy trì rào chắn tài nguyên cứng ở các tầng cần thiết.
8. **Chuẩn bị quay lui an toàn.** Quay lui phiên bản chính sách không xóa số đã dùng hoặc khoản giữ chỗ. Không tăng giới hạn tự động chỉ vì có nhiều từ chối.

Khi có phản ánh “không tạo được báo cáo”, quy trình chẩn đoán nên bắt đầu từ mã tương quan và lý do từ chối: quyền truy cập, trần kích thước, bucket riêng, ngân sách tổng, queue hay trạng thái phụ thuộc. Không yêu cầu người dùng lặp lại nhiều lần một công việc có thể đã phát sinh chi phí.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả | Cách sửa theo hướng phòng vệ |
|---|---|---|
| Chỉ giới hạn số request | Không kiểm soát được độ lớn từng thao tác | Thêm trọng số, cận kích thước, thời hạn và tổng công việc |
| Chỉ đặt rate limit ở web | CLI và worker không dùng cùng chính sách | Đặt kiểm tra nghiệp vụ tại lớp dịch vụ dùng chung |
| Dùng dictionary cục bộ làm quota toàn cụm | Mỗi process có một ngân sách riêng ngoài ý muốn | Chỉ rõ phạm vi; dùng điều phối chung khi cần |
| Có semaphore nhưng tạo sẵn mọi task | Công việc chờ vẫn giữ bộ nhớ | Giới hạn nhận việc và backlog trước khi tạo task |
| Queue hữu hạn nhưng mục không giới hạn byte | Không biết cận bộ nhớ hoặc lưu trữ | Giới hạn payload và dùng tham chiếu hữu hạn |
| Từ chối sau khi đã làm báo cáo | Tài nguyên chính đã bị tiêu thụ | Kiểm tra và giữ chỗ trước bước tốn kém |
| Trả chỗ khi HTTP timeout | Công việc thật có thể vẫn chạy | Gắn chỗ với vòng đời xử lý thật |
| Hoàn ngân sách khi chưa thấy phản hồi | Có thể cấp lại phần đã thực chi | Giữ trạng thái chưa rõ và đối soát |
| Thử lại không có trần | Công việc và chi phí phát sinh thêm khó kiểm soát | Trần số lần thử, deadline tổng và chống thực hiện trùng |
| Xóa trạng thái khi deploy | Cấp lại quota hoặc mất dấu khoản giữ chỗ | Giữ vòng đời nghiệp vụ độc lập với vòng đời process |
| Ghi log lớn cho mọi từ chối | Lớp quan sát tự tạo thêm chi phí | Dùng metric hữu hạn, gộp log và lấy mẫu có kiểm soát |
| Một chính sách lỗi chung cho mọi chức năng | Có thể chặn việc nhẹ hoặc mở thao tác có phí ngoài ngân sách | Chọn chế độ lỗi theo rủi ro và trần của từng thao tác |

## Checklist trước khi xuất bản

- [ ] Mỗi loại thao tác có đơn vị chi phí, chủ sở hữu chính sách và phiên bản được ghi rõ.
- [ ] Khóa hạn mức lấy từ danh tính đã xác thực; số khóa, độ dài và thời gian giữ trạng thái có trần.
- [ ] Trần riêng theo tenant và trần tổng được kiểm tra trước bước phát sinh chi phí tương ứng.
- [ ] Số hàng, byte vào/ra/trung gian, số lần gọi phụ thuộc và số lần thử lại của mỗi việc đều hữu hạn.
- [ ] Tổng chỗ chạy, backlog và pool kết nối đã tính theo tất cả process, bản sao và worker nền.
- [ ] Deadline không được reset khi chờ queue, thử lại hoặc đổi worker; có phần thời gian dành cho dọn dẹp.
- [ ] Fixture nhỏ kiểm chứng nạp token, từ chối không trừ token và ngân sách không tự hồi theo thời gian bucket.
- [ ] Chỗ chạy chỉ được trả sau khi công việc thật kết thúc, kể cả nhánh lỗi hoặc caller hết thời gian chờ.
- [ ] Giữ chỗ, ghi job và chốt mức dùng có chuyển trạng thái nhất quán, chống chốt trùng; kết quả chưa rõ có luồng đối soát.
- [ ] Phản hồi phân biệt vượt hạn mức, hết năng lực và đầu vào vượt trần; không hứa thời gian hồi ngân sách chưa biết.
- [ ] Metric dùng nhóm nhãn hữu hạn, log được giới hạn và không chứa bí mật hoặc dữ liệu tenant khác.
- [ ] Quay lui phiên bản chính sách không xóa lượng đã dùng hoặc khoản đang giữ chỗ.

## Kết luận

Giới hạn hiệu quả bắt đầu từ một câu hỏi cụ thể: thao tác này được phép tiêu thụ tối đa bao nhiêu tài nguyên, trong phạm vi nào và trước khi ai khác bị ảnh hưởng? Rate limiting chỉ là một phần câu trả lời.

Đối với ứng dụng Python hoàn chỉnh, cần phối hợp giới hạn tốc độ, công việc đồng thời, backlog hữu hạn, cận kích thước, deadline, quota và ngân sách chi phí. Kiểm tra trước khi phát sinh công việc, giữ trạng thái nhất quán giữa các process, đối soát tác dụng phụ chưa rõ và quan sát tính công bằng. Nhờ đó, việc từ chối hoặc trì hoãn trở thành một quyết định có hợp đồng, thay vì một lỗi bất ngờ khi tài nguyên đã hết.

## Tài liệu tham khảo

- [Python 3.12: `time.monotonic`](https://docs.python.org/3.12/library/time.html#time.monotonic): Tra cứu tính đơn điệu và ý nghĩa hiệu thời gian khi nạp token hoặc tính deadline cục bộ.
- [Python 3.12: `threading.BoundedSemaphore`](https://docs.python.org/3.12/library/threading.html#threading.BoundedSemaphore): Tra cứu cấp/trả chỗ cục bộ và lỗi khi trả vượt số chỗ ban đầu.
- [Python 3.12: asyncio Queues](https://docs.python.org/3.12/library/asyncio-queue.html): Tra cứu `maxsize`, `put_nowait()`, `QueueFull` và phạm vi sử dụng của queue trong async code.
- [RFC 6585, mục 4: 429 Too Many Requests](https://datatracker.ietf.org/doc/html/rfc6585#section-4): Tra cứu ý nghĩa phản hồi khi vượt tốc độ và quan hệ với hướng dẫn thử lại.
- [RFC 9110: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after): Tra cứu hai dạng giá trị thời gian HTTP-date và số giây chờ trong phản hồi HTTP.
