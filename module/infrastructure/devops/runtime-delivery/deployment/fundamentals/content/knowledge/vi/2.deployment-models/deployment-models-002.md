# Phân biệt phiên bản phần mềm, bản triển khai và bản sao đang chạy

Khi vận hành một ứng dụng, câu hỏi “đang chạy phiên bản nào?” thường chưa đủ để xác định chính xác hệ thống đang ở trạng thái nào. Một phiên bản phần mềm có thể được triển khai nhiều lần ở các môi trường khác nhau; mỗi lần triển khai có thể tạo ra nhiều bản sao chạy đồng thời. Trong lúc cập nhật, các bản sao cũ và mới thậm chí có thể cùng tồn tại trong một khoảng thời gian.

Để theo dõi và xử lý sự cố chính xác, cần phân biệt ba đối tượng: **phiên bản phần mềm** mô tả nội dung phần mềm được đóng gói; **bản triển khai** mô tả việc đưa một artifact cùng cấu hình vào một môi trường; **bản sao đang chạy** là một tiến trình hoặc đơn vị thực thi cụ thể được tạo ra trong môi trường đó.

## 1. Phiên bản phần mềm: phần mềm nào được tạo ra?

Phiên bản phần mềm (software version) định danh một lần phát hành hoặc một tập nội dung phần mềm. Nó thường gắn với mã nguồn, bản build và artifact được lưu trong kho như package registry hoặc container registry.

Ví dụ, nhóm phát triển phát hành dịch vụ `orders-api` phiên bản `2.4.1`. Phiên bản này có thể được tạo từ một Git tag, sau đó biên dịch và đóng gói thành một container image. Khi image được đẩy lên registry, digest của image cung cấp định danh nội dung bất biến, chẳng hạn `sha256:<digest>`.

Phiên bản dạng `2.4.1` dễ đọc và thuận tiện cho giao tiếp. Tuy nhiên, chỉ dựa vào tag có thể chưa đủ để xác định chính xác các byte sẽ chạy: một số registry cho phép tag được gán lại cho image khác. Khi cần truy vết hoặc bảo đảm triển khai đúng artifact đã kiểm thử, nên lưu cả digest bất biến.

Một phiên bản phần mềm trả lời các câu hỏi:

- Mã nguồn hoặc gói phần mềm thuộc lần phát hành nào?
- Artifact nào được tạo ra từ quá trình build?
- Nội dung artifact có đúng với bản đã kiểm thử hay không?

Phiên bản phần mềm không tự cho biết artifact đang được cài ở môi trường nào, có bao nhiêu bản sao đang chạy hoặc các bản sao đó có khỏe mạnh hay không.

## 2. Bản triển khai: artifact nào được đưa vào môi trường nào?

Bản triển khai (deployment) gắn một artifact cụ thể với một môi trường đích và cấu hình vận hành tại thời điểm triển khai. Trong thực tế, từ “deployment” thường chỉ cả **lần thực hiện thao tác triển khai** và **revision/trạng thái được tạo ra sau thao tác đó**. Khi theo dõi lịch sử, cần ghi nhận mã định danh của lần triển khai hoặc revision để phân biệt các lần thực hiện.

Một bản ghi triển khai thường có các thông tin:

- Môi trường đích, ví dụ `staging` hoặc `production`.
- Phiên bản và digest của artifact được triển khai.
- Tham chiếu đến cấu hình, secret hoặc config revision được sử dụng; giá trị bí mật không nên ghi trực tiếp vào bản ghi.
- Thời điểm, người hoặc pipeline khởi chạy triển khai.
- Chiến lược rollout, chẳng hạn rolling, blue-green hoặc canary.
- Trạng thái và kết quả triển khai, bao gồm các bước kiểm tra sau phát hành.

Cùng một artifact `orders-api:2.4.1` có thể được triển khai lên `staging` vào buổi sáng và lên `production` vào buổi chiều. Đây là hai lần triển khai khác nhau vì chúng có môi trường, cấu hình, thời điểm và mã revision riêng, dù cùng tham chiếu đến một artifact.

Tương tự, nếu ứng dụng không đổi nhưng cấu hình production được cập nhật, hệ thống có thể tạo một revision triển khai mới trong khi phiên bản phần mềm và digest artifact vẫn giữ nguyên. Vì vậy, khi điều tra một khác biệt giữa hai môi trường, cần kiểm tra cả artifact lẫn cấu hình đi kèm.

Bản triển khai trả lời các câu hỏi:

- Artifact nào đã được đưa vào môi trường cụ thể?
- Cấu hình và chiến lược rollout nào được áp dụng?
- Lần triển khai nào đã tạo ra trạng thái hiện tại, và kết quả ra sao?

Một bản triển khai thành công về mặt thao tác chưa chắc đồng nghĩa ứng dụng đã phục vụ tốt. Kết quả còn phải được xác minh bằng health check, kiểm tra lưu lượng và các chỉ số vận hành phù hợp.

## 3. Bản sao đang chạy: đơn vị thực thi cụ thể nào đang phục vụ?

Bản sao đang chạy (running instance hoặc replica) là một đơn vị thực thi cụ thể của ứng dụng. Tùy kiến trúc, nó có thể là một process, một container, một Kubernetes Pod, một VM hoặc một instance trên nền tảng cloud.

Một bản triển khai thường tạo ra một hoặc nhiều bản sao. Ví dụ, deployment của `orders-api` có thể duy trì ba Pod để chia tải. Các Pod này cùng chạy một digest image và nhận cấu hình thuộc revision triển khai tương ứng, nhưng mỗi Pod có danh tính runtime riêng, vị trí chạy riêng và thời điểm khởi động riêng.

Thông tin hữu ích để nhận diện một bản sao đang chạy gồm:

- Instance ID, container ID hoặc Pod name.
- Node/host đang chạy và thời điểm khởi động.
- Image digest hoặc package version thực tế được nạp.
- Trạng thái readiness, liveness và tình trạng nhận lưu lượng.
- Các thông tin runtime cần thiết để liên kết log, metric và trace.

Bản sao đang chạy có vòng đời ngắn hơn phiên bản phần mềm. Khi một Pod bị thay thế hoặc process khởi động lại, instance ID có thể thay đổi trong khi artifact và bản triển khai vẫn giữ nguyên. Ngược lại, khi scale từ ba lên năm replica, hệ thống có thêm bản sao đang chạy mà không nhất thiết tạo ra phiên bản phần mềm mới.

## 4. Quan hệ giữa ba đối tượng

Luồng triển khai đi từ artifact đã được tạo ra đến một revision triển khai trong môi trường, sau đó revision đó được thực thi bởi các bản sao runtime:

```mermaid
flowchart TD
    A[Ma nguon va phien ban 2.4.1] --> B[Build artifact]
    B --> C[Artifact image digest]
    C --> D[Deployment revision tren production]
    E[Config revision production] --> D
    D --> F[Replica / Pod 1]
    D --> G[Replica / Pod 2]
    D --> H[Replica / Pod 3]
```

Ba đối tượng có quan hệ với nhau nhưng không thể thay thế tên gọi cho nhau:

| Đối tượng | Định danh ví dụ | Phạm vi | Thay đổi khi nào? |
|---|---|---|---|
| Phiên bản phần mềm | `orders-api 2.4.1`, image digest | Nội dung artifact | Khi phát hành hoặc build ra artifact mới |
| Bản triển khai | `prod-deploy-2026-12-02-01` | Một lần/revision triển khai trong môi trường | Khi thực hiện triển khai hoặc tạo revision cấu hình/rollout mới |
| Bản sao đang chạy | `orders-api-pod-7f8c...` | Một process, container, Pod hoặc VM | Khi instance được tạo, thay thế, khởi động lại hoặc kết thúc |

Một artifact có thể được dùng trong nhiều bản triển khai. Một bản triển khai có thể quản lý nhiều bản sao đang chạy. Trong một đợt rolling update, một số bản sao cũ có thể vẫn phục vụ trong khi các bản sao mới đang khởi động và được kiểm tra.

## 5. Ví dụ: cùng phiên bản nhưng nhiều lần triển khai

Giả sử nhóm phát triển build `orders-api:2.4.1` và lưu image với digest `sha256:abc...`. Artifact này được kiểm thử ở staging, sau đó được đưa lên production.

| Thuộc tính | Triển khai staging | Triển khai production |
|---|---|---|
| Phiên bản phần mềm | `2.4.1` | `2.4.1` |
| Artifact digest | `sha256:abc...` | `sha256:abc...` |
| Deployment ID | `staging-deploy-018` | `prod-deploy-042` |
| Cấu hình | `staging-config-r8` | `prod-config-r18` |
| Bản sao | 2 Pod | 3 Pod |

Hai môi trường đang dùng cùng nội dung phần mềm nhưng có deployment ID, cấu hình và số lượng replica khác nhau. Nếu chỉ xem nhãn `2.4.1`, người vận hành sẽ không biết một request cụ thể được xử lý trong môi trường nào, bởi revision nào hoặc bởi Pod nào.

Trong lúc cập nhật production từ `2.4.1` lên `2.5.0` theo chiến lược rolling, hệ thống có thể tạm thời chạy hai Pod phiên bản `2.4.1` và một Pod phiên bản `2.5.0`. Đây là trạng thái chuyển tiếp bình thường nếu rollout được thiết kế như vậy và khả năng tương thích giữa các phiên bản được bảo đảm. Vì thế, cần kiểm tra trạng thái của từng replica thay vì giả định toàn bộ môi trường đã đổi phiên bản ngay khi lệnh triển khai bắt đầu.

## 6. Triển khai lại và rollback

Triển khai lại cùng một artifact có thể cần thiết khi khôi phục môi trường, thay đổi cấu hình hoặc tái tạo các bản sao bị lỗi. Khi đó, phiên bản phần mềm có thể không đổi nhưng bản triển khai và danh tính các bản sao mới sẽ khác.

Rollback thường tạo một lần triển khai mới tham chiếu đến artifact trước đó. Ví dụ, khi `2.5.0` gây lỗi, pipeline có thể tạo deployment revision mới dùng lại digest của `2.4.1`. Lịch sử vẫn giữ lần triển khai `2.5.0` đã xảy ra và ghi thêm lần rollback. Các Pod mới được tạo từ artifact cũ có instance ID mới.

Do đó, rollback không có nghĩa là xóa lịch sử triển khai hoặc làm cho các bản sao hiện tại quay ngược thời gian. Đây là một hành động triển khai có thể truy vết, chọn lại artifact đã biết và tạo trạng thái runtime mới. Với thay đổi schema dữ liệu hoặc migration không tương thích ngược, rollback ứng dụng còn phụ thuộc vào khả năng tương thích của dữ liệu; việc chọn lại image cũ tự nó không bảo đảm hệ thống phục hồi hoàn toàn.

## 7. Cách dùng ba khái niệm khi theo dõi sự cố

Khi một request gặp lỗi, hãy lần theo ba lớp định danh:

1. **Phiên bản phần mềm:** request được xử lý bởi artifact version và digest nào? Artifact đó có trùng với bản đã kiểm thử không?
2. **Bản triển khai:** artifact được đưa vào môi trường bằng deployment revision nào? Cấu hình, rollout và thời điểm triển khai có gì thay đổi?
3. **Bản sao đang chạy:** request đi qua Pod/container/process nào? Instance đó có readiness tốt không, có restart bất thường hay lỗi riêng trên một node không?

Ví dụ, nếu chỉ một Pod trả về lỗi trong khi các Pod còn lại hoạt động bình thường, nguyên nhân có thể nằm ở instance, node hoặc trạng thái runtime. Nếu tất cả Pod production cùng lỗi sau một deployment nhưng staging vẫn ổn, cần so sánh deployment revision và cấu hình hai môi trường. Nếu lỗi xuất hiện ở mọi môi trường dùng cùng digest, cần kiểm tra chính artifact hoặc thay đổi mã nguồn.

Việc ghi log và telemetry nên mang theo các trường định danh phù hợp như service version, artifact digest, deployment ID/revision, environment và instance ID. Các trường này giúp nối một dấu vết request với đúng lần triển khai và bản sao đã xử lý nó.

## 8. Những nhầm lẫn thường gặp

- **Cho rằng một phiên bản chỉ có một bản triển khai:** một artifact có thể được triển khai nhiều lần ở nhiều môi trường hoặc nhiều thời điểm.
- **Cho rằng một bản triển khai chỉ có một bản sao:** hệ thống thường tạo nhiều replica để chịu tải và tăng tính sẵn sàng.
- **Cho rằng triển khai thành công nghĩa là ứng dụng khỏe mạnh:** thao tác rollout có thể hoàn tất trong khi health check, truy cập phụ thuộc hoặc xử lý request vẫn lỗi.
- **Dùng tag thay cho định danh artifact bất biến:** tag có thể bị di chuyển; digest giúp xác định chính xác nội dung image.
- **Cho rằng mọi replica đổi phiên bản cùng một thời điểm:** rolling update và canary thường tạo trạng thái có nhiều phiên bản cùng tồn tại trong thời gian chuyển tiếp.

Khi báo cáo trạng thái phát hành, hãy nêu rõ phiên bản hoặc digest của artifact, deployment revision và môi trường, cùng trạng thái/số lượng bản sao đang chạy. Ba thông tin này tạo thành bức tranh đủ rõ để xác định phần mềm nào đã được phát hành, nó được triển khai ở đâu và những đơn vị thực thi nào đang phục vụ người dùng.
