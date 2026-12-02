# Trạng thái nhất quán trễ của API và thời gian chờ tài nguyên

Khi công cụ Infrastructure as Code (IaC) gửi yêu cầu tạo hoặc cập nhật tài nguyên, API có thể trả về thành công trước khi mọi thành phần của nền tảng đã nhìn thấy thay đổi. Một lần đọc ngay sau lần ghi đôi khi chưa tìm thấy tài nguyên; một dịch vụ vừa được tạo có thể chưa nhận được cấu hình mạng hoặc quyền truy cập mới. Đây là biểu hiện của **nhất quán trễ (eventual consistency)** và các thao tác cấp phát **bất đồng bộ (asynchronous)**.

Nếu pipeline giả định rằng API trả về thành công đồng nghĩa tài nguyên đã sẵn sàng cho bước tiếp theo, quy trình có thể thất bại ngẫu nhiên. Trong module **DEVOPS_IAC_FUNDAMENTALS**, việc hiểu độ trễ giữa yêu cầu, trạng thái được ghi nhận và khả năng sử dụng thực tế giúp thiết kế quy trình chờ, retry và hội tụ an toàn, đồng thời tránh tạo thêm tài nguyên do gửi lại yêu cầu không cần thiết.

## API thành công chưa chắc tài nguyên đã sẵn sàng

Một yêu cầu quản lý tài nguyên thường trải qua nhiều mốc:

1. Client gửi yêu cầu tạo hoặc cập nhật.
2. API xác thực yêu cầu và tiếp nhận thao tác.
3. Nền tảng ghi nhận yêu cầu hoặc đưa công việc vào hàng đợi.
4. Các dịch vụ nội bộ thực hiện cấp phát, cấu hình và lan truyền thay đổi.
5. Tài nguyên đạt trạng thái hoạt động và các API liên quan có thể quan sát trạng thái mới.
6. Ứng dụng hoặc tài nguyên phụ thuộc có thể sử dụng tài nguyên đó.

Các mốc này có thể xảy ra ở những thời điểm khác nhau. Tùy API, phản hồi có thể là:

- **Hoàn tất đồng bộ:** phản hồi cho biết thao tác đã hoàn tất theo hợp đồng API.
- **Đã tiếp nhận:** API trả về mã như `202 Accepted` cùng mã thao tác hoặc URL để theo dõi tiến trình.
- **Đã tạo đối tượng nhưng còn khởi tạo:** API trả về ID và trạng thái như `PENDING`, `PROVISIONING` hoặc `CREATING`.
- **Đã ghi nhận nhưng chưa lan truyền:** API ghi nhận thay đổi, nhưng một số endpoint hoặc thành phần khác chưa quan sát được ngay.

Vì vậy, cần đọc đúng ý nghĩa phản hồi theo tài liệu API. Mã HTTP thành công có thể chỉ xác nhận rằng yêu cầu đã được tiếp nhận; nó không mặc nhiên xác nhận dịch vụ đã sẵn sàng nhận tải hoặc mọi bản sao đã cập nhật.

## Nhất quán trễ là gì?

**Eventual consistency** là mô hình trong đó một thay đổi đã được chấp nhận nhưng không xuất hiện đồng thời ở mọi bản sao hoặc mọi điểm đọc. Nếu không có thay đổi mới và hệ thống hoạt động bình thường, các bản sao sẽ dần hội tụ về cùng một giá trị.

Ví dụ, sau khi tạo một tài nguyên mạng, API tạo trả về ID ngay. Một API truy vấn khác có thể chưa tìm thấy ID đó trong một khoảng thời gian ngắn vì dữ liệu đang được lan truyền. Một lần đọc trả về `NotFound` ngay sau lần ghi có thể là độ trễ nhất quán tạm thời; nó cũng có thể là ID sai, sai tài khoản, sai vùng hoặc lỗi thực sự. Quy trình phải phân biệt các trường hợp này trước khi quyết định retry.

Một số nền tảng cung cấp trạng thái cấp phát như `Creating`, `Updating`, `Succeeded`, `Failed` hoặc `Deleting`. Những trạng thái này giúp xác định tiến trình, nhưng ý nghĩa chính xác và mức độ sẵn sàng vẫn phụ thuộc dịch vụ. Một tài nguyên có trạng thái cấp phát thành công có thể vẫn cần bước kiểm tra riêng như kết nối mạng, health check hoặc xác minh quyền truy cập.

## Thời gian chờ tài nguyên và readiness

**Thời gian chờ (wait time)** là khoảng thời gian quy trình dành để đợi một điều kiện cụ thể đạt được. Điều kiện đó nên được định nghĩa rõ, thay vì chỉ đợi một số giây rồi giả định mọi thứ đã xong.

Có thể phân biệt một số mốc readiness:

| Mốc | Điều kiện cần xác nhận | Ví dụ |
| --- | --- | --- |
| Request accepted | API đã tiếp nhận yêu cầu | Nhận operation ID hoặc resource ID |
| Resource visible | API truy vấn đã nhìn thấy đối tượng | Truy vấn được VPC hoặc database theo ID |
| Provisioning complete | Nền tảng báo cấp phát hoàn tất | `provisioningState = Succeeded` |
| Configuration propagated | Cấu hình đã lan truyền đến thành phần liên quan | Route hoặc policy mới có hiệu lực |
| Service ready | Dịch vụ đáp ứng kiểm tra hoạt động | Health endpoint trả kết quả tốt, kết nối database thành công |

Không phải mọi công việc đều cần chờ đến tất cả các mốc. Hãy chọn điều kiện phù hợp với bước phụ thuộc tiếp theo. Ví dụ, bước tạo subnet có thể chỉ cần VPC đã được nhận diện và ở trạng thái cho phép tạo subnet; bước triển khai ứng dụng có thể cần endpoint dịch vụ hoạt động và health check đạt yêu cầu.

## Quan hệ phụ thuộc của IaC không thay thế kiểm tra sẵn sàng

Công cụ IaC thường xây dựng đồ thị phụ thuộc từ các tham chiếu trong cấu hình. Với Terraform, tham chiếu thuộc tính của tài nguyên thường tạo ra cạnh phụ thuộc và bảo đảm thao tác của tài nguyên được tham chiếu được thực hiện trước thao tác của tài nguyên phụ thuộc.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}
```

Terraform biết subnet phụ thuộc VPC và sắp xếp thứ tự thao tác. Tuy nhiên, mức độ chờ sau mỗi API call phụ thuộc vào cách provider triển khai thao tác tạo tài nguyên và hợp đồng của API. Provider có thể có waiter để chờ trạng thái cấp phát hoàn tất; với dịch vụ khác, thao tác tạo có thể kết thúc sớm hơn và một bước xác minh bổ sung mới phát hiện dịch vụ chưa sẵn sàng.

`depends_on` cũng chỉ khai báo thứ tự phụ thuộc giữa các đối tượng trong đồ thị. Nó không tự tạo ra phép kiểm tra health, không đảm bảo mọi cấu hình đã lan truyền và không thay thế waiter hoặc readiness probe. Nếu bước sau cần một điều kiện cụ thể, điều kiện đó cần được biểu diễn bằng cơ chế chờ hoặc kiểm tra phù hợp.

Ví dụ, một máy ảo phụ thuộc vào subnet có thể được tạo sau subnet, nhưng điều đó không có nghĩa dịch vụ bên trong máy đã khởi động. Tương tự, việc tạo role trước khi triển khai workload không đảm bảo mọi dịch vụ xác thực đã nhìn thấy quyền mới ngay lập tức.

## Thiết kế polling thay vì chờ cố định

Một cách đơn giản là chờ cố định, chẳng hạn `sleep 30`. Cách này dễ viết nhưng không phản ánh trạng thái thực tế:

- Nếu tài nguyên sẵn sàng sau 3 giây, quy trình lãng phí 27 giây.
- Nếu tài nguyên cần 90 giây, quy trình vẫn tiếp tục quá sớm sau 30 giây.
- Khi nền tảng chậm bất thường, thời gian chờ cố định không giúp phân biệt đang xử lý với đã thất bại.

**Polling** (thăm dò trạng thái) kiểm tra điều kiện theo chu kỳ và chỉ tiếp tục khi đạt trạng thái mong muốn hoặc hết thời hạn. Ví dụ giả mã:

```text
deadline = thời điểm hiện tại + timeout
delay = khoảng chờ ban đầu

lặp:
    trạng thái = truy vấn tài nguyên hoặc operation

    nếu trạng thái là READY:
        tiếp tục bước tiếp theo

    nếu trạng thái là FAILED hoặc trạng thái kết thúc lỗi:
        dừng và báo lỗi có ngữ cảnh

    nếu thời điểm hiện tại >= deadline:
        dừng và báo timeout

    chờ delay
    tăng delay theo exponential backoff, có giới hạn tối đa
```

Một chính sách polling thực tế nên có:

- **Điều kiện thành công:** trạng thái hoặc phép kiểm tra xác định rõ tài nguyên đã sẵn sàng.
- **Điều kiện thất bại cuối cùng:** trạng thái lỗi không thể tự phục hồi, như `FAILED` hoặc thao tác bị từ chối.
- **Timeout tổng:** giới hạn thời gian chờ để pipeline không treo vô hạn.
- **Khoảng chờ tăng dần:** giảm số lần gọi API khi tài nguyên mất nhiều thời gian để hoàn tất.
- **Jitter:** thêm độ ngẫu nhiên nhỏ vào khoảng chờ để nhiều client không đồng loạt gọi API cùng lúc.
- **Giới hạn tần suất:** tôn trọng quota và `Retry-After` nếu API cung cấp.
- **Thông tin chẩn đoán:** ghi operation ID, resource ID, trạng thái cuối, thời gian đã chờ và lỗi gần nhất.

## Ví dụ polling có exponential backoff

Ví dụ Python dưới đây minh họa một hàm chờ một operation. Hàm `get_operation` đại diện cho API client của nền tảng; trong mã thực tế cần triển khai nó theo endpoint và cơ chế xác thực của dịch vụ đang dùng.

```python
import random
import time


def wait_for_operation(get_operation, operation_id, timeout=300):
    deadline = time.monotonic() + timeout
    delay = 1.0
    max_delay = 15.0

    while True:
        operation = get_operation(operation_id)
        state = operation["status"].upper()

        if state in {"SUCCEEDED", "COMPLETED", "READY"}:
            return operation

        if state in {"FAILED", "CANCELLED", "REJECTED"}:
            raise RuntimeError(
                f"Operation {operation_id} ended in {state}: {operation}"
            )

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"Timed out waiting for operation {operation_id}; "
                f"last status={state}"
            )

        # Jitter avoids synchronized polling from many clients.
        sleep_for = min(delay * random.uniform(0.8, 1.2), remaining)
        time.sleep(sleep_for)
        delay = min(delay * 2, max_delay)
```

Đây là ví dụ khung, không phải client dùng trực tiếp cho mọi API. Trạng thái thành công, trạng thái lỗi, cách xử lý HTTP 429/5xx và thời gian chờ phải theo hợp đồng của dịch vụ. Một số API cung cấp `Retry-After`; khi đó client nên tôn trọng giá trị này thay vì tự chọn lịch polling. Nếu thao tác trả về resource ID thay vì operation ID, có thể polling endpoint đọc tài nguyên và kiểm tra trạng thái của tài nguyên.

## Phân biệt retry yêu cầu với polling trạng thái

Hai thao tác này có mục đích khác nhau:

- **Retry yêu cầu** gửi lại một thao tác vì lần gửi trước có thể chưa đến server hoặc bị lỗi tạm thời.
- **Polling trạng thái** truy vấn để biết thao tác đã gửi trước đó đang tiến triển đến đâu.

Khi API đã trả về operation ID, thường nên polling operation đó thay vì gửi lại yêu cầu tạo mới. Nếu client bị timeout trước khi nhận phản hồi, cần xác định API có hỗ trợ idempotency key hay cơ chế tra cứu yêu cầu trước khi gửi lại thao tác có tác dụng tạo tài nguyên.

Không phải lỗi nào cũng nên retry. Lỗi xác thực, đầu vào không hợp lệ hoặc thiếu quyền thường cần sửa nguyên nhân. Lỗi mạng tạm thời, HTTP 429 hoặc một số lỗi 5xx có thể retry theo chính sách giới hạn và backoff. Cần xem tài liệu API để phân loại cụ thể; không nên coi mọi `NotFound` ngay sau khi tạo là lỗi tạm thời nếu ID hoặc phạm vi truy vấn có thể sai.

## Ví dụ: cấp phát database rồi triển khai ứng dụng

Giả sử pipeline tạo một cơ sở dữ liệu được quản lý và sau đó triển khai API sử dụng database đó. Một quy trình thiếu kiểm tra readiness có thể hoạt động như sau:

```text
Gửi yêu cầu tạo database
Nhận phản hồi tiếp nhận yêu cầu
Lấy endpoint từ phản hồi hoặc truy vấn ngay
Triển khai ứng dụng
```

Ứng dụng có thể khởi động trước khi database hoàn tất cấp phát, DNS được công bố hoặc quyền truy cập được lan truyền. Kết quả là lỗi kết nối trong giai đoạn rollout.

Quy trình tốt hơn tách rõ các điều kiện:

```mermaid
flowchart TD
    A[Gửi yêu cầu tạo database] --> B[Nhận operation ID]
    B --> C[Polling trạng thái cấp phát]
    C --> D{Cấp phát thành công?}
    D -- Chưa, đang xử lý --> C
    D -- Thất bại hoặc timeout --> E[Dừng pipeline và báo lỗi]
    D -- Có --> F[Đọc endpoint và thông tin kết nối]
    F --> G[Kiểm tra DNS, mạng và quyền truy cập]
    G --> H{Kết nối thử thành công?}
    H -- Chưa --> I[Chờ có giới hạn hoặc xử lý lỗi]
    I --> G
    H -- Có --> J[Triển khai ứng dụng]
    J --> K[Health check và xác minh sau triển khai]
```

Trạng thái cấp phát thành công và khả năng kết nối thành công là hai điều kiện riêng. Nếu database báo `Succeeded` nhưng kết nối chưa được thiết lập, pipeline cần xử lý theo chính sách chờ có giới hạn hoặc báo lỗi với thông tin đủ để chẩn đoán.

## Sử dụng waiter và readiness check phù hợp

Trước khi tự viết cơ chế polling, hãy kiểm tra xem công cụ hoặc provider đã có waiter hay chưa. Một số SDK có waiter cho các trạng thái phổ biến; một số provider IaC tự chờ tài nguyên đạt trạng thái cần thiết trước khi trả về. Tận dụng cơ chế có sẵn giúp tránh viết logic trùng lặp và tận dụng hiểu biết của provider về API.

Sau đó, bổ sung readiness check ở đúng tầng:

- **Tầng API quản lý:** tài nguyên đã tồn tại và operation đã hoàn tất.
- **Tầng mạng:** DNS, route, firewall và kết nối đã hoạt động.
- **Tầng danh tính:** role, policy hoặc token đã có hiệu lực ở dịch vụ cần dùng.
- **Tầng dịch vụ:** endpoint trả kết quả health check mong muốn.
- **Tầng ứng dụng:** workload đã sẵn sàng và phép kiểm tra chức năng cơ bản thành công.

Với Kubernetes, readiness probe giúp nền tảng chỉ đưa Pod vào danh sách endpoint phục vụ khi container đạt điều kiện sẵn sàng do ứng dụng khai báo. Readiness probe không thay thế việc chờ cụm được cấp phát hoặc kiểm tra API quản lý của cloud provider; nó kiểm tra tình trạng sẵn sàng của workload trong cụm.

## Timeout, giới hạn và xử lý lỗi

Timeout cần được chọn theo đặc tính dịch vụ và ngân sách thời gian của pipeline. Timeout quá ngắn tạo lỗi giả khi nền tảng đang xử lý bình thường; timeout quá dài làm chậm phát hiện lỗi thật và giữ tài nguyên pipeline lâu hơn.

Nên phân biệt:

- **Request timeout:** thời gian tối đa chờ một lần gọi API.
- **Operation timeout:** thời gian tối đa chờ toàn bộ thao tác cấp phát hoặc cập nhật.
- **Readiness timeout:** thời gian tối đa chờ điều kiện sử dụng thực tế đạt được.

Ba giới hạn này có thể khác nhau. Một API request nên có timeout ngắn hơn nhiều so với toàn bộ thời gian cấp phát; vòng polling lặp lại nhiều request cho đến khi đạt điều kiện hoặc hết operation timeout. Sau đó có thể có readiness timeout riêng để kiểm tra endpoint hoặc ứng dụng.

Khi hết timeout:

1. Ghi lại ID tài nguyên và operation để người vận hành có thể tra cứu.
2. Đọc trạng thái cuối cùng nếu API còn khả dụng.
3. Xác định thao tác vẫn đang chạy, đã thất bại hay trạng thái chưa rõ.
4. Không gửi lại yêu cầu tạo mới một cách mù quáng.
5. Cho phép quy trình tiếp tục kiểm tra hoặc phục hồi theo một bước riêng có kiểm soát.

Timeout ở client không nhất thiết hủy thao tác ở server. Một yêu cầu có thể tiếp tục chạy sau khi pipeline ngừng chờ. Do đó, trước khi retry hoặc chạy lại toàn bộ pipeline, cần truy vấn trạng thái của operation/tài nguyên trước đó.

## Tích hợp với Terraform và CI/CD

Trong Terraform, provider thường chịu trách nhiệm gọi API và chờ những điều kiện mà resource implementation hỗ trợ. Người vận hành cần đọc tài liệu resource và timeout tùy chỉnh nếu có. Không nên giả định mọi provider đều chờ cùng một mốc readiness hoặc mọi API đều có tính nhất quán giống nhau.

Một số tài nguyên hỗ trợ cấu hình timeout tạo/cập nhật/xóa. Ví dụ về hình thức khai báo:

```hcl
resource "example_database" "app" {
  name = "orders-db"

  timeouts {
    create = "30m"
    update = "40m"
    delete = "30m"
  }
}
```

`example_database` ở đây là tên tài nguyên minh họa, không phải resource có thật của provider cụ thể. Chỉ sử dụng khối `timeouts` và các giá trị được hỗ trợ khi tài liệu provider xác nhận. Tăng timeout không sửa được lỗi cấu hình, quyền hoặc dependency; nó chỉ cho phép thao tác có thêm thời gian hoàn tất.

Trong CI/CD, nên chia quy trình thành các bước có đầu ra và điều kiện rõ ràng:

1. Chạy validate và kiểm thử cấu hình IaC.
2. Tạo plan, rà soát thao tác tạo, thay thế và xóa.
3. Apply sau khi được phê duyệt theo chính sách.
4. Chờ operation cấp phát hoàn tất theo cơ chế provider/API.
5. Kiểm tra readiness ở tầng mạng, quyền và dịch vụ nếu bước tiếp theo cần chúng.
6. Triển khai ứng dụng và chạy health check.
7. Lưu operation ID, resource ID, thời gian chờ và kết quả để hỗ trợ truy vết.

Các bí mật dùng trong bước kiểm tra kết nối phải lấy từ secret manager hoặc cơ chế danh tính phù hợp; không in mật khẩu, token hoặc connection string nhạy cảm vào log pipeline.

## Những lỗi thường gặp

- **Dùng `sleep` cố định làm bằng chứng readiness.** Thời gian trôi qua không chứng minh tài nguyên đã sẵn sàng. Hãy kiểm tra trạng thái hoặc điều kiện thực tế.
- **Nhầm request accepted với operation completed.** Đọc hợp đồng API và polling operation ID khi thao tác bất đồng bộ.
- **Nhầm thứ tự phụ thuộc với readiness.** Đồ thị IaC sắp xếp thứ tự thao tác; điều kiện hoạt động của dịch vụ cần cơ chế kiểm tra riêng.
- **Retry lệnh tạo sau timeout mà không tra cứu lần trước.** Server có thể đã tạo tài nguyên dù client chưa nhận phản hồi.
- **Polling quá thường xuyên.** Điều này có thể vượt quota hoặc làm tăng tải. Dùng backoff, jitter và giới hạn tần suất.
- **Chờ vô hạn.** Mọi vòng chờ cần timeout và cách báo lỗi rõ ràng.
- **Coi mọi lỗi đọc là eventual consistency.** Sai ID, sai vùng, thiếu quyền và lỗi cấu hình cũng có thể gây `NotFound` hoặc lỗi truy vấn.
- **Chỉ kiểm tra trạng thái cấp phát.** Dịch vụ có thể đã provision xong nhưng DNS, mạng, quyền hoặc ứng dụng chưa sẵn sàng.

## Bài tập tự kiểm tra

Một API tạo load balancer trả về `202 Accepted` và operation ID. Sau 10 giây, truy vấn tài nguyên trả về `NotFound`; sau 25 giây, operation chuyển sang `Succeeded`, nhưng health endpoint vẫn chưa phản hồi.

| Câu hỏi | Cách phân tích |
| --- | --- |
| Có nên gửi lại yêu cầu tạo load balancer khi nhận `NotFound` sau 10 giây? | Chưa. Trước tiên polling operation ID và kiểm tra phạm vi truy vấn; `NotFound` có thể do tài nguyên chưa được công bố. |
| Khi operation chuyển `Succeeded`, có thể triển khai ứng dụng ngay không? | Chưa chắc. Cần xác định bước tiếp theo yêu cầu điều kiện nào và kiểm tra endpoint/health tương ứng. |
| Nếu health endpoint vẫn lỗi sau timeout thì sao? | Dừng với thông tin operation/resource ID, trạng thái cuối và lỗi kiểm tra; không tạo load balancer thứ hai. |
| Vì sao không chỉ chờ 60 giây? | Tài nguyên có thể sẵn sàng sớm hơn hoặc thất bại trước đó; polling cung cấp tín hiệu thực tế và timeout đặt giới hạn rõ ràng. |

Khi thiết kế bước phụ thuộc trong IaC, hãy xác định rõ **đang chờ API tiếp nhận yêu cầu, chờ tài nguyên được tạo, chờ cấu hình lan truyền hay chờ dịch vụ thực sự sẵn sàng**. Chọn đúng điều kiện, dùng waiter hoặc polling có giới hạn, và tra cứu trạng thái trước khi retry giúp pipeline xử lý được độ trễ bình thường mà vẫn phát hiện lỗi thực sự.
