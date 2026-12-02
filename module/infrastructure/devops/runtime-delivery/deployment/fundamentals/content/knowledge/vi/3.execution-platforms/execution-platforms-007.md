# Khác biệt giữa dịch vụ dài hạn, tác vụ một lần và tác vụ định kỳ

Khi đưa phần mềm lên môi trường chạy, cần xác định chương trình sẽ hoạt động liên tục, chạy một lần rồi kết thúc hay được kích hoạt lặp lại theo lịch. Ba kiểu thực thi này có yêu cầu khác nhau về cách khởi chạy, cấp tài nguyên, kiểm tra sức khỏe, retry, mở rộng và theo dõi kết quả. Chọn sai kiểu có thể khiến một tác vụ ngắn chiếm tài nguyên của dịch vụ API, một dịch vụ bị hệ thống khởi động lại sau khi hoàn thành, hoặc một công việc định kỳ chạy trùng và xử lý dữ liệu nhiều lần.

Trong bài này, **dịch vụ dài hạn** là tiến trình được duy trì để liên tục nhận request hoặc sự kiện; **tác vụ một lần** là công việc có mục tiêu hoàn thành rồi thoát; **tác vụ định kỳ** là công việc được bộ lập lịch kích hoạt theo các mốc thời gian. Cả ba có thể dùng chung mã nguồn hoặc container image, nhưng thường cần cấu hình và vòng đời triển khai riêng.

## 1. Dịch vụ dài hạn: tiến trình sống để phục vụ liên tục

Dịch vụ dài hạn (long-running service) khởi động và tiếp tục chạy cho đến khi được dừng, thay thế hoặc gặp lỗi. Nó thường cung cấp HTTP API, gRPC, kết nối WebSocket, nhận message liên tục từ queue hoặc duy trì một chức năng nền cần hoạt động thường xuyên.

Ví dụ gồm:

- API xử lý yêu cầu đặt hàng từ ứng dụng web.
- Dịch vụ xác thực tiếp nhận yêu cầu cấp hoặc kiểm tra token.
- Worker liên tục đọc message từ hàng đợi và xử lý từng message.
- Gateway duy trì kết nối mạng và chuyển tiếp lưu lượng.

Một dịch vụ thường có nhiều bản sao chạy đồng thời để chịu tải và tăng tính sẵn sàng. Bộ điều phối duy trì số replica mong muốn, thay thế instance lỗi và có thể tăng hoặc giảm số lượng theo tải. Việc một instance kết thúc không có nghĩa dịch vụ đã hoàn thành công việc; hệ thống cần khởi động bản thay thế nếu vẫn còn nhu cầu phục vụ.

Các đặc điểm vận hành quan trọng:

- **Khởi động và sẵn sàng:** tiến trình cần khởi tạo cấu hình, kết nối phụ thuộc và chỉ nhận lưu lượng khi đã sẵn sàng. Readiness check giúp bộ điều phối biết thời điểm có thể gửi request.
- **Sức khỏe:** liveness check hoặc cơ chế giám sát tương đương phát hiện tiến trình bị treo hoặc không thể tiếp tục hoạt động. Kiểm tra sức khỏe cần tránh phụ thuộc quá nhiều vào dịch vụ bên ngoài để không tạo vòng lặp khởi động lại khi một dependency tạm thời lỗi.
- **Dừng an toàn:** khi rollout hoặc scale down, instance cần nhận tín hiệu dừng, ngừng nhận công việc mới, hoàn tất hoặc chuyển giao công việc đang xử lý trong khoảng thời gian cho phép rồi thoát.
- **Mở rộng:** có thể scale theo CPU, memory, số request, độ trễ hoặc độ dài hàng đợi. Chỉ số scale cần phản ánh năng lực thực tế và giới hạn của dependency.
- **Quan sát:** theo dõi request rate, latency, error rate, số kết nối, mức sử dụng tài nguyên, restart và trạng thái replica.

Ví dụ, `orders-api` chạy liên tục trên ba replica. Khi một replica bị lỗi, bộ điều phối tạo replica thay thế. Khi lưu lượng tăng, hệ thống có thể tăng lên sáu replica. Mỗi replica vẫn là một instance của cùng dịch vụ và không tự kết thúc chỉ vì đã xử lý xong một request.

## 2. Tác vụ một lần: chạy đến khi hoàn thành

Tác vụ một lần (one-off task hoặc one-time job) được khởi chạy để thực hiện một công việc hữu hạn. Khi công việc thành công hoặc thất bại cuối cùng, tiến trình kết thúc và ghi nhận kết quả. Tác vụ có thể được người vận hành chạy thủ công, được pipeline phát hành gọi, hoặc được một sự kiện kích hoạt.

Ví dụ:

- Import một tập dữ liệu ban đầu vào hệ thống mới.
- Tạo báo cáo cho một khoảng thời gian được yêu cầu.
- Chạy migration schema trong một đợt phát hành.
- Tính lại chỉ mục tìm kiếm sau khi thay đổi cấu trúc dữ liệu.
- Xử lý một lô file đã được tải lên.

Khác với dịch vụ dài hạn, một tác vụ hoàn thành bình thường phải thoát. Hệ thống điều phối thường lưu trạng thái như `Pending`, `Running`, `Succeeded` hoặc `Failed`, cùng thời điểm bắt đầu, kết thúc, mã thoát và log liên quan. Việc tiến trình đã thoát là tín hiệu vòng đời, còn mã thoát và kết quả nghiệp vụ mới cho biết công việc thành công hay thất bại.

Khi triển khai tác vụ một lần, cần xác định:

- **Đầu vào:** tham số, phạm vi dữ liệu, file hoặc phiên bản cấu hình mà lần chạy sử dụng.
- **Điều kiện hoàn thành:** tiêu chí xác nhận toàn bộ công việc đã xử lý xong; không chỉ dựa vào việc tiến trình kết thúc.
- **Giới hạn thời gian:** timeout tổng thể và giới hạn cho từng bước để tránh tác vụ bị treo vô hạn.
- **Retry:** số lần thử lại, khoảng chờ và loại lỗi được phép retry. Lỗi dữ liệu hoặc tham số không hợp lệ thường cần sửa đầu vào thay vì lặp lại vô hạn.
- **Tính lặp an toàn:** nếu lần chạy bị gián đoạn sau khi đã ghi một phần dữ liệu, chạy lại có tạo bản ghi trùng hoặc thực hiện thao tác hai lần không?
- **Tài nguyên:** CPU, memory, dung lượng tạm và quyền truy cập chỉ cần cho thời gian chạy tác vụ.

Một tác vụ có thể chạy nhiều bản song song nếu chia được dữ liệu thành các phần độc lập. Tuy nhiên, cần kiểm soát phạm vi dữ liệu, khóa hoặc cơ chế điều phối để các lần chạy không xử lý chồng lấn ngoài dự kiến.

## 3. Tác vụ định kỳ: được bộ lập lịch kích hoạt theo thời gian

Tác vụ định kỳ (scheduled hoặc recurring task) thực hiện công việc lặp lại theo lịch, chẳng hạn mỗi giờ, mỗi ngày hoặc vào một ngày cụ thể trong tuần. Bộ lập lịch chịu trách nhiệm xác định thời điểm kích hoạt và tạo một lần thực thi mới. Mỗi lần chạy thường có vòng đời hữu hạn giống tác vụ một lần.

Ví dụ:

- Tổng hợp số liệu bán hàng lúc 01:00 mỗi ngày.
- Xóa dữ liệu tạm đã hết hạn mỗi đêm.
- Đối soát giao dịch vào cuối ngày.
- Đồng bộ dữ liệu từ đối tác mỗi 15 phút.
- Tạo snapshot hoặc kiểm tra tình trạng tài nguyên theo tuần.

Lịch có thể được biểu diễn bằng cron expression hoặc cấu hình lịch riêng của nền tảng. Khi thiết kế lịch, cần chỉ rõ múi giờ, cách xử lý thời điểm chuyển giờ mùa hè nếu nền tảng có áp dụng, và hành vi khi scheduler hoặc môi trường chạy bị gián đoạn.

Những câu hỏi cần trả lời trước khi đưa lịch vào production:

- **Nếu bỏ lỡ một thời điểm chạy:** có chạy bù khi hệ thống hoạt động trở lại không, hay bỏ qua lần đó?
- **Nếu lần trước chưa kết thúc:** lần mới có được phép bắt đầu không? Cần chính sách cho phép song song, bỏ qua lần mới, hoặc chờ lần cũ hoàn tất.
- **Nếu chạy trùng:** hai instance có thể cùng cập nhật một tập dữ liệu không? Cần khóa phân tán, lease, partition hoặc cơ chế chống trùng phù hợp.
- **Nếu chạy chậm hơn chu kỳ:** hệ thống có tạo hàng đợi các lần chạy bị dồn lại không? Có cần giới hạn số lần chạy tồn đọng?
- **Nếu retry:** retry trong cùng một lần chạy hay tạo một execution mới? Cách lưu execution ID giúp phân biệt các lần thử.
- **Nếu đổi lịch:** thay đổi có áp dụng ngay, có kích hoạt chạy bù hoặc làm phát sinh hai lịch trùng nhau không?

Ví dụ, job đối soát chạy mỗi ngày lúc 02:00 và thường mất 20 phút. Nếu hôm nay job vẫn chạy sau 02:00 ngày mai, scheduler cần một chính sách rõ ràng: không cho chạy chồng lấn, chạy song song theo ngày dữ liệu độc lập, hoặc đánh dấu lần mới bị bỏ qua. Không nên để hành vi phụ thuộc vào mặc định chưa được kiểm tra của nền tảng.

## 4. So sánh ba kiểu thực thi

| Tiêu chí | Dịch vụ dài hạn | Tác vụ một lần | Tác vụ định kỳ |
|---|---|---|---|
| Mục đích | Phục vụ liên tục hoặc xử lý sự kiện liên tục | Hoàn thành một công việc hữu hạn | Lặp lại công việc theo lịch |
| Cách khởi chạy | Bộ điều phối duy trì tiến trình | Người dùng, pipeline hoặc sự kiện | Scheduler tạo lần chạy theo lịch |
| Kết thúc bình thường | Tiếp tục chạy | Thoát khi hoàn tất | Mỗi lần chạy thoát khi hoàn tất |
| Trạng thái cần theo dõi | Ready, healthy, serving, restarting | Pending, running, succeeded, failed | Lịch, từng execution, missed/overlapping run |
| Mở rộng | Thường tăng/giảm replica theo tải | Chia lô hoặc chạy worker song song | Có thể chạy nhiều execution, cần kiểm soát trùng lặp |
| Rủi ro nổi bật | Mất sẵn sàng, lỗi khi rollout hoặc dừng | Chạy dở, xử lý một phần, retry gây lặp | Bỏ lỡ lịch, chạy chồng lấn, dồn execution |
| Tín hiệu hoàn thành | Không có trạng thái hoàn thành nghiệp vụ thông thường | Mã thoát và kết quả công việc | Kết quả của từng lần chạy và mức đáp ứng lịch |

Một worker đọc queue liên tục là dịch vụ dài hạn dù công việc bên trong được xử lý theo từng message. Nếu hệ thống tạo một container riêng cho mỗi message rồi kết thúc sau khi xử lý, đó là mô hình task theo sự kiện. Cả hai cách đều hợp lệ; lựa chọn phụ thuộc vào thời gian xử lý, tải, chi phí khởi động, khả năng cô lập và cơ chế retry.

## 5. Cùng một artifact có thể có nhiều kiểu chạy

Một container image không nhất thiết chỉ đại diện cho một kiểu thực thi. Cùng một image có thể chứa chương trình hỗ trợ nhiều command hoặc entrypoint khác nhau. Ví dụ, image `billing-app` có thể được chạy như sau:

```bash
# Dịch vụ API chạy liên tục
docker run billing-app serve-api

# Tác vụ một lần để nhập dữ liệu
docker run billing-app import-data --file /input/accounts.csv

# Tác vụ đối soát cho một ngày cụ thể
docker run billing-app reconcile --date 2026-12-01
```

Trong môi trường production, ba kiểu chạy này nên có cấu hình triển khai riêng: command, biến môi trường, secret, tài nguyên, quyền truy cập, timeout và chính sách restart khác nhau. Việc dùng chung image giúp tái sử dụng artifact đã build, nhưng không có nghĩa các tiến trình phải dùng chung một lifecycle hoặc cùng chính sách vận hành.

Ví dụ với Kubernetes, `Deployment` thường phù hợp để duy trì các replica của dịch vụ dài hạn; `Job` quản lý một hoặc nhiều Pod nhằm hoàn thành công việc; `CronJob` tạo Job theo lịch. Đây là các loại workload minh họa cho ba kiểu vòng đời, không phải tên gọi bắt buộc của mọi nền tảng. Các hệ thống cloud hoặc orchestrator khác có thể dùng tên và cơ chế tương đương.

```mermaid
flowchart TD
    A[Artifact / container image] --> B{Kieu thuc thi}
    B --> C[Long-running service]
    B --> D[One-off task]
    B --> E[Scheduled task]
    C --> F[Supervisor duy tri replica]
    D --> G[Execution hoan tat va thoat]
    E --> H[Scheduler kich hoat]
    H --> I[Mot execution moi]
    I --> J[Hoan tat va ghi ket qua]
```

## 6. Retry, tính lặp an toàn và xử lý lỗi

Retry là cần thiết khi lỗi có tính tạm thời, nhưng retry không tự động làm cho một tác vụ an toàn. Một lần chạy có thể đã ghi dữ liệu hoặc gọi dịch vụ bên ngoài trước khi bị timeout. Nếu chạy lại toàn bộ, hệ thống có thể ghi trùng hoặc gửi thông báo hai lần.

**Idempotency** là tính chất khi thực hiện lại cùng một thao tác với cùng định danh nghiệp vụ không làm thay đổi kết quả cuối cùng ngoài dự kiến. Với tác vụ xử lý thanh toán, có thể dùng idempotency key gắn với giao dịch; với import dữ liệu, có thể dùng khóa tự nhiên hoặc bảng checkpoint để nhận biết bản ghi đã được xử lý.

Một thiết kế retry tốt cần:

- Phân loại lỗi tạm thời và lỗi không thể khắc phục bằng cách thử lại.
- Dùng exponential backoff và jitter để tránh nhiều lần retry cùng lúc gây quá tải.
- Đặt giới hạn số lần thử và thời gian tối đa.
- Ghi nhận execution ID, attempt number, input version và checkpoint.
- Có cơ chế xử lý thủ công hoặc dead-letter cho công việc thất bại kéo dài.
- Bảo đảm các bước đã hoàn thành có thể được bỏ qua an toàn khi tiếp tục hoặc chạy lại.

Với dịch vụ dài hạn, retry thường diễn ra ở cấp request, message hoặc kết nối; không nên để một lỗi đơn lẻ làm tiến trình thoát nếu có thể xử lý cô lập. Với tác vụ một lần và định kỳ, retry có thể khởi động lại toàn bộ execution hoặc tiếp tục từ checkpoint. Cần chọn cấp retry phù hợp để tránh nhân đôi tác động.

## 7. Dừng, thay thế và cập nhật phiên bản

Khi rollout một phiên bản mới, dịch vụ dài hạn thường được thay thế dần. Instance mới khởi động, qua kiểm tra readiness rồi mới nhận lưu lượng; instance cũ ngừng nhận công việc mới và hoàn tất request đang xử lý trong thời gian graceful shutdown. Nếu thời gian dừng quá ngắn, request hoặc message đang xử lý có thể bị mất hoặc phải retry.

Tác vụ một lần có thể đang chạy đúng lúc cần triển khai phiên bản mới. Nhóm vận hành cần quyết định có chờ task hoàn thành, dừng task và tiếp tục từ checkpoint, hay cho phép task hiện tại dùng image cũ trong khi lần chạy tiếp theo dùng image mới. Với migration dữ liệu, phải kiểm tra tương thích schema và phiên bản ứng dụng trước khi dừng hoặc khởi chạy lại.

Đối với tác vụ định kỳ, cập nhật scheduler hoặc command cần tránh tạo hai lịch hoạt động cùng lúc. Cần biết execution đang chạy thuộc phiên bản nào, lịch nào tạo ra nó và thay đổi mới có ảnh hưởng đến execution hiện tại hay chỉ áp dụng cho lần sau.

Rollback cũng phụ thuộc kiểu thực thi. Dịch vụ có thể chuyển traffic về replica của phiên bản trước. Tác vụ đã ghi dữ liệu thì không thể luôn “hoàn tác” chỉ bằng cách chạy lại image cũ; cần nghiệp vụ bù trừ hoặc phục hồi dữ liệu. Với lịch định kỳ, rollback cần khôi phục cả cấu hình lịch, command và phiên bản chương trình, đồng thời xem xét các execution đã chạy trong giai đoạn lỗi.

## 8. Ví dụ: nền tảng bán hàng

Một nền tảng bán hàng có thể tổ chức runtime như sau:

| Thành phần | Kiểu thực thi | Lý do |
|---|---|---|
| `orders-api` | Dịch vụ dài hạn | Liên tục nhận request đặt hàng và truy vấn trạng thái |
| `queue-consumer` | Dịch vụ dài hạn | Duy trì kết nối queue và xử lý message liên tục |
| `import-catalog` | Tác vụ một lần | Nhập một file danh mục cụ thể rồi kết thúc |
| `reconcile-payments` | Tác vụ định kỳ | Đối soát giao dịch theo ngày |
| `cleanup-expired-carts` | Tác vụ định kỳ | Xóa hoặc đánh dấu giỏ hàng hết hạn theo lịch |

`orders-api` cần readiness check để chỉ nhận request khi đã sẵn sàng. `queue-consumer` cần xử lý tín hiệu dừng để ngừng nhận message mới và hoàn tất hoặc trả lại message đang xử lý. `import-catalog` cần ghi nhận file đầu vào, số dòng thành công/thất bại và checkpoint để có thể tiếp tục. `reconcile-payments` cần khóa hoặc cơ chế chống chạy trùng theo ngày dữ liệu, đồng thời tạo báo cáo cho từng execution.

Các thành phần có thể dùng chung thư viện nghiệp vụ hoặc image, nhưng cần được triển khai theo workload phù hợp. Khi một bản phát hành thay đổi logic tính giá, nhóm cần xác định dịch vụ API và các job liên quan có phải cập nhật đồng thời hay không, dựa trên tính tương thích của dữ liệu và kết quả nghiệp vụ.

## 9. Checklist thiết kế trước khi triển khai

Trước khi cấu hình workload trong môi trường đích, hãy xác định:

1. Chương trình có chạy liên tục hay có điều kiện hoàn thành rõ ràng?
2. Ai hoặc thành phần nào khởi chạy nó: bộ điều phối, người vận hành, pipeline, sự kiện hay scheduler?
3. Cần bao nhiêu instance đồng thời và tiêu chí scale là gì?
4. Health/readiness check hay trạng thái hoàn thành nào chứng minh workload hoạt động đúng?
5. Khi dừng hoặc cập nhật, công việc đang xử lý được hoàn tất, checkpoint hay retry như thế nào?
6. Timeout, retry, backoff, idempotency và giới hạn chạy song song được cấu hình ra sao?
7. Log, metric, execution ID và cảnh báo nào giúp truy vết từng lần chạy?
8. Rollback hoặc phục hồi dữ liệu cần những bước nào nếu workload đã tạo ra tác động một phần?

Khi mô tả một đơn vị triển khai, hãy ghi rõ kiểu thực thi, command/entrypoint, artifact version, cấu hình, tài nguyên, chính sách restart/retry và tín hiệu xác minh. Những thông tin này giúp pipeline và nền tảng điều phối quản lý đúng vòng đời của từng workload, đồng thời giúp người vận hành phân biệt một dịch vụ đang phục vụ, một tác vụ đã hoàn thành và một lịch chạy đang bị trễ hoặc thất bại.
