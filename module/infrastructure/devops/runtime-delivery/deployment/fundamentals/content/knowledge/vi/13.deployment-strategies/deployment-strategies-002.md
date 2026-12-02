# Thay toàn bộ phiên bản bằng chiến lược Recreate

Khi phát hành phiên bản mới, một cách triển khai đơn giản là dừng toàn bộ instance của phiên bản đang chạy rồi mới tạo instance của phiên bản mới. Cách này được gọi là **Recreate deployment**. Trong khoảng chuyển tiếp, ứng dụng có thể không có instance nào sẵn sàng nhận lưu lượng. Khi phiên bản mới khởi động và vượt qua các bước kiểm tra, hệ thống mới đưa dịch vụ trở lại hoạt động.

Recreate phù hợp với workload có thể chấp nhận thời gian gián đoạn, ứng dụng nội bộ ít người dùng hoặc hệ thống mà hai phiên bản không thể chạy đồng thời. Đổi lại, nhóm cần chủ động lập lịch downtime, chuẩn bị phục hồi và xác minh dữ liệu. Với DEVOPS_DEPLOYMENT_FUNDAMENTALS, hiểu đúng chiến lược này giúp lựa chọn cách thay phiên bản dựa trên yêu cầu sẵn sàng và khả năng tương thích của ứng dụng.

## 1. Recreate hoạt động như thế nào?

Recreate thực hiện thay thế theo hai giai đoạn chính:

1. **Dừng phiên bản hiện tại:** ngừng đưa request mới đến các instance cũ, drain công việc đang xử lý, sau đó kết thúc và loại bỏ toàn bộ instance thuộc phiên bản cũ.
2. **Tạo phiên bản mới:** khởi tạo các instance mới từ artifact và cấu hình đã chọn, chờ ứng dụng hoàn tất startup và đạt readiness, sau đó cho phép nhận lưu lượng.

Điểm cốt lõi là hai nhóm instance cũ và mới không cùng phục vụ trong quá trình thay thế. Vì vậy, Recreate tránh được tình trạng hai phiên bản ứng dụng cùng chạy và cùng truy cập dữ liệu trong thời gian rollout. Tuy nhiên, điều đó không tự bảo đảm migration dữ liệu hoặc thay đổi API có thể rollback an toàn.

```mermaid
flowchart TD
    A[Version cu dang phuc vu] --> B[Thong bao va drain traffic]
    B --> C[Stop va xoa toan bo instance cu]
    C --> D[Khoang gian doan dich vu]
    D --> E[Tao instance cua version moi]
    E --> F[Startup va readiness checks]
    F --> G{Version moi san sang?}
    G -- Co --> H[Mo traffic va xac minh]
    G -- Khong --> I[Dieu tra hoac khoi phuc version cu]
```

Trong giai đoạn giữa khi instance cũ đã dừng và instance mới chưa ready, endpoint của dịch vụ có thể không còn backend khỏe. Người dùng có thể nhận lỗi, timeout hoặc thông báo bảo trì tùy cách hệ thống xử lý.

## 2. Trình tự triển khai chi tiết

Một lần Recreate có kiểm soát nên gồm các bước sau:

**Chuẩn bị release:** xác định artifact và digest, cấu hình đích, thay đổi dữ liệu, thời gian bảo trì, người phụ trách và tiêu chí xác minh. Kiểm tra trước capacity, quyền, secrets, phụ thuộc và khả năng tải artifact.

**Thông báo và chặn công việc mới:** nếu dịch vụ có giao diện người dùng, bật maintenance mode hoặc trả thông báo phù hợp. Với API, có thể trả mã trạng thái và hướng dẫn retry theo hợp đồng đã thống nhất. Dừng scheduler hoặc consumer để không tạo thêm công việc trong lúc thay thế.

**Drain và dừng phiên bản cũ:** chuyển readiness sang not ready, rút endpoint khỏi load balancer, chờ request và job đang chạy hoàn tất trong giới hạn thời gian, sau đó đóng kết nối và kết thúc process. Cần xử lý session, WebSocket, transaction và message queue theo chính sách của ứng dụng.

**Thay phiên bản:** sau khi xác nhận các instance cũ đã dừng, tạo toàn bộ replica mới từ artifact đã chọn. Nạp cấu hình và secrets của đúng môi trường; xác minh các tài nguyên được tạo đúng số lượng và đúng phiên bản.

**Chờ startup và readiness:** theo dõi thời gian khởi động, kết nối database và dịch vụ phụ thuộc, health check và log. Không đưa lưu lượng vào instance chỉ vì process đã chạy.

**Mở lại lưu lượng và xác minh:** thêm endpoint mới vào pool, tắt maintenance mode nếu có, chạy smoke test và theo dõi metric, log, trace cùng chỉ số nghiệp vụ. Chỉ đánh dấu release hoàn tất khi các tiêu chí đã định được đáp ứng.

## 3. Đặc điểm và đánh đổi của Recreate

| Khía cạnh | Đặc điểm của Recreate |
|---|---|
| Thời gian gián đoạn | Có downtime trong lúc không có phiên bản nào ready |
| Phiên bản chạy đồng thời | Không chủ đích chạy instance cũ và mới cùng lúc |
| Độ phức tạp rollout | Quy trình thay thế tương đối đơn giản |
| Nhu cầu capacity tạm thời | Thường không cần surge để chạy hai nhóm instance song song; vẫn cần đủ capacity cho nhóm mới và hệ thống nền |
| Khả năng quan sát lỗi | Lỗi startup của phiên bản mới có thể khiến dịch vụ tiếp tục ngừng phục vụ cho đến khi sửa hoặc phục hồi |
| Rollback | Cần triển khai lại artifact cũ; vẫn phụ thuộc vào tính tương thích của dữ liệu và cấu hình |
| Phạm vi phù hợp | Workload chấp nhận downtime hoặc không thể chạy hai phiên bản cùng thời điểm |

Ưu điểm chính là tránh giai đoạn hai phiên bản cùng hoạt động. Điều này có thể hữu ích khi phiên bản cũ và mới dùng chung tài nguyên độc quyền, có giới hạn một tiến trình, hoặc không tương thích khi chạy song song. Quy trình cũng dễ mô hình hóa vì chỉ có một nhóm phiên bản được khởi tạo tại một thời điểm.

Đánh đổi lớn nhất là tính sẵn sàng. Ngay cả khi việc dừng phiên bản cũ diễn ra nhanh, phiên bản mới vẫn cần thời gian tạo tài nguyên, tải image, khởi tạo runtime, kết nối phụ thuộc và vượt readiness. Nếu startup kéo dài hoặc thất bại, downtime sẽ kéo dài theo.

## 4. Khi nào nên chọn Recreate?

Recreate có thể là lựa chọn hợp lý trong các tình huống sau:

- **Downtime được chấp nhận:** ứng dụng nội bộ, công cụ quản trị hoặc dịch vụ chỉ dùng theo khung giờ có thể có cửa sổ bảo trì.
- **Không thể chạy hai phiên bản đồng thời:** ứng dụng dùng tài nguyên độc quyền, thiết bị phần cứng hoặc cơ chế khóa không hỗ trợ nhiều instance.
- **Thay đổi cần dừng toàn bộ workload:** một số thay đổi runtime hoặc cấu trúc triển khai yêu cầu dừng hoàn toàn trước khi khởi động lại.
- **Môi trường đơn giản hoặc tài nguyên hạn chế:** không đủ capacity để giữ phiên bản cũ và mới cùng chạy trong một khoảng thời gian.
- **Dịch vụ có lịch vận hành riêng:** tác vụ batch hoặc hệ thống theo ca có thể dừng giữa các chu kỳ xử lý và khởi động lại theo lịch.

Recreate thường không phù hợp với dịch vụ người dùng cần hoạt động liên tục, API giao dịch không có phương án bảo trì, hoặc workload mà mỗi phút downtime đều ảnh hưởng đáng kể đến nghiệp vụ. Khi đó, nhóm nên xem xét chiến lược giữ phiên bản cũ phục vụ cho đến khi phiên bản mới sẵn sàng, chẳng hạn rolling, blue-green hoặc canary, nếu ứng dụng và dữ liệu hỗ trợ.

## 5. Quản lý downtime và trải nghiệm người dùng

Downtime của Recreate không chỉ là thời gian thực hiện lệnh thay thế. Có thể phân tích tổng thời gian gián đoạn thành:

- Thời gian thông báo, chặn request mới và drain.
- Thời gian dừng và giải phóng instance cũ.
- Thời gian tạo tài nguyên và tải artifact mới.
- Thời gian startup, nạp cấu hình và kết nối dependency.
- Thời gian chờ readiness, smoke test và xác minh nghiệp vụ.
- Thời gian phục hồi nếu phiên bản mới không đạt tiêu chí.

Nhóm cần đo các khoảng thời gian này trong môi trường gần production, thay vì ước lượng chỉ từ thời gian chạy lệnh deploy. Có thể chọn khung giờ ít lưu lượng, thông báo trước, bật maintenance page hoặc cung cấp endpoint trạng thái để client biết dịch vụ đang bảo trì.

Với API, cần xác định cách client xử lý request trong thời gian gián đoạn. Nếu trả lỗi tạm thời, response nên giúp client biết có thể retry hay không và cần chờ bao lâu. Không khuyến khích retry dồn dập vì có thể tạo đợt tải lớn ngay khi dịch vụ mở lại. Dùng exponential backoff, jitter và idempotency key cho thao tác ghi phù hợp.

## 6. Capacity và tài nguyên khi dùng Recreate

Recreate thường tránh nhu cầu giữ đồng thời toàn bộ replica cũ và mới, nhưng không có nghĩa không cần lập kế hoạch capacity. Sau khi phiên bản cũ dừng, phiên bản mới vẫn phải được cấp đủ CPU, memory, storage, network và quota để khởi động đầy đủ.

Những yếu tố cần kiểm tra:

- Cluster còn đủ tài nguyên để đặt toàn bộ replica mới theo cấu hình mong muốn.
- Image registry và network có thể phục vụ việc tải artifact trong thời gian dự kiến.
- Database, cache, queue và dịch vụ phụ thuộc chịu được việc các instance mới kết nối gần như đồng thời.
- Cache warm-up, migration hoặc tác vụ khởi tạo không tạo tải vượt khả năng của hệ thống.
- Có đủ tài nguyên hệ thống và headroom để ứng dụng đạt readiness.
- Nếu cần rollback, môi trường vẫn còn capacity để chạy lại phiên bản cũ.

Một rủi ro thường gặp là **connection storm**: sau khi toàn bộ instance mới khởi động, tất cả cùng mở connection pool đến database hoặc broker. Nếu không có giới hạn concurrency, startup jitter hoặc cơ chế retry/backoff, dịch vụ phụ thuộc có thể quá tải ngay khi phiên bản mới bắt đầu chạy.

## 7. Dữ liệu và migration trong Recreate

Vì phiên bản cũ đã dừng trước khi phiên bản mới bắt đầu, Recreate giảm nguy cơ hai phiên bản cùng ghi dữ liệu theo hai quy ước khác nhau trong lúc rollout. Tuy nhiên, migration vẫn cần được quản lý độc lập.

Trước khi triển khai, xác định migration chạy trước hay sau khi dừng ứng dụng. Nếu migration cần độc quyền truy cập dữ liệu, có thể dừng writer trước rồi chạy migration theo quy trình có kiểm soát. Nếu migration kéo dài, cần thông báo thời gian bảo trì và kiểm tra khả năng tiếp tục khi bị gián đoạn.

Các câu hỏi cần trả lời:

- Có cần backup hoặc snapshot trước migration không?
- Migration có thể chạy lại an toàn không?
- Nếu migration thất bại giữa chừng, dữ liệu đang ở trạng thái nào?
- Phiên bản mới có tương thích với dữ liệu sau migration không?
- Nếu phải quay lại phiên bản cũ, schema và dữ liệu có còn tương thích không?
- Có thể roll-forward để sửa lỗi mà không khôi phục toàn bộ dữ liệu không?

Không nên mặc định rollback artifact sẽ đảo ngược migration. Nếu migration xóa cột, đổi định dạng hoặc biến đổi dữ liệu không thể đảo ngược, phiên bản cũ có thể không chạy được dù artifact cũ vẫn còn. Cần có kế hoạch phục hồi dữ liệu hoặc roll-forward trước khi bắt đầu.

## 8. Rollback khi phiên bản mới không khởi động được

Với Recreate, sau khi phiên bản cũ đã bị dừng và loại bỏ, rollback thường là một lần triển khai Recreate khác: dừng hoặc xóa các instance mới, tạo lại instance từ artifact cũ, nạp cấu hình tương thích và chờ readiness.

Một quy trình phục hồi có thể gồm:

1. Dừng rollout và giữ maintenance mode nếu dịch vụ chưa thể phục vụ an toàn.
2. Thu thập log, event và trạng thái migration để xác định lỗi có ảnh hưởng đến dữ liệu không.
3. Quyết định rollback artifact hay roll-forward bằng bản sửa lỗi dựa trên trạng thái dữ liệu.
4. Nếu rollback được phép, xác minh artifact cũ, cấu hình, secret reference và dependency còn sẵn sàng.
5. Tạo lại phiên bản cũ và chờ startup/readiness.
6. Chạy smoke test, xác minh dữ liệu và mở lại lưu lượng.
7. Ghi nhận nguyên nhân, thời gian gián đoạn và hành động tiếp theo.

Để rollback nhanh, cần giữ artifact cũ, manifest, metadata, cấu hình cần thiết và hướng dẫn phục hồi. Cần kiểm thử quy trình này định kỳ; một artifact tồn tại trong registry nhưng không còn cấu hình tương thích hoặc không thể tải về thì chưa phải phương án rollback đáng tin cậy.

## 9. Ví dụ: cập nhật ứng dụng quản trị nội bộ

Giả sử một ứng dụng quản trị nội bộ chỉ được sử dụng trong giờ làm việc và có thể bảo trì 10 phút vào buổi tối. Ứng dụng chạy một instance và giữ session trong bộ nhớ. Phiên bản `2.1.0` cần thay bằng `2.2.0`; hai phiên bản không thể cùng sử dụng một tệp trạng thái cục bộ do định dạng đã thay đổi.

Nhóm chọn Recreate vì downtime ngắn được chấp nhận và không cần duy trì hai instance. Trước giờ bảo trì, nhóm xác minh artifact `2.2.0`, cấu hình, backup tệp trạng thái và khả năng phục hồi. Đến thời điểm triển khai, gateway hiển thị thông báo bảo trì, instance cũ ngừng nhận request, các phiên làm việc được kết thúc có thông báo và process thoát sạch.

Sau đó, pipeline thay artifact, cập nhật cấu hình và khởi động instance mới. Ứng dụng kiểm tra định dạng tệp trạng thái, kết nối database và vượt readiness. Nhóm chạy smoke test cho chức năng đăng nhập và tra cứu, xác nhận log không có lỗi rồi mở lại traffic.

Nếu phiên bản mới không đọc được trạng thái hoặc không vượt readiness trong thời hạn đã định, nhóm giữ maintenance mode và đánh giá khả năng rollback. Nếu tệp trạng thái đã được chuyển đổi không tương thích, việc khôi phục artifact cũ cần đi cùng phục hồi bản sao dữ liệu tương ứng. Ví dụ này cho thấy cửa sổ downtime cần bao gồm cả thời gian xác minh và khả năng phục hồi.

## 10. Những lỗi thường gặp khi triển khai Recreate

**Dừng bản cũ trước khi xác minh artifact mới:** nếu image không tồn tại hoặc không tương thích runtime, dịch vụ mất khả năng phục vụ ngay. Hãy hoàn tất preflight trước khi dừng instance.

**Không drain request và job:** thao tác đang chạy bị ngắt, message có thể được xử lý lặp hoặc transaction ở trạng thái không rõ. Cần có graceful shutdown và chính sách retry/idempotency.

**Mở traffic khi process vừa chạy:** ứng dụng chưa nạp xong cấu hình hoặc chưa kết nối dependency. Chỉ công bố readiness khi đủ điều kiện phục vụ.

**Không tính thời gian startup:** downtime thực tế dài hơn dự kiến do tải image, warm-up hoặc migration. Hãy đo và đặt deadline có dự phòng.

**Không chuẩn bị rollback:** artifact cũ đã bị xóa, cấu hình thay đổi hoặc schema không còn tương thích. Giữ đầy đủ release metadata và kiểm thử phục hồi.

**Migration không có kế hoạch phục hồi:** rollback code cũ nhưng dữ liệu đã thay đổi không thể đảo ngược. Đánh giá tương thích và backup/roll-forward trước khi triển khai.

**Retry đồng loạt khi mở lại dịch vụ:** nhiều client hoặc instance cùng kết nối lại gây connection storm. Dùng backoff, jitter và giới hạn concurrency.

## 11. Quan sát và tiêu chí hoàn tất

Trong suốt Recreate, cần theo dõi cả thời gian gián đoạn lẫn trạng thái ứng dụng:

- Thời điểm bắt đầu maintenance, bắt đầu drain, instance cũ dừng và instance mới ready.
- Số request bị từ chối, timeout hoặc retry trong cửa sổ bảo trì.
- Số instance cũ còn tồn tại và số instance mới đã được tạo.
- Thời gian startup, readiness và kết nối đến dependency.
- Trạng thái migration, số bản ghi xử lý và lỗi dữ liệu nếu có.
- CPU, memory, disk, network và connection count trong giai đoạn startup.
- Kết quả smoke test và các chỉ số nghiệp vụ sau khi mở traffic.

Một lần triển khai chỉ nên được đánh dấu hoàn tất khi phiên bản mới đúng artifact, đủ replica, readiness đạt, luồng nghiệp vụ quan trọng hoạt động, dữ liệu nhất quán và các chỉ số vận hành nằm trong ngưỡng chấp nhận. Nếu không đạt, cần giữ dịch vụ ở trạng thái bảo vệ và thực hiện kế hoạch phục hồi đã chọn.

## 12. Checklist trước khi chọn Recreate

Trước khi sử dụng chiến lược này, hãy xác nhận:

- Downtime đã được nghiệp vụ chấp nhận và có khung giờ phù hợp.
- Người dùng hoặc hệ thống phụ thuộc được thông báo về thời gian gián đoạn.
- Artifact mới, digest, cấu hình và secrets đã qua preflight.
- Có quy trình drain request, kết nối lâu và job đang chạy.
- Dịch vụ phụ thuộc và database sẵn sàng cho quá trình khởi động lại.
- Capacity đủ để tạo toàn bộ replica mới và vẫn có phương án chạy lại phiên bản cũ.
- Migration có backup, kiểm tra tương thích và kế hoạch khi thất bại giữa chừng.
- Readiness và smoke test xác định rõ điều kiện mở lại traffic.
- Artifact cũ và cấu hình tương ứng được giữ lại trong cửa sổ rollback.
- Có người chịu trách nhiệm, deadline, tiêu chí dừng và quy trình phục hồi.
- Metric và log đủ để đo downtime, startup và kết quả sau phát hành.

Recreate là chiến lược thay phiên bản rõ ràng và dễ hiểu: dừng toàn bộ phiên bản cũ rồi mới tạo phiên bản mới. Nó phù hợp khi downtime được chấp nhận hoặc không thể chạy hai phiên bản song song. Khi nhóm chuẩn bị artifact, dữ liệu, capacity, graceful shutdown, readiness và rollback đầy đủ, thời gian gián đoạn có thể được dự báo và kiểm soát tốt hơn.
