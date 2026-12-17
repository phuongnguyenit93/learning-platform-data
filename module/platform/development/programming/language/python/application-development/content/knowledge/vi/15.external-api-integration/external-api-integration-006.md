# Retry có giới hạn với backoff, Retry-After và khóa idempotency cho thao tác có thể thử lại

> **Trọng tâm bài học:** Thiết kế retry có giới hạn cho lời gọi API Python, kết hợp backoff có jitter, tín hiệu `Retry-After` và khóa idempotency ổn định. **Nguyên tắc cốt lõi:** Chỉ gửi lại khi thao tác được phép phát lại, giữ nguyên danh tính nghiệp vụ và dừng khi hết lượt hoặc ngân sách thời gian; timeout không chứng minh server chưa thực hiện.

## Mục tiêu học tập

- Phân biệt một thao tác nghiệp vụ với các lần gửi HTTP và xác định điều kiện cho phép retry.
- Tính số lần gửi, cửa sổ backoff, jitter và ngân sách còn lại theo deadline monotonic.
- Xử lý hai dạng `Retry-After`, giá trị sai định dạng và khoảng chờ vượt deadline mà không gửi sớm.
- Thiết kế vòng đời khóa idempotency qua retry, khởi động lại và đối soát kết quả chưa biết.
- Kiểm chứng chính sách bằng transport, đồng hồ và thời gian chờ giả, không gây tải cho API thật.

Một ứng dụng Python gọi API bên ngoài có thể gặp máy chủ quá tải, giới hạn tần suất hoặc mất kết nối. Gửi lại đôi khi giúp hoàn thành công việc, nhưng cũng có thể tạo hai bản ghi, chiếm hết worker hoặc làm dịch vụ đang lỗi chịu thêm tải. Chính sách retry tốt phải trả lời đồng thời: **có được gửi lại không, chờ bao lâu và khi nào phải dừng?**

Bài này xây dựng một chính sách cho công cụ dòng lệnh, dịch vụ web và tác vụ nền trong phạm vi phát triển ứng dụng Python. Ví dụ chỉ dùng phản hồi giả lập trong bộ nhớ, không gọi dịch vụ thật, không tạo tài nguyên bên ngoài và không cần thư viện HTTP bổ sung.

## 1. Phân biệt lần gửi với thao tác nghiệp vụ

Một **thao tác nghiệp vụ** là ý định như “tạo tác vụ xuất báo cáo cho yêu cầu A”. Một thao tác có thể cần nhiều **lần gửi HTTP**. Retry phải giữ nguyên ý định đó, không biến mỗi lần gửi thành một lần tạo mới.

Xét trường hợp:

```text
Ứng dụng Python       API báo cáo          Cơ sở dữ liệu của API
      | POST tạo tác vụ      |                         |
      |-------------------->| INSERT job-42           |
      |                     |------------------------>|
      |                     | đã commit               |
      |                     |<------------------------|
      |      mất phản hồi   |                         |
      |<--------- X --------|                         |
      | timeout             |                         |
```

Timeout ở client không chứng minh server chưa làm việc. Khi không đọc được phản hồi, kết quả có thể là **chưa biết**, không phải chắc chắn thất bại. Gửi lại một lệnh tạo mới thiếu cơ chế chống trùng có thể tạo thêm `job-43`.

### Điều kiện để cho phép retry

Chỉ retry khi cả ba điều kiện đều đúng:

1. Lỗi có khả năng tạm thời và chính sách của endpoint cho phép thử lại.
2. Gửi lại cùng thao tác không gây thêm tác dụng nghiệp vụ ngoài ý muốn.
3. Vẫn còn lượt gửi, ngân sách thời gian và quyền tiếp tục thực hiện.

Sơ đồ dưới thể hiện một vòng quyết định; “lỗi tạm thời” chỉ gồm các kết quả đã được phân loại theo hợp đồng endpoint, không phải mọi ngoại lệ Python.

```mermaid
flowchart TD
    A["Khóa và payload đã chốt"] --> B["Gửi với ngân sách còn lại"]
    B --> C{"Kết quả thuộc nhóm retry?"}
    C -->|Không| D["Trả phản hồi hoặc lỗi xác định"]
    C -->|Có| E{"Được phép phát lại?"}
    E -->|Không| F["Dừng hoặc đối soát kết quả chưa biết"]
    E -->|Có| G{"Còn lượt gửi?"}
    G -->|Không| F
    G -->|Có| H["Tính Retry-After cộng jitter"]
    H --> I{"Thời gian chờ nhỏ hơn ngân sách?"}
    I -->|Không| F
    I -->|Có| J["Chờ bằng hàm sleep được tiêm"]
    J --> K{"Kiểm tra lại deadline: còn thời gian?"}
    K -->|Không| F
    K -->|Có| B
```

Idempotent nghĩa là gửi cùng yêu cầu nhiều lần có cùng tác động chủ đích như gửi một lần. HTTP xếp các phương thức an toàn, `PUT` và `DELETE` vào nhóm này. Thuộc tính đó không đòi hỏi mọi phản hồi phải giống nhau. [RFC 9110, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

Trong thực tế tích hợp, vẫn cần kiểm tra hợp đồng endpoint:

- Một truy vấn báo cáo không thay đổi dữ liệu thường phù hợp để retry. Dữ liệu trả về có thể thay đổi giữa hai lần đọc.
- Ghi toàn bộ cấu hình vào một tài nguyên có ID cố định khác với lệnh “tăng bộ đếm thêm một”. Đừng suy tính lặp an toàn chỉ từ tên hàm Python.
- Với API xóa tài nguyên, lần sau có thể trả “không tìm thấy”. Chỉ coi đó là đã đạt mục tiêu nếu hợp đồng nghiệp vụ thực sự cho phép.
- Với `POST` tạo tác vụ, cần hợp đồng idempotency được server hỗ trợ hoặc bằng chứng đáng tin rằng lần trước chưa được áp dụng. Tự thêm một header không khiến endpoint có khả năng chống trùng.
- Body dạng file, iterator hoặc stream phải đọc lại được. Retry một stream đã tiêu thụ hết có thể gửi body rỗng dù khóa không đổi.

### Phân loại lỗi trước khi chọn thời gian chờ

Bảng sau là **chính sách mẫu của bài học**, không phải danh sách bắt buộc cho mọi nhà cung cấp:

| Kết quả lần gửi | Chính sách mẫu | Việc cần xác định thêm |
|---|---|---|
| `429` | Cân nhắc retry, đọc `Retry-After` nếu có | Hạn mức nào bị chạm, thao tác có lặp an toàn không |
| `502`, `503`, `504` | Cho vào nhóm có thể retry | Hợp đồng API, khả năng server đã thực hiện thao tác |
| Lỗi kết nối/timeout đã được adapter phân loại là tạm thời | Retry có điều kiện | Có thể đã gửi body hoặc đã commit dù không nhận phản hồi |
| `500` | Không tự thêm vào nhóm retry mặc định | Có thể là lỗi tất định; chỉ thêm khi nhà cung cấp hướng dẫn rõ |
| `400`, `403`, `404`, `422` | Trả lỗi để xử lý, không retry mù | Sửa dữ liệu, quyền hoặc địa chỉ tài nguyên |
| `401` | Không dùng vòng retry mạng để chữa | Nếu có luồng làm mới xác thực thì giới hạn riêng luồng đó |
| `409`, `412` | Xử lý xung đột theo nghiệp vụ | Có thể phải đọc trạng thái hoặc sửa điều kiện, không phát lại nguyên lệnh |
| Lỗi chứng chỉ TLS, URL không hợp lệ, lỗi lập trình | Dừng | Sửa nguyên nhân; không tắt xác minh TLS để retry |

`429` biểu thị giới hạn tần suất và có thể kèm `Retry-After`, nhưng header này không bắt buộc xuất hiện. [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Không dùng `except Exception: retry()` cho mọi lỗi. Lỗi giải mã JSON, thiếu trường dữ liệu hoặc lỗi trong mã xử lý phản hồi không tự trở thành lỗi mạng tạm thời.

## 2. Đặt giới hạn trước khi viết vòng lặp

Một cấu hình mẫu:

| Tham số | Giá trị minh họa | Ý nghĩa |
|---|---:|---|
| `max_attempts` | 4 | Tổng số lần gửi, **bao gồm lần đầu** |
| `attempt_timeout` | 2 giây | Ngân sách tối đa đưa cho một lần gửi |
| `total_timeout` | 10 giây | Ngân sách chung cho các lần gửi và thời gian chờ |
| `base_delay` | 0,5 giây | Cửa sổ backoff đầu tiên |
| `max_delay` | 4 giây | Trần cửa sổ backoff do client tạo |

`max_attempts=4` nghĩa là tối đa ba lần retry. Tên như `retries=4` dễ bị hiểu thành bốn lần gửi thêm, nên phải ghi rõ quy ước trong cấu hình và log.

Dùng một deadline chung:

```text
deadline = monotonic_now + total_timeout
remaining = deadline - monotonic_now
attempt_budget = min(attempt_timeout, remaining)
```

Không cấp lại `total_timeout` mỗi khi lặp. Nếu mỗi lần gửi được chờ 10 giây và được gửi bốn lần, tổng thời gian có thể vượt xa 10 giây, chưa kể backoff.

Dùng `time.monotonic()` để tính thời lượng vì nó không bị thay đổi bởi việc chỉnh đồng hồ hệ thống. Đồng hồ này chỉ phù hợp cho hiệu giữa các mốc, không dùng làm ngày giờ để lưu lịch chạy qua các tiến trình. [Tài liệu Python về `time.monotonic`](https://docs.python.org/3/library/time.html#time.monotonic).

Deadline trong vòng lặp chỉ có tác dụng nếu tầng gửi cũng tôn trọng ngân sách. Một số cấu hình timeout của thư viện HTTP áp dụng riêng cho kết nối hoặc mỗi lần đọc, không phải toàn bộ lần gọi. Adapter phải kiểm soát thời gian tổng hoặc phối hợp với cơ chế hủy ở tầng gọi. Không thể ngắt một hàm đồng bộ đang treo chỉ bằng cách kiểm tra đồng hồ sau khi hàm trả về.

### Tránh nhân số lần retry qua nhiều tầng

Nếu web handler, SDK và HTTP adapter mỗi tầng đều gửi tối đa ba lần, một yêu cầu có thể tạo đến `3 × 3 × 3 = 27` lần gửi xuống dịch vụ cuối. Chọn một tầng chịu trách nhiệm retry, hoặc chia sẻ cùng deadline và ngân sách đã thống nhất.

Giới hạn theo từng thao tác vẫn chưa đủ khi có hàng nghìn thao tác đồng thời. Cần thêm hạn mức concurrency, tốc độ gửi và ngân sách retry chung theo dịch vụ hoặc tenant. Backoff không thay thế các giới hạn đó.

## 3. Tính backoff và tôn trọng Retry-After

### Exponential backoff có trần và jitter

Sau lần gửi thất bại thứ `k`, với `k=1` là lần đầu, chọn cửa sổ:

```text
C_k = min(max_delay, base_delay × 2^(k - 1))
J_k = một số ngẫu nhiên trong [0, C_k]      # full jitter
```

Với cấu hình ở trên:

| Sau lần gửi | Cửa sổ C_k | Một giá trị chờ hợp lệ nếu không có gợi ý từ server |
|---:|---:|---:|
| 1 | 0,5 giây | 0,25 giây |
| 2 | 1 giây | 0,5 giây |
| 3 | 2 giây | 1 giây |

Đây là các giá trị minh họa, không phải mọi client đều chờ đúng một nửa cửa sổ. Trong vận hành, nguồn ngẫu nhiên phân tán thời điểm gửi lại giữa các client. Nếu tất cả cùng chờ đúng 1, 2 rồi 4 giây, chúng có thể cùng đánh vào server ở mỗi mốc.

Công thức triển khai có thể nhân đôi cửa sổ đã được chặn trần sau mỗi lần chờ thay vì tính lũy thừa lớn không cần thiết. Không ngủ sau lần gửi cuối vì đã không còn lượt để sử dụng.

### Hai dạng của Retry-After

`Retry-After` có thể là số nguyên giây không âm hoặc một HTTP-date. Ví dụ cú pháp: `Retry-After: 5` và `Retry-After: Wed, 21 Oct 2015 07:28:00 GMT`. [RFC 9110, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).

Trong chính sách mẫu này, với phản hồi thuộc nhóm được phép retry:

1. Nếu giá trị là số giây hợp lệ, lấy đó làm `R`.
2. Nếu là ngày giờ có múi giờ, tính `R = max(0, thời_điểm_header - UTC_hiện_tại)`.
3. Nếu thiếu hoặc không phân tích được, dùng backoff client và ghi nhận header lỗi ở mức quan sát phù hợp.
4. Nếu có `R`, chọn `wait = R + J_k`. Nếu không có, chọn `wait = J_k`.
5. Nếu thời gian chờ không vừa ngân sách còn lại, dừng hoặc chuyển sang lịch chạy bền vững theo chính sách tác vụ. Không gửi sớm hơn để cố hoàn thành trong deadline.

Cộng jitter **sau** khoảng server đề nghị giúp tránh tất cả client cùng thức dậy ở một mốc. Một lựa chọn khác là `max(R, J_k)`, nhưng khi `R` lớn, nhiều client sẽ vẫn tập trung đúng tại `R`. Bài này dùng phép cộng để giữ cách tính nhất quán.

Các trường hợp biên cần rõ ràng:

| Header/điều kiện | Cách xử lý trong ví dụ |
|---|---|
| `Retry-After: 0` | Vẫn có thể thêm jitter client |
| Ngày giờ đã qua | Quy về `R=0`, không tạo thời gian chờ âm |
| `-1`, `1.5`, chuỗi rỗng, ngày không đọc được | Coi là không hợp lệ, dùng backoff |
| `Retry-After: 60`, còn 3 giây | Dừng, không ngủ 3 giây rồi gửi sớm |
| Server đề nghị 20 giây, `max_delay=4` | Không cắt đề nghị còn 4 giây |
| Phản hồi không thuộc nhóm retry | Không retry chỉ vì có header |

`max_delay` ở đây chỉ chặn cửa sổ backoff của client. Nó không phải quyền ghi đè khoảng nghỉ của server. Có thể đặt thêm ngưỡng “chờ đồng bộ tối đa”; khi vượt ngưỡng, chuyển trạng thái sang chờ xử lý sau, không biến nó thành một lần gửi sớm.

Dạng ngày giờ phụ thuộc độ lệch đồng hồ. Đồng bộ đồng hồ hệ thống và quan sát các header bất thường. Sau khi đổi ngày giờ sang một khoảng giây, dùng deadline monotonic để điều khiển vòng lặp. Không tự động lấy ngày giờ do bên ngoài cung cấp để chỉnh đồng hồ máy.

## 4. Khóa idempotency phải gắn với ý định, không gắn với lần gửi

Giả sử API báo cáo có hợp đồng giả định: cùng tài khoản, cùng endpoint, cùng khóa và cùng payload sẽ tham chiếu cùng một thao tác tạo tác vụ. Header được API này chọn là `Idempotency-Key`. Tên header, thời hạn lưu khóa và cách trả kết quả là một phần của hợp đồng nhà cung cấp, không được suy rằng mọi API đều hỗ trợ giống nhau.

### Vòng đời phía ứng dụng Python

```text
Nhận ý định tạo tác vụ
  -> tạo operation_id và khóa một lần
  -> lưu khóa cùng payload đã chốt vào dữ liệu tác vụ
  -> lần gửi 1: khóa K, payload P
  -> lần gửi 2 nếu hợp lệ: vẫn K, vẫn P
  -> biết kết quả: lưu ID tài nguyên/kết quả
  -> chưa biết kết quả: đối soát bằng operation_id hoặc K nếu API hỗ trợ
```

Các quy tắc quan trọng:

- Sinh khóa trước lần gửi đầu, chẳng hạn bằng UUID ngẫu nhiên. Với tác vụ cần sống qua restart, lưu khóa bền vững trước khi gửi; giữ trong biến cục bộ là chưa đủ.
- Một thao tác mới có khóa mới. Không dùng một hằng số chung cho mọi lần tạo báo cáo.
- Retry của cùng thao tác dùng cùng khóa, endpoint, phạm vi tài khoản và nội dung đã chốt. Không tạo UUID bên trong vòng lặp.
- Nếu sửa payload để thực hiện ý định khác, phải phân biệt với thao tác cũ. Trước tiên làm rõ trạng thái cũ khi nó còn chưa biết kết quả, tránh vô tình tạo cả hai thao tác.
- Khôi phục job từ hàng đợi phải đọc lại khóa đã lưu, không tạo khóa mới vì đó là tiến trình mới.
- Nếu người dùng gửi lại cùng biểu mẫu, ứng dụng cần nhận diện đó có phải cùng ý định hay không. Khóa chỉ ổn định trong một vòng retry nội bộ không tự ngăn hai web request độc lập tạo trùng.

Khóa idempotency không phải mật khẩu hay quyền truy cập. Tuy nhiên nó vẫn là dữ liệu liên kết với thao tác: không nhúng thông tin cá nhân vào khóa, không ghi nguyên khóa cùng token hoặc payload nhạy cảm vào log công khai. Khi cần đối chiếu, dùng định danh nội bộ hoặc giá trị đã băm phù hợp với quy tắc bảo vệ dữ liệu.

### Server phải làm gì để lời hứa chống trùng có ý nghĩa?

Nếu đang thiết kế API Python của chính mình, một mô hình cơ sở dữ liệu có thể gồm:

```text
idempotency_record
  scope              # tenant/tài khoản + phương thức + endpoint
  key
  request_fingerprint
  state              # IN_PROGRESS hoặc COMPLETED
  result_reference   # ID tác vụ hoặc kết quả có thể tái dựng
  expires_at
  UNIQUE(scope, key)
```

Đây là mô hình thiết kế, không phải lược đồ bắt buộc cho mọi ứng dụng. Cách xử lý cần bao phủ:

1. Kiểm tra xác thực, phạm vi và dữ liệu đầu vào; tạo fingerprint từ các trường xác định ý nghĩa yêu cầu. Nếu dùng JSON, quy ước chuẩn hóa phải nhất quán, không chỉ băm chuỗi có thứ tự khóa tùy ý.
2. Chiếm quyền xử lý khóa bằng thao tác nguyên tử và ràng buộc duy nhất. Mô hình “SELECT thấy chưa có rồi INSERT” không có bảo vệ tranh chấp có thể cho hai worker cùng làm.
3. Khi khóa đã tồn tại, so fingerprint. Cùng khóa nhưng nội dung khác phải bị từ chối theo hợp đồng, không âm thầm trả kết quả của nội dung cũ.
4. Nếu thao tác đang chạy, trả trạng thái chờ/xung đột đã quy định; không mở một lần thực thi nữa. Nếu đã hoàn tất, trả hoặc tra lại kết quả đã ghi nhận.
5. Với tác động chỉ ở cùng cơ sở dữ liệu, thiết kế giao dịch để thay đổi nghiệp vụ và bản ghi hoàn tất không tách rời một cách gây trùng khi tiến trình chết. Nếu đã commit trạng thái `IN_PROGRESS` riêng, phải có quy trình phục hồi trạng thái kẹt và đối soát, không xóa khóa rồi làm lại mù.

Tác động ra ngoài cơ sở dữ liệu, như gửi yêu cầu tạo tài nguyên ở dịch vụ khác, không tự nằm trong cùng giao dịch. Có thể cần outbox, khóa ổn định ở hệ thống kế tiếp và đối soát. Idempotency không phải lời bảo đảm “exactly once” cho toàn bộ hệ phân tán.

Thời hạn giữ khóa phải bao phủ cửa sổ retry, trì hoãn hàng đợi và phục hồi được cam kết. Nếu server đã quên khóa, gửi lại có thể bị coi là thao tác mới. Khi kết quả chưa rõ mà khóa gần hết hạn hoặc đã hết hạn, ưu tiên truy vấn trạng thái/đối soát; không đổi khóa để né giới hạn chống trùng.

## 5. Sản phẩm mẫu: bộ điều khiển retry tách khỏi HTTP

**Kịch bản đầu-cuối:** CLI tạo báo cáo ngày cho workspace giả `demo`, dùng khóa `demo-create-report-42` và payload cố định. API giả cam kết chống trùng cho cùng khóa/payload; chuỗi phản hồi là `429` với `Retry-After: 2`, `503`, rồi `201` chứa `job_id=job-42`. Với cấu hình mặc định và nguồn jitter cố định `0.5`, sản phẩm phải trả tác vụ đó sau ba lần gửi, ghi nhận hai khoảng chờ `[2.25, 0.5]`, giữ nguyên khóa và payload. Ghép hai khối Python trong mục này theo thứ tự thành một chương trình mô phỏng độc lập, không cần mạng.

Ví dụ dưới dùng thư viện chuẩn Python 3.11 trở lên. Bộ điều khiển nhận một hàm `send(timeout)` thay vì tự mở kết nối. Thiết kế này giúp kiểm tra chính sách bằng đồng hồ giả và phản hồi giả.

Hợp đồng của `send`:

- Mỗi lần gọi đại diện đúng một lần gửi; không tự retry bên trong.
- Tôn trọng ngân sách `timeout` cho toàn bộ lần gửi, hoặc được bao bởi cơ chế giới hạn tổng thích hợp.
- Chỉ chuyển những lỗi truyền tải tạm thời đã xác định sang `TransientTransportError`.
- Trả phản hồi nhỏ đã đọc/đóng tài nguyên kết nối; ví dụ không xử lý streaming response.
- Giữ nguyên dữ liệu thao tác giữa các lần gọi.

```python
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math
import random
import time


@dataclass(frozen=True)
class Response:
    status: int
    headers: Mapping[str, str] = field(default_factory=dict)
    data: object = None


class TransientTransportError(Exception):
    """Adapter đã phân loại lỗi truyền tải có thể tạm thời."""


class RetryStopped(RuntimeError):
    def __init__(
        self,
        reason: str,
        attempts: int,
        last_response: Response | None,
    ) -> None:
        self.reason = reason
        self.attempts = attempts
        self.last_response = last_response
        super().__init__(f"{reason}; attempts={attempts}")


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 4
    attempt_timeout: float = 2.0
    total_timeout: float = 10.0
    base_delay: float = 0.5
    max_delay: float = 4.0

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_attempts, bool)
            or not isinstance(self.max_attempts, int)
            or self.max_attempts < 1
        ):
            raise ValueError("max_attempts phải là số nguyên >= 1")
        for value in (
            self.attempt_timeout,
            self.total_timeout,
            self.base_delay,
            self.max_delay,
        ):
            if not math.isfinite(value) or value <= 0:
                raise ValueError("Các khoảng thời gian phải dương, hữu hạn")
        if self.base_delay > self.max_delay:
            raise ValueError("base_delay không được lớn hơn max_delay")


def header_value(headers: Mapping[str, str], name: str) -> str | None:
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return None


def retry_after_seconds(value: str | None, now: datetime) -> float | None:
    if value is None:
        return None
    value = value.strip()
    if value and all("0" <= char <= "9" for char in value):
        # Chuỗi số quá lớn có thể thành inf; nó sẽ không vừa deadline.
        return float(value)
    try:
        date = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if date.tzinfo is None:
        return None
    return max(0.0, (date - now).total_seconds())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


RETRYABLE_STATUSES = frozenset({429, 502, 503, 504})


def request_with_retry(
    send: Callable[[float], Response],
    *,
    replay_allowed: bool,
    policy: RetryPolicy = RetryPolicy(),
    clock: Callable[[], float] = time.monotonic,
    wall_now: Callable[[], datetime] = utc_now,
    sleep: Callable[[float], None] = time.sleep,
    random01: Callable[[], float] = random.random,
) -> Response:
    deadline = clock() + policy.total_timeout
    attempts = 0
    window = policy.base_delay
    last_response: Response | None = None
    last_error: TransientTransportError | None = None

    while True:
        remaining = deadline - clock()
        if remaining <= 0:
            raise RetryStopped(
                "deadline", attempts, last_response
            ) from last_error

        attempts += 1
        try:
            response = send(min(policy.attempt_timeout, remaining))
        except TransientTransportError as exc:
            last_error = exc
            last_response = None
            if not replay_allowed:
                raise RetryStopped(
                    "unsafe_to_replay", attempts, None
                ) from exc
        else:
            last_error = None
            last_response = response
            if response.status not in RETRYABLE_STATUSES:
                return response
            if not replay_allowed:
                return response

        if attempts >= policy.max_attempts:
            raise RetryStopped(
                "max_attempts", attempts, last_response
            ) from last_error

        fraction = random01()
        if not 0.0 <= fraction <= 1.0:
            raise ValueError("random01 phải trả số trong [0, 1]")
        delay = fraction * window
        if last_response is not None:
            hint = retry_after_seconds(
                header_value(last_response.headers, "Retry-After"),
                wall_now(),
            )
            if hint is not None:
                delay += hint

        remaining = deadline - clock()
        if delay >= remaining:
            raise RetryStopped(
                "wait_exceeds_budget", attempts, last_response
            ) from last_error
        if delay > 0:
            sleep(delay)
        window = min(policy.max_delay, window * 2.0)
```

Một vài chủ ý của thiết kế:

- `replay_allowed` là quyết định nghiệp vụ của bên gọi, **không** chỉ là phép kiểm tra “đã có header khóa”. Chỉ bật khi hợp đồng chống trùng hoặc tính lặp an toàn đã được xác lập.
- Trả `Response` không đồng nghĩa thành công. Ví dụ `400` được trả ngay để bên gọi xử lý lỗi. Khi không cho gửi lại, `503` cũng được trả ngay.
- Khi dừng do hết lượt, hết thời gian chờ cho phép hoặc lỗi truyền tải không được phát lại, `RetryStopped` chứa số lần gửi và phản hồi gần nhất nếu có. Ngoại lệ gốc của lỗi truyền tải được giữ qua exception chaining.
- Lỗi lập trình hoặc ngoại lệ không được adapter phân loại sẽ thoát ngay. Không bắt lỗi hủy tác vụ để biến nó thành retry.
- Sau khi ngủ, vòng lặp kiểm tra deadline lại. Nếu bộ lập lịch đánh thức trễ, nó không tự động gửi thêm chỉ vì trước khi ngủ vẫn còn thời gian.
- Khi `delay` vừa bằng thời gian còn lại, không còn ngân sách cho lần gửi kế tiếp, nên dừng trước khi ngủ.

Đây là bộ điều khiển đồng bộ. Không gọi trực tiếp nó từ event loop ASGI vì `time.sleep` và transport đồng bộ có thể chặn cả vòng lặp. Với phiên bản bất đồng bộ, cần hàm gửi `async`, `await` thời gian chờ và truyền hủy tác vụ xuống tầng I/O. Tính toán chính sách vẫn giữ nguyên.

### Mô phỏng đầy đủ mà không gửi mạng

Đặt đoạn sau cùng các định nghĩa trên. Đồng hồ giả chỉ tiến khi có lời gọi ngủ giả; các phản hồi giả đến tức thì.

```python
from datetime import timedelta


class FakeClock:
    def __init__(self) -> None:
        self.elapsed = 0.0
        self.origin = datetime(2030, 1, 1, tzinfo=timezone.utc)
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.elapsed

    def now(self) -> datetime:
        return self.origin + timedelta(seconds=self.elapsed)

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.elapsed += seconds


fake = FakeClock()
script = iter([
    Response(429, {"retry-after": "2"}),
    Response(503),
    Response(201, data={"job_id": "job-42"}),
])

# Khóa cố định chỉ phục vụ một thao tác mô phỏng, không dùng chung toàn ứng dụng.
operation_headers = {"Idempotency-Key": "demo-create-report-42"}
payload = b'{"report":"daily","workspace_id":"demo"}'
seen: list[tuple[str, bytes, float]] = []


def send_fake(timeout: float) -> Response:
    seen.append((operation_headers["Idempotency-Key"], payload, timeout))
    return next(script)


result = request_with_retry(
    send_fake,
    replay_allowed=True,  # API giả định đã cam kết chống trùng cho endpoint này.
    clock=fake.monotonic,
    wall_now=fake.now,
    sleep=fake.sleep,
    random01=lambda: 0.5,
)

assert result.status == 201
assert len(seen) == 3
assert {call[0] for call in seen} == {"demo-create-report-42"}
assert {call[1] for call in seen} == {payload}
assert fake.sleeps == [2.25, 0.5]
print(result.status, fake.sleeps, len(seen))
```

Kết quả dự kiến là `201 [2.25, 0.5] 3`:

- Sau lần đầu, cửa sổ là 0,5 giây, jitter là 0,25 giây. Header đề nghị 2 giây, nên chờ tổng cộng 2,25 giây.
- Sau lần thứ hai, cửa sổ tăng lên 1 giây. Không có header nên chờ 0,5 giây.
- Lần thứ ba trả `201`, kết thúc ngay. Không có khoảng ngủ sau thành công.

**Nhánh ngoại lệ của sản phẩm:** Nếu thay phản hồi đầu bằng `429` với `Retry-After: 60` và giữ ngân sách mặc định 10 giây, bộ điều khiển dừng ngay với ngoại lệ `RetryStopped` có `reason="wait_exceeds_budget"`, `attempts=1`, không ngủ và không gửi lần hai. CLI phải báo đã dừng tự động, giữ dữ liệu thao tác để xử lý sau, không khẳng định tác vụ chắc chắn chưa được tạo. Mục kiểm tra bên dưới đưa ra fixture và assert cho chính nhánh vượt ngân sách này với ngân sách 5 giây.

Trong adapter HTTP thật, tạo bytes payload và lấy khóa đã lưu trước vòng retry. Đóng hoặc giải phóng response trước khi chờ để trả kết nối về pool. Đặt giới hạn kích thước phản hồi và header; không giữ một response streaming đang mở qua nhiều lần thử.

## 6. Đưa chính sách vào CLI, dịch vụ web và worker nền

### Công cụ dòng lệnh

Hiển thị số lần đã thử và nguyên nhân dừng ngắn gọn. Cho người dùng hủy trong lúc chờ. Nếu thao tác tạo mới có kết quả chưa rõ, lưu định danh đối soát thay vì khuyên chạy lại bằng một khóa mới. Không ghi “chắc chắn chưa tạo” chỉ vì client timeout.

### Dịch vụ web WSGI hoặc ASGI

Ngân sách gọi API phải nhỏ hơn ngân sách của request đến, có chừa thời gian cho truy vấn dữ liệu, xử lý và gửi phản hồi. Web handler không nên chiếm worker hàng phút để đợi một `Retry-After` dài.

Nếu nghiệp vụ cho phép làm nền, tạo bản ghi tác vụ bền vững và phản hồi theo hợp đồng xử lý bất đồng bộ của ứng dụng. Không báo đã hoàn tất khi mới đưa vào hàng đợi. Với ASGI, dùng I/O và thời gian chờ bất đồng bộ; với WSGI, việc ngủ vẫn giữ một worker hoặc thread, nên cần cân nhắc tải.

### Hàng đợi tác vụ

Khi phải chờ lâu, có thể lưu `next_attempt_at`, khóa idempotency, payload đã chốt và số lần đã gửi vào bản ghi tác vụ. Bộ lập lịch chỉ phát lại khi đến hạn. Vì tiến trình mới có mốc monotonic khác, lịch bền vững phải dùng thời điểm UTC và chuyển sang ngân sách monotonic trong từng lần chạy.

Không cấp lại một vòng `max_attempts=4` vô hạn sau mỗi lần hàng đợi giao lại job. Phải có giới hạn tổng theo thao tác, thời hạn kết thúc nghiệp vụ và nơi lưu job đã dừng để xử lý/đối soát. Cũng tránh để hàng đợi retry và SDK retry chồng lên nhau mà không biết tổng số lần gửi.

Dừng retry không nhất thiết đồng nghĩa thao tác nghiệp vụ thất bại. Nên phân biệt các trạng thái ứng dụng như:

| Trạng thái | Ý nghĩa |
|---|---|
| Hoàn tất | Đã có kết quả đáng tin và lưu liên kết tài nguyên |
| Bị từ chối | Có lỗi xác định cần sửa dữ liệu/quyền hoặc nghiệp vụ không chấp nhận |
| Chờ thử lại | Được phép thử tiếp, có lịch và còn ngân sách tổng |
| Chưa biết kết quả | Không đủ bằng chứng đã thực hiện hay chưa, cần đối soát |
| Đã dừng tự động | Không tự gửi thêm; có thể vẫn phải xác minh kết quả cuối |

### Quan sát và bảo vệ dịch vụ bên ngoài

Ghi sự kiện có cấu trúc cho mỗi quyết định retry: tên dịch vụ/endpoint mẫu, operation ID nội bộ, lần gửi, mã phản hồi hoặc loại lỗi, nguồn thời gian chờ, số giây chờ, ngân sách còn lại và lý do dừng. Không đưa token, body đầy đủ hoặc khóa nhạy cảm vào log. Không dùng operation ID hay khóa idempotency làm nhãn metric vì số giá trị khác nhau sẽ tăng không giới hạn.

Theo dõi riêng tỷ lệ thao tác phải retry, số lần gửi trên mỗi thao tác, tỷ lệ cứu được sau retry, tổng thời gian và số thao tác chưa biết kết quả. Nếu retry tăng mạnh nhưng tỷ lệ cứu được thấp, tăng số lần gửi thường không phải cách xử lý tốt. Giảm tải, giới hạn đồng thời hoặc tạm ngừng gọi theo circuit breaker có thể cần thiết.

Không đổi tài khoản, khóa API hoặc địa chỉ gửi để né `429`. Chính sách phải giảm tải và tôn trọng hạn mức đã được cấp.

## 7. Kiểm tra chính sách bằng lỗi giả lập

Không kiểm thử các ca lỗi bằng cách làm quá tải API thật. Tiêm đồng hồ, nguồn ngẫu nhiên, hàm ngủ và transport giả để kết quả tái lập được. Các ca quan trọng:

| Kịch bản | Điều cần chứng minh |
|---|---|
| `200` ngay lần đầu | Một lần gửi, không ngủ |
| `400` có cả `Retry-After` | Không retry, không ngủ |
| `503` rồi `200`, được lặp | Giữ nguyên thao tác, có một khoảng backoff |
| Luôn `503`, tối đa bốn lần | Đúng bốn lần gửi, không ngủ sau lần thứ tư |
| Lỗi truyền tải, không được lặp | Một lần gửi, báo `unsafe_to_replay` |
| `503`, không được lặp | Trả phản hồi ngay, không gửi tiếp |
| `429`, header dài hơn deadline | Dừng trước khi ngủ, không gửi sớm |
| Header ngày tương lai/quá khứ | Đổi thành khoảng chờ dương/0 đúng cách |
| Header sai định dạng | Dùng backoff, không làm hỏng vòng lặp |
| Hàm ngủ đánh thức quá trễ | Kiểm tra lại deadline, không phát thêm request |
| Tác vụ khởi động lại | Đọc lại cùng khóa và số lần gửi đã lưu |
| Hai worker cùng nhận một thao tác | Lớp dữ liệu/server ngăn thực hiện trùng, không chỉ có kiểm tra trong RAM |

Ví dụ ca ngân sách chờ không đủ, dùng lại `FakeClock`:

```python
fake = FakeClock()
calls: list[float] = []


def rate_limited(timeout: float) -> Response:
    calls.append(timeout)
    return Response(429, {"Retry-After": "60"})


try:
    request_with_retry(
        rate_limited,
        replay_allowed=True,
        policy=RetryPolicy(total_timeout=5.0),
        clock=fake.monotonic,
        wall_now=fake.now,
        sleep=fake.sleep,
        random01=lambda: 0.5,
    )
except RetryStopped as exc:
    assert exc.reason == "wait_exceeds_budget"
    assert exc.attempts == 1
else:
    raise AssertionError("Phải dừng vì không đủ ngân sách chờ")

assert len(calls) == 1
assert fake.sleeps == []

now = datetime(2015, 10, 21, 7, 27, 55, tzinfo=timezone.utc)
assert retry_after_seconds("Wed, 21 Oct 2015 07:28:00 GMT", now) == 5.0
assert retry_after_seconds("Wed, 21 Oct 2015 07:27:00 GMT", now) == 0.0
assert retry_after_seconds("-1", now) is None
assert retry_after_seconds("1.5", now) is None
```

Những assert này là ví dụ tự kiểm tra, không phải bằng chứng một nhà cung cấp thực sự có idempotency. Muốn tích hợp thật, còn phải kiểm tra hợp đồng và hành vi trong môi trường thử nghiệm được phép của nhà cung cấp, gồm khóa trùng, payload khác, request đồng thời và thời hạn lưu khóa.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sinh UUID mới trong mỗi lần lặp hoặc mỗi lần worker khởi động lại | Server nhìn thấy thao tác mới, có thể tạo nhiều tác vụ sau một timeout | Sinh khóa trước lần gửi đầu, lưu cùng payload và đọc lại khi phục hồi; dùng lại đúng khóa cho cùng ý định |
| Retry mọi `Exception` hoặc mọi `4xx` | Lỗi lập trình, dữ liệu sai và lỗi quyền bị che giấu; thêm tải nhưng không sửa nguyên nhân | Chỉ bắt `TransientTransportError` do adapter phân loại và dùng allowlist trạng thái theo endpoint; trả `400` ngay |
| Cắt `Retry-After: 60` xuống `max_delay=4` | Nhầm trần backoff client với chỉ dẫn server, gửi sớm và tiếp tục chạm rate limit | Giữ nguyên khoảng đề nghị; nếu vượt ngân sách thì dừng hoặc lưu lịch chạy sau, không đổi tài khoản để né hạn mức |
| Chỉ đặt số lần retry, không có deadline chung | Mỗi lần gửi và mỗi khoảng ngủ tiếp tục dùng ngân sách mới, chiếm worker quá lâu | Tính deadline một lần bằng monotonic; trước mỗi lần gửi cấp `min(attempt_timeout, remaining)`, kiểm tra lại sau ngủ |
| Cố định thời gian chờ giống nhau cho mọi client | Các client tỉnh dậy đồng loạt, gây đợt tải lặp lại khi server đang yếu | Dùng jitter trong cửa sổ backoff có trần; khi có header, ví dụ này cộng jitter sau khoảng server đề nghị |
| Bật retry ở web handler, SDK và adapter cùng lúc | Số lần gửi nhân theo các tầng, vượt giới hạn dự kiến và hạn mức nhà cung cấp | Chọn một tầng sở hữu retry, tắt retry ngầm ở tầng khác hoặc chia sẻ cùng ngân sách có thể kiểm chứng |
| Dùng `time.sleep` trong handler ASGI hoặc giữ response mở lúc ngủ | Chặn event loop hoặc chiếm connection pool, làm các request khác bị chậm | Dùng transport và sleep bất đồng bộ trong ASGI; đọc/đóng response trước khi chờ; không nuốt tín hiệu hủy |

## Bài thực hành

Chỉ dùng dữ liệu giả và các hàm đã định nghĩa trong bài. Các bài độc lập; mỗi ca mới bắt đầu bằng đồng hồ và bộ đếm riêng, không kế thừa trạng thái ca trước.

### Bài 1. Tính lịch gửi của CLI

Một CLI Python tạo tác vụ xuất báo cáo trên API giả. Hợp đồng giả xác nhận cùng khóa và payload không tạo tác vụ thứ hai trong 24 giờ. CLI lưu khóa trước lần gửi đầu. Cho cấu hình:

- `max_attempts=4`, `attempt_timeout=2` giây, `total_timeout=6` giây.
- `base_delay=0.5` giây, `max_delay=4` giây.
- Các lần gửi giả đến tức thì. Nguồn jitter luôn trả `0.5`.
- Lần gửi đầu trả `503`, không có header.
- Lần gửi thứ hai trả `429`, kèm `Retry-After: 5`.
- Nếu có lần thứ ba thì nó sẽ trả `201`.

Hãy xác định:

1. Có thực sự diễn ra lần gửi thứ ba không? Tổng thời gian chờ trước nó là bao nhiêu?
2. Nếu riêng header ở lần thứ hai đổi thành `Retry-After: 6`, điều gì thay đổi?
3. Nếu lần thứ ba bị timeout sau khi server đã tạo tác vụ, cần giữ nguyên những dữ liệu nào và không được kết luận điều gì?
4. Nếu ngày hôm sau mới phát hiện kết quả còn chưa rõ và khóa đã ngoài thời hạn cam kết, vì sao không nên tạo khóa mới rồi retry ngay?

**Đầu ra:** Bảng các lần gửi, thời gian chờ, ngân sách còn lại trong hai cấu hình header và phần giải thích cho bốn câu hỏi trên.

### Bài 2. Kiểm tra biên của Retry-After

Cho `now = datetime(2015, 10, 21, 7, 27, 55, tzinfo=timezone.utc)` và lần lượt các đầu vào `"5"`, `"0"`, `"Wed, 21 Oct 2015 07:28:00 GMT"`, `"Wed, 21 Oct 2015 07:27:00 GMT"`, `"1.5"`, `"-1"`, `None`. Không thực hiện lời gọi mạng.

**Yêu cầu đầu ra:** Bảng bảy giá trị trả về của `retry_after_seconds` và assert tương ứng. Sau đó xác định khoảng chờ khi phản hồi `429` có header `"5"`, cửa sổ jitter 1 giây, `random01=0.5`; quyết định có ngủ/gửi tiếp không nếu ngân sách còn đúng 5,5 giây. Giải thích vì sao header sai định dạng không đồng nghĩa được retry mọi phản hồi.

### Bài 3. Chứng minh điều kiện dừng bằng fixture

Dùng `RetryPolicy()`, `FakeClock` và `random01=lambda: 0.5`. Tạo riêng ba transport giả: A trả `Response(400, {"Retry-After": "60"})` với `replay_allowed=True`; B ném `TransientTransportError("mất phản hồi giả")` với `replay_allowed=False`; C luôn trả `Response(503)` với `replay_allowed=True`. Mỗi transport tăng bộ đếm trong RAM và không tự retry.

**Yêu cầu đầu ra:** Ba ca kiểm tra độc lập, assert đúng phản hồi hoặc `RetryStopped.reason`, số lần gửi và danh sách `fake.sleeps`. Với ca C, chứng minh không có khoảng ngủ sau lần cuối. Không bắt ngoại lệ bằng `except Exception` để làm test luôn đạt.

### Bài 4. Phục hồi thao tác sau khi worker chết

Hợp đồng API giả giữ khóa 24 giờ. Bản ghi tác vụ đã lưu `operation_id=op-42`, khóa `demo-create-report-42`, payload tạo báo cáo ngày cho workspace `demo`, `attempts_used=1` sau một lần timeout chưa biết kết quả. Hai worker cùng nhận lại bản ghi ở giờ thứ nhất; giới hạn tổng là bốn lần gửi. Ở giờ thứ 25, tác vụ vẫn chưa có kết quả đáng tin.

**Yêu cầu đầu ra:** Thiết kế bản ghi phục hồi và bảng quyết định cho ba nhánh: worker giành được quyền xử lý ở giờ thứ nhất, worker còn lại không giành được quyền, và xử lý ở giờ thứ 25. Nêu cách bảo toàn khóa/payload, số lượt tối đa còn lại, giới hạn concurrency/rate limit và hành động khi khóa hết hạn. Không yêu cầu viết server thật; thể hiện tối thiểu ba tiêu chí nghiệm thu có thể kiểm tra trên mô hình giả.

## Câu hỏi tự kiểm tra

1. Vì sao hai phản hồi `DELETE` khác nhau không tự phủ nhận tính idempotent của thao tác?
2. Có header `Idempotency-Key` đã đủ để đặt `replay_allowed=True` chưa? Cần kiểm tra điều gì ở server?
3. Vì sao tính deadline dùng monotonic nhưng đọc HTTP-date của `Retry-After` lại cần đồng hồ UTC?
4. Vì sao `max_delay` không được cắt ngắn thời gian chờ mà server đề nghị?
5. Dừng ở `max_attempts` có đồng nghĩa thao tác nghiệp vụ chắc chắn chưa thành công không?
6. Vì sao chỉ kiểm tra “khóa chưa có” trong RAM hoặc `SELECT` rồi `INSERT` không đủ khi hai worker chạy đồng thời?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1. Tính lịch gửi của CLI

1. Sau lần đầu chờ `0.5 × 0.5 = 0.25` giây. Sau lần thứ hai chờ `5 + 1 × 0.5 = 5.5` giây. Tổng là `5.75` giây, còn `0.25` giây nên có lần gửi thứ ba với ngân sách tối đa `0.25` giây. Theo giả định phản hồi tức thì, nhận `201` và dừng.
2. Khoảng chờ tiếp theo là `6.5` giây, trong khi còn `5.75` giây. Dừng ngay sau lần gửi thứ hai với lý do không đủ ngân sách chờ; không ngủ rút ngắn, không có lần gửi thứ ba.
3. Giữ khóa, payload đã chốt, phạm vi endpoint/tài khoản, số lần đã gửi và định danh đối soát. Không kết luận “chưa tạo” từ timeout. Kiểm tra ngân sách còn lại trước mọi retry; nếu không thể tiếp tục an toàn thì tra trạng thái hoặc đưa vào quy trình đối soát.
4. Server có thể đã quên khóa cũ dù tác vụ đã tồn tại. Khóa mới không liên kết chắc chắn với ý định trước và có thể tạo bản thứ hai. Cần đối soát kết quả trước, thay vì coi hết thời hạn chống trùng là bằng chứng chưa thực hiện.

Bảng lịch ở cấu hình header 5 giây:

| Lần gửi | Mốc gửi giả | Ngân sách lần gửi tối đa | Khoảng chờ sau phản hồi |
|---:|---:|---:|---:|
| 1 | 0 giây | 2 giây | 0,25 giây |
| 2 | 0,25 giây | 2 giây | 5,5 giây |
| 3 | 5,75 giây | 0,25 giây | Không chờ vì nhận `201` |

Ở cấu hình header 6 giây, hai lần gửi vẫn ở mốc 0 và 0,25 giây với ngân sách tối đa 2 giây mỗi lần. Sau lần hai cần chờ 6,5 giây nhưng chỉ còn 5,75 giây; dừng tại mốc 0,25 giây, không có lần ba. Mọi thời lượng gửi bằng 0 theo đề nên bảng chỉ cộng các khoảng ngủ.

### Bài 2. Kiểm tra biên của Retry-After

| Đầu vào | Kết quả |
|---|---|
| `"5"` | `5.0` |
| `"0"` | `0.0` |
| `"Wed, 21 Oct 2015 07:28:00 GMT"` | `5.0` |
| `"Wed, 21 Oct 2015 07:27:00 GMT"` | `0.0` |
| `"1.5"` | `None` |
| `"-1"` | `None` |
| `None` | `None` |

Số giây phải là số nguyên không âm; ngày quá khứ được chặn về 0 để không ngủ âm. Có thể kiểm tra đầy đủ bằng:

```python
now = datetime(2015, 10, 21, 7, 27, 55, tzinfo=timezone.utc)
cases = [
    ("5", 5.0),
    ("0", 0.0),
    ("Wed, 21 Oct 2015 07:28:00 GMT", 5.0),
    ("Wed, 21 Oct 2015 07:27:00 GMT", 0.0),
    ("1.5", None),
    ("-1", None),
    (None, None),
]
for value, expected in cases:
    assert retry_after_seconds(value, now) == expected
```

Khoảng chờ là `5 + 1 × 0.5 = 5.5` giây. Vì bằng đúng ngân sách còn lại, bộ điều khiển dừng với `wait_exceeds_budget` trước khi ngủ, không còn thời gian dành cho lần gửi sau. Header sai chỉ khiến chọn backoff client; phân loại trạng thái và quyền phát lại vẫn phải được kiểm tra trước.

### Bài 3. Chứng minh điều kiện dừng bằng fixture

A phải trả `400` sau một lần gửi, không ngủ: header không biến lỗi dữ liệu thành lỗi tạm thời. B phải dừng `unsafe_to_replay` sau một lần gửi, không ngủ: lỗi truyền tải có thể đã xảy ra sau khi server thực hiện. C phải dừng `max_attempts` sau bốn lần gửi, chỉ ngủ `[0.25, 0.5, 1.0]` vì kiểm tra hết lượt đứng trước tính thời gian chờ.

Đoạn kiểm tra dưới ghép sau các định nghĩa của sản phẩm mẫu, không mở kết nối:

```python
for label in ("A", "B", "C"):
    fake = FakeClock()
    calls = []

    def fixture(timeout: float) -> Response:
        calls.append(timeout)
        if label == "A":
            return Response(400, {"Retry-After": "60"})
        if label == "B":
            raise TransientTransportError("mất phản hồi giả")
        return Response(503)

    try:
        response = request_with_retry(
            fixture,
            replay_allowed=(label != "B"),
            clock=fake.monotonic,
            wall_now=fake.now,
            sleep=fake.sleep,
            random01=lambda: 0.5,
        )
    except RetryStopped as exc:
        assert label in {"B", "C"}
        assert exc.reason == {
            "B": "unsafe_to_replay", "C": "max_attempts"
        }[label]
        assert exc.attempts == (1 if label == "B" else 4)
        if label == "B":
            assert exc.last_response is None
        else:
            assert exc.last_response is not None
            assert exc.last_response.status == 503
    else:
        assert label == "A"
        assert response.status == 400
    assert len(calls) == (4 if label == "C" else 1)
    assert fake.sleeps == ([0.25, 0.5, 1.0] if label == "C" else [])
```

### Bài 4. Phục hồi thao tác sau khi worker chết

Bản ghi cần giữ `operation_id`, khóa, phạm vi tài khoản/phương thức/endpoint, payload đã chốt hoặc tham chiếu bất biến, `attempts_used`, thời hạn nghiệp vụ, thời điểm hết hạn cam kết khóa, trạng thái kết quả và thông tin quyền xử lý có thể phục hồi. Nếu có lịch chờ, lưu `next_attempt_at` theo UTC, không lưu mốc monotonic xuyên tiến trình. Bộ đếm lần gửi và quyền xử lý phải được cập nhật nguyên tử theo mô hình đã chọn.

| Nhánh | Quyết định | Vì sao |
|---|---|---|
| Worker giành quyền ở giờ thứ nhất | Đọc lại đúng khóa/payload; kiểm tra thời hạn và lịch chờ, tối đa ba lần gửi còn lại trong toàn bộ thao tác | Khởi động lại không tạo ý định mới và không cấp lại bốn lượt |
| Worker không giành quyền | Không gửi; theo dõi trạng thái hoặc đợi lịch nhận lại hợp lệ | Hai worker không được cùng tạo hiệu ứng chỉ vì đọc chung bản ghi |
| Ở giờ thứ 25 chưa rõ kết quả | Dừng phát lại tự động và đối soát theo API/hồ sơ nghiệp vụ được phép; không sinh khóa mới để thử ngay | Ngoài thời hạn giữ khóa, ngay cả khóa cũ cũng có thể bị server coi là thao tác mới |

Giới hạn concurrency và tốc độ phải chia sẻ theo phạm vi dịch vụ/tài khoản, không chỉ là bộ đếm riêng của từng worker. Ba tiêu chí nghiệm thu tối thiểu: (1) hai worker giả tranh cùng bản ghi chỉ có một bên được gọi transport; (2) mọi lần phục hồi dùng cùng khóa/payload, tổng số lần gửi không vượt bốn; (3) nhánh giờ thứ 25 không gọi transport tạo mới và để lại trạng thái cần đối soát. Thêm tiêu chí về lịch chờ: không gọi trước `next_attempt_at` hoặc khi hạn mức chung chưa cho phép. Nếu tiến trình chết ở khe giữa ghi nhận lần gửi và I/O, ưu tiên không vượt ngân sách và đối soát thay vì đoán chắc request chưa đi.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Tính idempotent xét tác động chủ đích, không đòi mã phản hồi giống nhau. Xóa lần đầu và lần sau báo không còn tài nguyên vẫn có thể để lại cùng trạng thái đích; cách diễn giải thành công phải theo hợp đồng endpoint.
2. Chưa đủ. Server phải có hợp đồng chống trùng phù hợp với endpoint, phạm vi khóa, payload, thời hạn giữ khóa và xử lý tranh chấp; header do client tự đặt không tạo khả năng đó.
3. Monotonic đo thời lượng mà không bị chỉnh đồng hồ hệ thống. HTTP-date là thời điểm lịch UTC nên phải đổi thành khoảng chờ bằng đồng hồ thực trước, sau đó áp dụng ngân sách monotonic; lệch đồng hồ vẫn cần được quan sát.
4. `max_delay` chỉ chặn cửa sổ backoff client. Cắt ngắn chỉ dẫn server có thể vi phạm hạn mức hoặc gửi khi server chưa sẵn sàng; nếu không thể chờ thì dừng/lên lịch sau.
5. Không. Server có thể đã commit nhưng phản hồi bị mất. Hết lượt chỉ chứng minh client không tự gửi thêm, còn kết quả nghiệp vụ có thể cần đối soát bằng danh tính thao tác đã lưu.
6. Hai worker có thể cùng đọc thấy chưa có trước khi bên nào ghi. Cần thao tác nguyên tử, ràng buộc duy nhất theo phạm vi khóa và quản lý trạng thái xử lý/kết quả, kèm phục hồi nếu tiến trình chết.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ `max_attempts` bao gồm lần đầu và kiểm tra số lần gửi không vượt giới hạn tổng sau phục hồi.
- [ ] Có allowlist lỗi tạm thời theo hợp đồng endpoint; ca `400` không bị retry dù có header.
- [ ] Chỉ bật quyền phát lại khi phương thức/nghiệp vụ hoặc hợp đồng idempotency đã cho phép.
- [ ] Khóa, payload và phạm vi thao tác không đổi qua các lần thử; dữ liệu cần phục hồi được lưu trước lần gửi đầu.
- [ ] Deadline chung dùng monotonic; adapter tôn trọng ngân sách cả lần gọi và vòng lặp kiểm tra lại sau ngủ.
- [ ] Fixture chứng minh backoff tăng có trần, có jitter và không ngủ sau lần gửi cuối.
- [ ] Kiểm tra `Retry-After` dạng giây, HTTP-date, quá khứ, sai định dạng và vượt ngân sách; không gửi sớm hơn chỉ dẫn hợp lệ.
- [ ] Không có retry ngầm nhân tầng; concurrency và tốc độ gửi chung tuân thủ hạn mức nhà cung cấp.
- [ ] Response được giải phóng trước khi chờ; luồng ASGI dùng I/O/sleep bất đồng bộ và tôn trọng hủy tác vụ.
- [ ] Ca timeout chưa rõ kết quả, tranh chấp worker và khóa hết hạn đều có đường đối soát, không tự đổi khóa để tạo lại.
- [ ] Log/metric có số lần gửi, thời gian chờ và lý do dừng, không lộ token/payload nhạy cảm hoặc dùng khóa làm nhãn metric.
- [ ] Mọi ví dụ lỗi được thử bằng mock trong RAM; không gây tải lên API thật và không né `429` bằng tài khoản khác.

## Tổng kết

Điểm cốt lõi là giữ được danh tính của thao tác trong khi giới hạn sức ép lên hệ thống: **chỉ gửi lại khi an toàn, chờ đúng chính sách và dừng có thông tin khi không còn điều kiện tiếp tục**.

## Tài liệu tham khảo

- [RFC 9110, mục 9.2.2: Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): Tra định nghĩa tính idempotent theo tác động chủ đích và điều kiện retry cho phương thức không idempotent.
- [RFC 9110, mục 10.2.3: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): Tra hai dạng giá trị của header và ý nghĩa khoảng chờ trước khi gửi tiếp.
- [RFC 6585, mục 4: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): Tra trạng thái giới hạn tần suất và việc phản hồi có thể kèm `Retry-After`.
- [Python: time.monotonic](https://docs.python.org/3/library/time.html#time.monotonic): Tra đặc tính đồng hồ đơn điệu dùng đo thời lượng và giới hạn khi dùng mốc thời gian ngoài tiến trình hiện tại.
