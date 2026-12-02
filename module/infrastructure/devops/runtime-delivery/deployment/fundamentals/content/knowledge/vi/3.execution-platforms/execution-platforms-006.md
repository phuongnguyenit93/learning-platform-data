# Triển khai hàm và tác vụ trong môi trường serverless

Serverless là mô hình triển khai trong đó nền tảng đám mây quản lý máy chủ, hệ điều hành, khả năng cấp phát tài nguyên và phần lớn việc mở rộng năng lực thực thi. Đội phát triển vẫn chịu trách nhiệm với mã nguồn, artifact, cấu hình, quyền truy cập, hợp đồng sự kiện và hành vi của ứng dụng. Vì vậy, serverless thay đổi cách vận hành hạ tầng chứ không loại bỏ công việc triển khai.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, chủ đề này nối phần lựa chọn artifact và môi trường đích với cấu hình, kiểm tra sức khỏe, điều phối lưu lượng và xác minh sau phát hành. Khi triển khai một hàm hoặc tác vụ serverless, cần quản lý trọn vòng đời đó: đóng gói đúng phiên bản, cấu hình đúng môi trường, kích hoạt đúng cách, quan sát được kết quả và có phương án xử lý khi phiên bản mới gặp lỗi.

## 1. Serverless là mô hình vận hành như thế nào?

Ở mô hình máy chủ tự quản lý, nhóm phát triển thường phải chọn máy ảo hoặc máy vật lý, cài hệ điều hành, cấu hình tiến trình, mở rộng số máy và duy trì khả năng sẵn sàng. Với serverless, nhà cung cấp đảm nhiệm phần lớn lớp hạ tầng này. Nhóm phát triển triển khai đơn vị thực thi cùng cấu hình và khai báo cách đơn vị đó được gọi.

Serverless thường được triển khai dưới hai dạng có liên quan nhưng không đồng nhất:

- **Hàm serverless (Function as a Service – FaaS):** một hàm được gọi khi có yêu cầu HTTP, thông điệp, sự kiện hoặc lịch chạy. Nền tảng tạo môi trường thực thi, truyền dữ liệu đầu vào, gọi điểm vào (handler) và thu thập kết quả. Mỗi lần gọi thường có giới hạn về thời gian, bộ nhớ và kích thước dữ liệu.
- **Tác vụ serverless (serverless task/job):** một tiến trình hoặc container được khởi chạy để hoàn thành một công việc hữu hạn, chẳng hạn xử lý một lô dữ liệu, tạo báo cáo, nhập dữ liệu hoặc chạy tác vụ định kỳ. Nền tảng quản lý việc cấp phát và kết thúc tài nguyên; tác vụ thường có điểm bắt đầu và trạng thái hoàn tất rõ ràng.

Tên gọi và giới hạn cụ thể phụ thuộc nền tảng. Có dịch vụ hỗ trợ tác vụ chạy lâu hơn hàm, có dịch vụ áp dụng timeout ngắn cho cả hai. Cần kiểm tra giới hạn thực tế của nền tảng trước khi chọn mô hình.

| Tiêu chí | Hàm serverless | Tác vụ serverless |
|---|---|---|
| Đơn vị thực thi | Hàm/handler | Tiến trình hoặc container |
| Cách bắt đầu | HTTP, sự kiện, hàng đợi, lịch | Lịch, yêu cầu khởi chạy, workflow hoặc hàng đợi |
| Thời lượng phù hợp | Công việc ngắn, có giới hạn rõ | Công việc hữu hạn, có thể cần xử lý theo lô hoặc chạy lâu hơn |
| Trạng thái | Thường nên lưu ngoài môi trường thực thi | Có thể giữ trạng thái trong bộ nhớ khi chạy, nhưng cần lưu checkpoint bền vững nếu phải tiếp tục |
| Mở rộng | Theo số lần gọi, mức đồng thời hoặc cấu hình nền tảng | Theo số tác vụ hoặc worker được khởi chạy |
| Ví dụ | Xử lý webhook, xác thực yêu cầu, phản ứng khi có file mới | Tạo báo cáo đêm, nhập dữ liệu, xử lý lại một tập bản ghi |

Serverless không có nghĩa là ứng dụng không dùng máy chủ, cũng không bảo đảm chi phí luôn thấp hơn. Chi phí có thể phụ thuộc thời gian thực thi, bộ nhớ hoặc CPU được cấp, số lần gọi, lưu lượng mạng, lưu trữ, log và các dịch vụ phụ trợ. Thiết kế sai có thể tạo ra số lần gọi quá lớn, vòng lặp kích hoạt hoặc hàng đợi tồn đọng gây chi phí và độ trễ cao.

## 2. Các thành phần của một lần triển khai

Một đơn vị serverless thường cần nhiều thành phần phối hợp:

1. **Artifact:** gói mã nguồn đã biên dịch hoặc image container, bao gồm runtime và dependency cần thiết.
2. **Runtime và điểm vào:** phiên bản ngôn ngữ/runtime, tên hàm hoặc lệnh khởi chạy, định dạng đầu vào và đầu ra.
3. **Trigger:** nguồn kích hoạt như HTTP endpoint, lịch, hàng đợi, sự kiện lưu trữ hoặc sự kiện từ hệ thống khác.
4. **Cấu hình:** biến môi trường, timeout, bộ nhớ, CPU, concurrency, giới hạn retry và cấu hình mạng.
5. **Danh tính và quyền:** service account hoặc execution role dùng để truy cập hàng đợi, cơ sở dữ liệu, kho lưu trữ và API.
6. **Dịch vụ phụ trợ:** nơi lưu dữ liệu bền vững, khóa idempotency, trạng thái workflow, file và kết quả xử lý.
7. **Quan sát:** log, metric, trace, cảnh báo và thông tin liên kết giữa lần gọi với sự kiện nguồn.

Luồng tổng quát có thể mô tả như sau:

~~~mermaid
flowchart LR
    Dev[Nhóm phát triển] --> CI[CI: kiểm thử và đóng gói]
    CI --> Registry[Kho artifact bất biến]
    Registry --> Deploy[Triển khai phiên bản và cấu hình]
    Trigger[HTTP / lịch / hàng đợi / sự kiện] --> Runtime[Nền tảng serverless]
    Deploy --> Runtime
    Runtime --> Handler[Hàm hoặc tác vụ]
    Handler --> Data[(Cơ sở dữ liệu / kho dữ liệu)]
    Handler --> External[API hoặc dịch vụ khác]
    Runtime --> Obs[Log / metric / trace]
    Handler --> Obs
    Obs --> Alert[Cảnh báo và dashboard]
~~~

Artifact và cấu hình là hai phần cần quản lý riêng. Cùng một artifact có thể được đưa qua môi trường kiểm thử, staging và production với các cấu hình khác nhau. Điều này giúp giảm nguy cơ mỗi môi trường chạy một bản build khác nhau mà không được kiểm chứng.

## 3. Chọn hàm hay tác vụ cho đúng loại công việc

Nên chọn theo đặc tính của công việc thay vì chọn chỉ vì nền tảng có hỗ trợ serverless.

**Hàm serverless phù hợp khi:**

- Công việc có đầu vào và đầu ra rõ ràng.
- Mỗi lần gọi có thể xử lý độc lập hoặc có thể chia thành các phần nhỏ.
- Thời gian xử lý nằm trong giới hạn timeout.
- Có thể chịu được việc môi trường thực thi được tạo mới hoặc tái sử dụng không theo cam kết.
- Lưu lượng có thể tăng giảm theo sự kiện hoặc yêu cầu.

Ví dụ: nhận webhook từ hệ thống thanh toán, kiểm tra dữ liệu đầu vào, đưa thông điệp vào hàng đợi hoặc xử lý metadata của một file vừa tải lên.

**Tác vụ serverless phù hợp khi:**

- Cần chạy một lệnh hoặc quy trình hữu hạn, có trạng thái bắt đầu và kết thúc.
- Công việc có thể xử lý theo batch hoặc cần đóng gói thành container.
- Có thể cần nhiều bước xử lý trong một lần chạy.
- Cần chạy theo lịch hoặc được điều phối bởi workflow.
- Có thể ghi checkpoint để tiếp tục hoặc chạy lại khi bị gián đoạn.

Ví dụ: tổng hợp dữ liệu cuối ngày, tạo báo cáo định kỳ, nhập một tập dữ liệu lớn hoặc chạy một tác vụ bảo trì.

Không nên ép một công việc kéo dài, cần kết nối liên tục hoặc duy trì trạng thái trong bộ nhớ thành một hàm ngắn. Có thể chia công việc thành các bước nhỏ, đưa phần việc vào hàng đợi hoặc dùng nền tảng điều phối workflow. Nếu công việc cần tiến trình hoạt động liên tục, kết nối dài hạn hoặc kiểm soát hệ điều hành sâu, một dịch vụ chạy thường trực hay nền tảng container/VM có thể phù hợp hơn.

## 4. Chuẩn bị artifact có thể triển khai lặp lại

Artifact là đầu vào có thể kiểm chứng của quá trình phát hành. Với hàm serverless, artifact có thể là gói ZIP hoặc định dạng gói do nền tảng quy định. Với tác vụ, artifact thường có thể là image container hoặc gói thực thi. Dù ở dạng nào, artifact cần chứa đúng mã đã kiểm thử và dependency cần thiết.

Quy trình build nên thực hiện các bước sau:

1. Khóa phiên bản dependency bằng lockfile hoặc cơ chế tương đương.
2. Cài đặt dependency trong môi trường tương thích với runtime đích.
3. Biên dịch mã nguồn nếu cần và chạy kiểm thử tự động.
4. Kiểm tra tương thích kiến trúc CPU, hệ điều hành và thư viện native.
5. Quét lỗ hổng dependency và kiểm tra thành phần nhạy cảm bị đóng gói nhầm.
6. Tạo artifact, gắn phiên bản và lưu checksum hoặc digest.
7. Lưu metadata build như commit, phiên bản runtime, thời điểm build và kết quả kiểm thử.

Nguyên tắc quan trọng là **build một lần, triển khai cùng artifact qua các môi trường**. Không nên build lại riêng cho production sau khi đã kiểm thử staging, vì bản build mới có thể khác dependency hoặc nội dung dù cùng một commit.

Với image container, nên tham chiếu bằng digest hoặc tag bất biến do quy trình phát hành quản lý. Tag như **latest** dễ thay đổi nội dung theo thời gian, khiến khó xác định chính xác phiên bản nào đang chạy và khó tái tạo lần triển khai cũ.

## 5. Khai báo cấu hình cho từng môi trường

Cấu hình quyết định cách artifact hoạt động tại môi trường đích. Các giá trị thường cần quản lý gồm:

- Runtime, handler hoặc command.
- Timeout, bộ nhớ, CPU và giới hạn đồng thời.
- Địa chỉ dịch vụ phụ trợ, tên hàng đợi và bucket.
- Mức retry, thời gian chờ và cấu hình dead-letter queue.
- Mạng, subnet, firewall và quy tắc truy cập.
- Danh tính thực thi và quyền truy cập tài nguyên.
- Tên phiên bản, alias hoặc quy tắc định tuyến lưu lượng.

Biến môi trường phù hợp với giá trị cấu hình không bí mật, ví dụ tên môi trường hoặc chế độ xử lý. Mật khẩu, token, private key và thông tin xác thực phải lấy từ dịch vụ quản lý bí mật hoặc cơ chế cấp credential ngắn hạn của nền tảng. Không ghi bí mật trực tiếp vào mã nguồn, image, file cấu hình được commit hoặc log.

Nên quản lý cấu hình triển khai bằng Infrastructure as Code (IaC) hoặc cấu hình có kiểm soát phiên bản. Khi thay đổi cấu hình, cần review cùng quy trình như thay đổi mã nguồn. Một hàm có thể chạy đúng với artifact mới nhưng thất bại vì thiếu quyền đọc queue, sai tên secret hoặc không truy cập được database từ mạng của môi trường đích.

## 6. Thiết kế trigger và hợp đồng đầu vào

Trigger quyết định khi nào đơn vị thực thi được gọi và dữ liệu nào được truyền vào. Một số loại phổ biến:

- **HTTP:** một client gọi endpoint đồng bộ và nhận phản hồi. Cần xác thực, giới hạn tốc độ, kiểm tra dữ liệu và quy định timeout.
- **Hàng đợi:** producer gửi message; consumer xử lý bất đồng bộ. Cần thiết kế số lần thử lại, khả năng xử lý message trùng và hàng đợi lỗi.
- **Sự kiện lưu trữ:** một file được tạo hoặc thay đổi sẽ kích hoạt xử lý. Cần xác định rõ bucket, prefix, loại sự kiện và cách tránh kích hoạt vòng lặp khi hàm ghi file trở lại cùng nguồn.
- **Lịch:** nền tảng gọi hàm hoặc khởi chạy tác vụ theo thời gian. Cần xét múi giờ, lịch chạy trùng và hành vi khi lần chạy trước chưa kết thúc.
- **Sự kiện hệ thống:** thay đổi trạng thái đơn hàng, thanh toán hoặc tài nguyên có thể khởi chạy một bước xử lý tiếp theo.

Hợp đồng đầu vào cần được định nghĩa rõ: trường bắt buộc, kiểu dữ liệu, phiên bản schema, kích thước tối đa, quy tắc xác thực và cách xử lý dữ liệu không hợp lệ. Khi schema thay đổi, producer và consumer có thể được phát hành ở thời điểm khác nhau. Vì vậy, thay đổi nên tương thích ngược trong giai đoạn chuyển tiếp hoặc có chiến lược versioning rõ ràng.

Không nên giả định mỗi sự kiện chỉ đến đúng một lần. Nhiều hệ thống sự kiện và hàng đợi cung cấp ngữ nghĩa giao ít nhất một lần (at-least-once), vì vậy cùng một sự kiện có thể được xử lý lặp lại. Nếu nghiệp vụ không chịu được tác động trùng, handler phải có tính idempotent.

## 7. Độ tin cậy: retry, idempotency và kiểm soát tải

Một lần gọi serverless có thể thất bại do timeout, lỗi mạng, dịch vụ phụ trợ quá tải, dữ liệu không hợp lệ hoặc hết quota. Retry giúp vượt qua lỗi tạm thời nhưng có thể khuếch đại sự cố nếu không được giới hạn.

**Retry có kiểm soát** nên có:

- Số lần thử tối đa.
- Exponential backoff để tăng dần khoảng chờ.
- Jitter để tránh nhiều client thử lại cùng lúc.
- Phân loại lỗi tạm thời và lỗi không thể khắc phục bằng retry.
- Dead-letter queue hoặc vùng lưu lỗi để điều tra và xử lý lại.

**Idempotency** bảo đảm việc xử lý cùng một yêu cầu nhiều lần không tạo ra tác động nghiệp vụ lặp. Một cách phổ biến là dùng event ID hoặc request ID làm khóa idempotency. Hệ thống lưu dấu đã xử lý và kiểm tra khóa trước khi thực hiện tác động. Việc ghi dấu và cập nhật nghiệp vụ cần được thiết kế để tránh trạng thái không nhất quán: nếu có thể, thực hiện trong cùng transaction; nếu không, dùng khóa idempotency ở dịch vụ đích, transactional outbox hoặc cơ chế bù trừ phù hợp.

Ví dụ dưới đây minh họa một consumer xử lý sự kiện có kiểm tra trùng. Các hàm lưu trữ là giao diện giả định của hệ thống ứng dụng; khi triển khai thật cần bảo đảm thao tác ghi khóa và thay đổi nghiệp vụ có tính nguyên tử hoặc có cơ chế phục hồi.

~~~python
def handle(event, context):
    event_id = event["id"]

    # Kiểm tra khóa idempotency đã được ghi nhận hay chưa.
    if idempotency_store.is_completed(event_id):
        return {"status": "duplicate_ignored"}

    payload = validate(event["data"])

    # Dịch vụ nghiệp vụ nên nhận event_id làm idempotency key
    # nếu thao tác có thể được gửi lại sau lỗi mạng.
    business_service.apply(
        payload,
        idempotency_key=event_id
    )

    idempotency_store.mark_completed(event_id)
    return {"status": "processed"}
~~~

Trong thực tế, nếu tiến trình bị dừng sau khi nghiệp vụ đã hoàn tất nhưng trước khi ghi dấu hoàn tất, lần retry có thể chạy lại. Vì vậy, chỉ kiểm tra rồi ghi khóa ở hai bước tách rời chưa đủ để bảo đảm an toàn. Cần dùng transaction hoặc để chính dịch vụ thực hiện tác động nghiệp vụ hỗ trợ idempotency key.

Ngoài retry, cần kiểm soát tải:

- Giới hạn concurrency để tránh làm quá tải database hoặc API phía sau.
- Điều chỉnh batch size để cân bằng throughput và thời gian xử lý.
- Theo dõi tuổi message lâu nhất trong queue, không chỉ số lượng message.
- Dùng backpressure hoặc giảm tốc độ nhận việc khi dịch vụ phụ trợ suy giảm.
- Chia nhỏ công việc lớn và lưu checkpoint để có thể tiếp tục.
- Xử lý lỗi từng phần nếu một batch chứa nhiều bản ghi độc lập.

Cần xem xét cold start: một số nền tảng cần thời gian khởi tạo runtime hoặc tải dependency khi môi trường thực thi mới được tạo. Cold start có thể làm tăng độ trễ lần gọi đầu, đặc biệt với hàm có dependency lớn hoặc cần kết nối mạng. Có thể giảm tác động bằng cách tối ưu gói triển khai, giảm công việc khởi tạo, tái sử dụng kết nối an toàn và dùng cấu hình giữ ấm nếu nền tảng hỗ trợ. Không nên dựa vào việc môi trường được tái sử dụng như một bảo đảm về trạng thái.

## 8. Bảo mật khi triển khai serverless

Mỗi hàm hoặc tác vụ nên có danh tính thực thi riêng và chỉ được cấp quyền tối thiểu cần thiết. Ví dụ, một consumer chỉ cần đọc một queue và ghi vào một bảng cụ thể thì không nên được cấp quyền quản trị toàn bộ tài khoản hoặc project.

Các điểm cần kiểm tra:

- Xác thực caller và phân quyền ở endpoint hoặc lớp trigger.
- Cấp quyền tối thiểu cho service account/execution role.
- Lưu secret trong secret manager; giới hạn người và workload có thể đọc.
- Mã hóa dữ liệu khi truyền và khi lưu trữ theo yêu cầu hệ thống.
- Giới hạn truy cập mạng và tài nguyên nội bộ.
- Quét dependency, image và artifact trước khi phát hành.
- Không ghi token, dữ liệu cá nhân hoặc payload nhạy cảm vào log.
- Theo dõi thay đổi quyền và cấu hình như một phần của lịch sử phát hành.

Cần phân biệt quyền của người triển khai với quyền của workload lúc chạy. Tài khoản CI/CD có thể cần quyền tạo phiên bản và cập nhật cấu hình, trong khi hàm chỉ cần quyền truy cập tài nguyên nghiệp vụ. Tách hai danh tính này giúp giảm phạm vi ảnh hưởng nếu một credential bị lộ.

## 9. Phát hành phiên bản, điều phối lưu lượng và hoàn tác

Một lần triển khai an toàn nên tạo phiên bản có thể nhận diện và khôi phục. Quy trình điển hình:

1. Triển khai artifact vào môi trường kiểm thử.
2. Chạy kiểm thử tích hợp với trigger, quyền và dịch vụ phụ trợ.
3. Triển khai cùng artifact vào staging với cấu hình tương ứng.
4. Chạy smoke test và kiểm tra metric nền.
5. Tạo phiên bản production mới nhưng chưa chuyển toàn bộ lưu lượng nếu nền tảng hỗ trợ.
6. Chuyển một phần lưu lượng hoặc một nhóm sự kiện sang phiên bản mới.
7. Theo dõi lỗi, độ trễ, timeout, throttling và kết quả nghiệp vụ.
8. Tăng dần lưu lượng khi các chỉ số đạt ngưỡng; dừng hoặc hoàn tác nếu xuất hiện dấu hiệu bất thường.

Có thể sử dụng các chiến lược sau:

| Chiến lược | Cách thực hiện | Khi phù hợp |
|---|---|---|
| Rolling/gradual | Chuyển dần yêu cầu hoặc sự kiện sang phiên bản mới | Nền tảng hỗ trợ điều phối lưu lượng hoặc consumer |
| Canary | Cho một tỷ lệ nhỏ lưu lượng chạy phiên bản mới, sau đó tăng dần | Cần kiểm chứng bằng tải và dữ liệu thực tế có kiểm soát |
| Blue-green | Chuẩn bị phiên bản mới song song, chuyển trigger hoặc alias sang phiên bản đó | Cần chuyển đổi nhanh và có phiên bản cũ sẵn sàng |
| All-at-once | Chuyển toàn bộ lưu lượng cùng lúc | Hệ thống nhỏ, rủi ro thấp hoặc không có khả năng chia lưu lượng |

Không phải trigger nào cũng hỗ trợ chia tỷ lệ lưu lượng. Với hàng đợi, có thể cần chạy hai nhóm consumer có kiểm soát, đổi event source mapping hoặc điều phối qua một lớp trung gian. Cần hiểu cách nền tảng phân phối message trước khi áp dụng canary.

**Hoàn tác mã nguồn** thường là chuyển alias, route hoặc trigger về phiên bản ổn định trước đó. Tuy nhiên, rollback không tự đảo ngược dữ liệu đã ghi, email đã gửi, khoản thanh toán đã tạo hoặc sự kiện đã phát ra. Do đó:

- Giữ tương thích giữa phiên bản cũ và mới trong thời gian chuyển tiếp.
- Thực hiện database migration theo hướng expand-and-contract: thêm cấu trúc tương thích trước, chuyển ứng dụng, sau đó mới loại bỏ cấu trúc cũ khi không còn phiên bản cũ sử dụng.
- Đặt version cho schema sự kiện và hỗ trợ consumer đọc được dữ liệu trong giai đoạn chuyển tiếp.
- Có kế hoạch xử lý message được tạo bởi phiên bản mới nhưng phải xử lý lại bằng phiên bản cũ.
- Với tác động không thể đảo ngược, chuẩn bị thao tác bù trừ (compensating action) và quy trình đối soát.

Một rollback chỉ được xem là hoàn tất khi phiên bản ổn định đã nhận đúng trigger, metric trở về ngưỡng chấp nhận được và các tác động dữ liệu liên quan đã được đánh giá.

## 10. Kiểm tra sức khỏe và quan sát sau phát hành

Hàm serverless thường không có tiến trình luôn chạy để kiểm tra bằng một endpoint health riêng. Thay vào đó, cần kiểm tra khả năng gọi thực tế và theo dõi các chỉ số của lần thực thi.

**Log có cấu trúc** nên chứa các trường như function/task name, version, environment, request ID, event ID, correlation ID, thời gian xử lý và kết quả. Cần che hoặc loại bỏ dữ liệu nhạy cảm. Với batch, nên ghi nhận số bản ghi thành công, thất bại và bị bỏ qua.

**Metric cần theo dõi** tùy workload, thường gồm:

- Số lần gọi và số tác vụ khởi chạy.
- Tỷ lệ lỗi, timeout và retry.
- Độ trễ p50, p95, p99.
- Số lần throttling và mức concurrency.
- Mức sử dụng CPU/bộ nhớ nếu nền tảng cung cấp.
- Số lượng message trong queue và tuổi message lâu nhất.
- Tỷ lệ xử lý thành công và thời gian hoàn tất batch.
- Chi phí hoặc mức tiêu thụ tài nguyên theo phiên bản.

**Trace phân tán** giúp nối một yêu cầu từ trigger qua hàm, hàng đợi và dịch vụ phụ trợ. Hãy truyền correlation ID hoặc trace context xuyên suốt các bước để có thể tìm ra vị trí phát sinh độ trễ hay lỗi.

Trước khi phát hành, cần xác định ngưỡng cảnh báo và tiêu chí dừng rollout. Ví dụ, nếu tỷ lệ lỗi của phiên bản mới tăng cao hơn mức nền, p95 vượt SLO hoặc tuổi message trong queue liên tục tăng, hệ thống nên dừng tăng lưu lượng và kích hoạt quy trình điều tra/rollback.

## 11. Ví dụ: xử lý sự kiện khi có file mới

Giả sử một ứng dụng nhận file từ người dùng. Khi file được lưu vào vùng upload, nền tảng phát sự kiện để hàm kiểm tra metadata và đưa yêu cầu xử lý vào queue. Một tác vụ serverless khác đọc queue, xử lý nội dung và lưu kết quả.

Luồng xử lý:

1. Người dùng tải file lên vùng lưu trữ đầu vào.
2. Sự kiện tạo file kích hoạt hàm kiểm tra loại file, kích thước và metadata.
3. Hàm tạo message có event ID, file ID và phiên bản schema rồi gửi vào queue.
4. Tác vụ xử lý đọc message, kiểm tra idempotency key và xử lý file.
5. Tác vụ lưu kết quả vào kho dữ liệu bền vững.
6. Hệ thống ghi log/metric và phát sự kiện hoàn tất.
7. Nếu xử lý lỗi tạm thời, queue thử lại theo chính sách; nếu vượt số lần thử, message được chuyển sang dead-letter queue để điều tra.

Một số lỗi thiết kế thường gặp:

- Hàm xử lý file mới lại ghi kết quả vào đúng prefix kích hoạt nó, tạo vòng lặp sự kiện. Cần tách vùng input/output hoặc lọc prefix/suffix.
- Consumer không idempotent nên message trùng tạo ra nhiều kết quả. Cần khóa theo event ID hoặc file ID và phiên bản xử lý.
- Hàm gửi message thành công nhưng client timeout nên producer gửi lại. Cần xử lý trùng ở consumer.
- Tác vụ xử lý một file quá lớn trong một lần chạy. Có thể chia thành chunk, lưu checkpoint và giới hạn concurrency.
- Quyền truy cập quá rộng. Tách role của hàm nhận sự kiện và tác vụ xử lý, chỉ cấp quyền trên tài nguyên cần dùng.

Khi phát hành phiên bản mới của hàm hoặc tác vụ, nên kiểm thử cả đường đi thành công, sự kiện trùng, file không hợp lệ, lỗi dịch vụ phụ trợ và tình huống retry. Kiểm tra một lần gọi trả về thành công chưa đủ để chứng minh toàn bộ workflow vận hành đúng.

## 12. Checklist triển khai

Trước khi đưa hàm hoặc tác vụ serverless vào production, hãy xác minh:

- [ ] Mô hình hàm hay tác vụ phù hợp với thời lượng, tải và trạng thái của công việc.
- [ ] Artifact được build, kiểm thử, gắn phiên bản và lưu checksum/digest.
- [ ] Runtime, handler hoặc command tương thích với môi trường đích.
- [ ] Cấu hình môi trường được quản lý riêng và có kiểm soát phiên bản.
- [ ] Secret được lưu trong secret manager; quyền thực thi theo nguyên tắc tối thiểu.
- [ ] Trigger và schema đầu vào được xác định rõ, có kiểm tra dữ liệu.
- [ ] Timeout, concurrency, retry, backoff và dead-letter queue đã được cấu hình.
- [ ] Xử lý trùng lặp và idempotency đã được kiểm chứng.
- [ ] Log, metric, trace và cảnh báo đủ để xác định phiên bản gây lỗi.
- [ ] Smoke test và kiểm thử tích hợp đã chạy với cấu hình gần production.
- [ ] Có chiến lược rollout, tiêu chí dừng và cách chuyển về phiên bản ổn định.
- [ ] Database migration và thay đổi schema sự kiện tương thích trong giai đoạn rollback.
- [ ] Đã xác minh kết quả sau phát hành và theo dõi các chỉ số nghiệp vụ.

## Kết luận

Triển khai serverless vẫn là một quy trình phát hành phần mềm đầy đủ. Nền tảng quản lý hạ tầng thực thi, còn đội phát triển phải quản lý artifact, runtime, cấu hình, trigger, quyền truy cập, độ tin cậy và khả năng quan sát. Hàm phù hợp với đơn vị xử lý ngắn được kích hoạt theo yêu cầu hoặc sự kiện; tác vụ phù hợp với tiến trình hữu hạn cần chạy theo lịch, theo lô hoặc theo workflow. Khi kết hợp artifact bất biến, cấu hình có kiểm soát, xử lý idempotent, rollout có giám sát và rollback tính đến cả dữ liệu, hệ thống serverless có thể được phát hành và vận hành một cách an toàn.
