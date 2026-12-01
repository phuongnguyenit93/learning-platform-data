# Lập kế hoạch cửa sổ bảo trì và truyền đạt ảnh hưởng tới người dùng

Chiến lược **Recreate** thay thế toàn bộ nhóm Pod cũ trước khi khởi chạy nhóm Pod mới. Với một dịch vụ chỉ có một Deployment và một tập endpoint phục vụ, sẽ có khoảng thời gian không có Pod sẵn sàng nhận request. Vì vậy, đội vận hành cần chủ động lập cửa sổ bảo trì, chuẩn bị các bước chuyển đổi và thông báo rõ ảnh hưởng tới người dùng.

Bài học này thuộc chương **Triển khai Recreate** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Nội dung hướng dẫn cách ước lượng downtime, chọn thời điểm bảo trì, chuẩn bị ứng dụng và dữ liệu, điều phối các nhóm liên quan, truyền đạt thông tin trước/trong/sau thay đổi và quyết định rollback khi phát hành không đạt yêu cầu.

## 1. Vì sao Recreate cần cửa sổ bảo trì?

Với Deployment dùng chiến lược `Recreate`, Kubernetes dừng các Pod thuộc ReplicaSet cũ trước khi tạo Pod cho phiên bản mới. Cách này tránh để hai phiên bản của cùng Deployment chạy đồng thời trong quá trình thay thế. Điều đó có ích khi ứng dụng không hỗ trợ chạy song song hai phiên bản, nhưng tạo ra một khoảng trống phục vụ.

```text
Trước phát hành          Trong lúc thay thế            Sau phát hành

Service                  Service                       Service
   |                        |                              |
   v                        v                              v
Pod v1  Pod v1           Không có endpoint             Pod v2  Pod v2
Ready   Ready            sẵn sàng (có thể có           Ready   Ready
                         khoảng downtime)
```

Ví dụ, một API có ba Pod `v1`. Khi cập nhật Deployment sang `v2`, controller thu hồi nhóm Pod cũ rồi mới tạo nhóm Pod mới. Trong thời gian Pod mới chưa khởi động và chưa vượt qua readiness probe, Service không có backend sẵn sàng từ Deployment đó. Request gửi tới dịch vụ có thể timeout hoặc nhận lỗi tùy gateway, load balancer và chính sách xử lý kết nối.

Recreate không nhất thiết làm toàn bộ sản phẩm ngừng hoạt động nếu hệ thống còn một cụm độc lập, bản sao ở vùng khác hoặc đường phục vụ thay thế. Tuy nhiên, đội triển khai phải chứng minh đường dự phòng đó hoạt động và có đủ năng lực. Không nên giả định rằng nhiều replica trong cùng một Deployment sẽ tự duy trì khả năng phục vụ trong lúc Recreate.

## 2. Phân biệt thời gian bảo trì và downtime thực tế

**Cửa sổ bảo trì** là khoảng thời gian đã thông báo và dành riêng để thực hiện thay đổi. **Downtime thực tế** là khoảng thời gian một chức năng hoặc dịch vụ không đáp ứng tiêu chí phục vụ đã thống nhất. Hai khoảng thời gian này không giống nhau.

Ví dụ, nhóm có thể đặt cửa sổ bảo trì 45 phút, nhưng downtime của API chỉ kéo dài 7 phút. Phần còn lại được dùng để kiểm tra trước, chờ tác vụ hoàn tất, xác minh sau triển khai và quyết định mở lại lưu lượng. Cũng có thể downtime vượt cửa sổ dự kiến nếu image không tải được, migration kéo dài hoặc health check không đạt.

Khi lập kế hoạch, hãy xác định riêng các mốc sau:

| Mốc | Ý nghĩa | Bằng chứng nên ghi |
| --- | --- | --- |
| Bắt đầu bảo trì | Thời điểm thông báo trạng thái bảo trì hoặc hạn chế chức năng | Timestamp từ status page, gateway hoặc công cụ vận hành |
| Ngừng nhận thao tác mới | Hệ thống bắt đầu từ chối hoặc tạm dừng request/tác vụ mới | Kết quả kiểm tra tại ingress/API và hàng đợi |
| Bắt đầu dừng bản cũ | Pod cũ nhận yêu cầu kết thúc | Event Kubernetes, log lifecycle, timestamp |
| Bản mới sẵn sàng | Pod mới vượt qua startup/readiness và có endpoint | Pod condition, EndpointSlice, probe và log ứng dụng |
| Mở lại lưu lượng | Gateway hoặc cơ chế điều phối cho phép người dùng truy cập | Route/configuration và request thử nghiệm |
| Kết thúc bảo trì | Các luồng nghiệp vụ đã được xác minh | Smoke test, metric và xác nhận của người phụ trách |

Đừng chỉ đo thời gian từ lúc chạy lệnh `kubectl apply` tới khi Deployment báo hoàn tất. Người dùng có thể đã bị ảnh hưởng trước thời điểm đó hoặc vẫn chưa truy cập được sau khi Kubernetes báo rollout thành công.

## 3. Ước lượng thời lượng cửa sổ bảo trì

Ước lượng phải bao gồm toàn bộ quy trình, kể cả các bước phụ thuộc và thời gian xác minh. Một mô hình đơn giản để lập kế hoạch là:

\[
T_{window} = T_{prepare} + T_{drain} + T_{replace} + T_{validate} + T_{buffer}
\]

Trong đó:

- `T_prepare`: kiểm tra điều kiện, thông báo bảo trì, dừng nhận tác vụ mới và hoàn tất các thao tác chuẩn bị.
- `T_drain`: chờ request đang chạy, kết nối dài và tác vụ nền hoàn tất hoặc được chuyển sang trạng thái an toàn.
- `T_replace`: dừng Pod cũ, kéo image, khởi động Pod mới, nạp cấu hình và khởi tạo ứng dụng.
- `T_validate`: kiểm tra sức khỏe, endpoint, luồng nghiệp vụ, dữ liệu và các phụ thuộc.
- `T_buffer`: phần dự phòng cho biến động mạng, tải image, thời gian khởi động và xử lý lỗi nhỏ.

Ví dụ giả định cho một dịch vụ nội bộ:

| Công đoạn | Ước lượng |
| --- | ---: |
| Chuẩn bị và chặn thao tác mới | 4 phút |
| Drain request và job đang chạy | 5 phút |
| Thay thế Pod, khởi động ứng dụng | 8 phút |
| Kiểm tra kỹ thuật và nghiệp vụ | 7 phút |
| Dự phòng | 11 phút |
| **Tổng cửa sổ dự kiến** | **35 phút** |

Các con số trên chỉ minh họa cách tính. Hãy dùng dữ liệu từ những lần triển khai trước, thử nghiệm trên môi trường tương tự và đo thời gian khởi động thực tế. Nếu chưa có số liệu, cần ghi rõ mức độ không chắc chắn và tăng phần dự phòng.

### Các yếu tố làm thời gian kéo dài

- Image lớn, registry chậm, node chưa có image cache hoặc cần tải image từ xa.
- Pod phải chờ volume attach/mount, DNS, secret manager hoặc dịch vụ phụ thuộc.
- Ứng dụng chạy migration, warm cache, tải model hoặc thực hiện tác vụ khởi tạo lâu.
- `startupProbe` hoặc `readinessProbe` cần nhiều lần kiểm tra trước khi Pod được đánh dấu Ready.
- Request dài, WebSocket, gRPC stream hoặc worker cần hoàn tất tác vụ trước khi thoát.
- Database có lock, migration chờ transaction hoặc backup/restore kéo dài.
- Quota, CPU, RAM, IP hoặc node không đủ để khởi động nhóm Pod mới.

Để ước lượng đáng tin cậy, nên ghi lại thời gian của từng mốc qua một số lần diễn tập. Dùng giá trị bảo thủ phù hợp với mức độ quan trọng của dịch vụ, thay vì lấy lần triển khai nhanh nhất làm cam kết.

## 4. Chọn thời điểm và phạm vi bảo trì

Thời điểm tốt là lúc mức sử dụng thấp và những người phụ thuộc vào dịch vụ có thể chấp nhận gián đoạn. “Ban đêm” không phải lúc nào cũng ít rủi ro: hệ thống báo cáo, batch, đối soát, đồng bộ hoặc backup có thể chạy vào thời gian đó.

Trước khi chọn lịch, kiểm tra:

1. **Mẫu lưu lượng:** giờ cao điểm, ngày trong tuần, mùa vụ, chiến dịch và các đợt tăng tải đã biết.
2. **Tác vụ định kỳ:** backup, batch, đối soát, đồng bộ dữ liệu, cron job và lịch xử lý queue.
3. **Phụ thuộc nội bộ:** dịch vụ nào gọi API, nhóm nào cần dữ liệu hoặc dashboard trong thời gian bảo trì.
4. **Phụ thuộc bên ngoài:** đối tác, webhook, nhà cung cấp thanh toán, hệ thống xác thực hoặc tích hợp khách hàng.
5. **Khả năng hỗ trợ:** người trực kỹ thuật, chủ dịch vụ, DBA, bảo mật và người có quyền quyết định rollback có sẵn trong toàn bộ cửa sổ hay không.
6. **Lịch thay đổi khác:** tránh ghép nhiều thay đổi độc lập vào cùng cửa sổ khiến khó xác định nguyên nhân nếu có lỗi.

Phạm vi thông báo phải cụ thể. Nếu chỉ chức năng tạo đơn bị ảnh hưởng, hãy nói rõ chức năng xem danh mục hoặc đăng nhập có tiếp tục hoạt động hay không sau khi đã xác minh. Nếu không thể tách phạm vi ảnh hưởng, thông báo toàn bộ dịch vụ có thể không khả dụng.

### Xác định người và hệ thống bị ảnh hưởng

Lập danh sách các bên phụ thuộc theo đường đi của request:

```text
Người dùng / ứng dụng khách
          |
          v
DNS / CDN / Load Balancer / API Gateway
          |
          v
      Service / Ingress
          |
          v
    Deployment Recreate
          |
          +------> Database
          +------> Cache
          +------> Queue / Worker
          +------> Dịch vụ đối tác
```

Với mỗi bên, ghi nhận hành vi khi endpoint không khả dụng: hiển thị thông báo, retry, xếp hàng, từ chối request hay yêu cầu người vận hành can thiệp. Việc này giúp tránh thông báo thiếu cho một tích hợp máy-máy dù giao diện người dùng đã hiển thị trang bảo trì.

## 5. Chuẩn bị ứng dụng và Kubernetes trước giờ bảo trì

Trước khi dừng phiên bản cũ, xác nhận bản mới có thể khởi động trong điều kiện production. Một số kiểm tra quan trọng gồm:

- Image tồn tại trong registry, đúng digest, có thể tải bằng quyền của ServiceAccount/node và tương thích kiến trúc node.
- ConfigMap, Secret, biến môi trường, certificate và quyền truy cập đã được chuẩn bị.
- Resource requests/limits, storage, quota và node capacity đủ cho Pod mới.
- Readiness probe chỉ báo thành công khi ứng dụng thực sự nhận và xử lý được request cần thiết.
- Startup probe phù hợp với thời gian khởi tạo; liveness probe không khởi động lại ứng dụng chỉ vì phụ thuộc bên ngoài tạm thời bị chậm.
- Migration đã được xem xét, có phương án bảo vệ dữ liệu và không phụ thuộc vào việc hai phiên bản phải chạy song song nếu ứng dụng không hỗ trợ điều đó.
- Có image, manifest và cấu hình phiên bản trước để triển khai lại khi cần.

Ví dụ cấu hình rút gọn cho Deployment Recreate:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

Đây là ví dụ minh họa; thay image digest, namespace, port và probe theo ứng dụng thật. `terminationGracePeriodSeconds` cho process thời gian thoát có kiểm soát. Nó không loại bỏ downtime của Recreate và có thể làm cửa sổ dài hơn nếu ứng dụng chờ request hoặc tác vụ hoàn tất.

### Drain request và tác vụ nền

Khi bắt đầu bảo trì, cần có quy trình ngừng nhận công việc mới trước khi dừng Pod:

- Tạm dừng lịch tạo job mới hoặc chuyển worker sang chế độ không nhận thêm message nếu nghiệp vụ cho phép.
- Chờ request đang xử lý hoàn tất trong giới hạn timeout đã định.
- Với WebSocket/gRPC stream, thông báo đóng kết nối hoặc cho client thời gian reconnect.
- Đảm bảo tác vụ có thể retry an toàn; thao tác ghi quan trọng cần idempotency key hoặc cơ chế chống xử lý lặp.
- Ghi nhận message còn trong queue, job đang chạy và job bị retry để kiểm tra sau khi mở lại dịch vụ.

`preStop` hook và graceful shutdown có thể hỗ trợ drain, nhưng hành vi cụ thể phụ thuộc ứng dụng, ingress/controller và cách nền tảng gửi tín hiệu kết thúc. Phải thử nghiệm luồng này trước cửa sổ production. Không dựa vào một khoảng `sleep` cố định như bằng chứng rằng mọi kết nối đã hoàn tất.

## 6. Bảo vệ dữ liệu và phụ thuộc trong thời gian ngừng dịch vụ

Recreate giảm thời gian hai phiên bản cùng hoạt động trong một Deployment, nhưng không tự làm cho thay đổi dữ liệu an toàn. Migration có thể đã hoàn tất trước khi Pod mới Ready; nếu rollback về ứng dụng cũ, phiên bản cũ vẫn phải đọc được schema và dữ liệu hiện tại.

Trước cửa sổ bảo trì:

- Xác nhận backup gần nhất, thời điểm, phạm vi và khả năng truy cập bản backup.
- Nếu migration thay đổi schema, phân loại thay đổi tương thích ngược hay phá hủy; xác định cách rollback hoặc roll forward.
- Kiểm tra transaction đang mở, lock, job ghi dữ liệu và queue có thể tiếp tục phát sinh message.
- Xác định cách xử lý request đến trong thời gian bảo trì: từ chối rõ ràng, lưu tạm an toàn hay cho client retry.
- Có kế hoạch đối soát các thao tác ở ranh giới thời điểm dừng/mở dịch vụ.

Không mặc định restore database là phương án rollback đầu tiên. Restore có thể làm mất giao dịch hợp lệ phát sinh sau điểm backup. Nếu mã mới lỗi nhưng schema vẫn tương thích, rollback ứng dụng thường là lựa chọn ít ảnh hưởng hơn. Nếu dữ liệu đã bị biến đổi không thể đảo ngược, cần cân nhắc roll forward hoặc phục hồi dữ liệu có kiểm soát.

## 7. Truyền đạt kế hoạch bảo trì

Thông báo tốt giúp người dùng biết dịch vụ nào bị ảnh hưởng, vào lúc nào, họ cần làm gì và sẽ nhận cập nhật ở đâu. Nội dung cần ngắn gọn nhưng đủ cụ thể để người nhận hành động.

### Nội dung tối thiểu của thông báo

| Thành phần | Cần nêu | Ví dụ |
| --- | --- | --- |
| Dịch vụ/phạm vi | Tên sản phẩm, chức năng hoặc API bị ảnh hưởng | Cổng thanh toán và API tạo giao dịch |
| Thời gian | Ngày, giờ bắt đầu/kết thúc dự kiến và múi giờ | 22:00–22:35, giờ Việt Nam (UTC+7) |
| Ảnh hưởng | Không truy cập được, chỉ đọc, chậm hoặc một phần chức năng bị tắt | Không thể tạo giao dịch mới; lịch sử giao dịch vẫn xem được nếu đã kiểm chứng |
| Hành động của người dùng | Việc cần hoàn tất trước bảo trì và điều cần tránh trong thời gian đó | Lưu lại thao tác đang làm; không gửi lặp yêu cầu thanh toán |
| Trạng thái cập nhật | Status page, kênh hỗ trợ hoặc đầu mối liên hệ | Theo dõi trang trạng thái dịch vụ |
| Kế hoạch khi kéo dài | Cách thông báo nếu vượt thời gian dự kiến | Cập nhật trạng thái và thời gian ước lượng mới |

Luôn ghi rõ múi giờ, nhất là khi người dùng hoặc nhóm vận hành ở nhiều quốc gia. Dùng ngày tháng không gây nhầm lẫn và tránh những cụm mơ hồ như “tối nay” nếu thông báo có thể được đọc ở múi giờ khác.

### Lịch thông báo theo giai đoạn

1. **Trước bảo trì:** Gửi thông báo đủ sớm theo mức độ ảnh hưởng và thỏa thuận dịch vụ. Nhắc lại gần thời điểm bắt đầu nếu người dùng cần chuẩn bị.
2. **Khi bắt đầu:** Cập nhật trạng thái đang bảo trì, ghi thời điểm thực tế và xác nhận phạm vi ảnh hưởng.
3. **Trong thời gian bảo trì:** Cập nhật khi có thay đổi đáng kể, khi tiến độ chậm hoặc khi quyết định rollback. Không gửi thông báo lặp lại nếu không có thông tin mới.
4. **Khi hoàn tất:** Xác nhận dịch vụ đã mở lại, nêu chức năng đã được kiểm tra và hướng dẫn báo lỗi nếu người dùng còn gặp vấn đề.
5. **Sau sự cố kéo dài:** Khi cần, gửi báo cáo sau sự cố với thời gian ảnh hưởng, tác động và hành động khắc phục theo chính sách truyền thông của tổ chức.

Kênh có thể gồm email, thông báo trong ứng dụng, status page, kênh hỗ trợ và thông báo trực tiếp tới nhóm tích hợp. Chọn kênh theo đối tượng nhận; một thông báo trên status page có thể không đủ nếu khách hàng cần nhận email hoặc đối tác cần được báo trực tiếp.

### Mẫu thông báo trước bảo trì

```text
Tiêu đề: Lịch bảo trì [Tên dịch vụ] — [Ngày]

Chúng tôi sẽ thực hiện bảo trì [Tên dịch vụ] vào:
- Thời gian: [Giờ bắt đầu] đến [Giờ kết thúc dự kiến], [Múi giờ]
- Phạm vi: [Chức năng/API bị ảnh hưởng]
- Ảnh hưởng dự kiến: [Không khả dụng / chỉ đọc / gián đoạn một phần]

Bạn nên [hành động cần thực hiện trước bảo trì]. Trong thời gian trên,
vui lòng [hướng dẫn tránh thao tác lặp hoặc cách xử lý phù hợp].

Chúng tôi sẽ cập nhật tiến độ tại [kênh trạng thái]. Nếu thời gian bảo trì
thay đổi, chúng tôi sẽ thông báo tại kênh này.

Liên hệ hỗ trợ: [Kênh hoặc đầu mối hỗ trợ]
```

### Mẫu cập nhật khi bảo trì kéo dài

```text
Cập nhật [Tên dịch vụ] — [Thời điểm cập nhật, múi giờ]

Quá trình bảo trì đang kéo dài hơn dự kiến do [mô tả ngắn, có thể chia sẻ].
Dịch vụ hiện [trạng thái/phạm vi ảnh hưởng].

Thời gian cập nhật tiếp theo: [Mốc giờ].
Theo dõi: [Kênh trạng thái]
```

### Mẫu thông báo hoàn tất

```text
[Tên dịch vụ] đã hoạt động trở lại từ [Thời điểm, múi giờ].

Chúng tôi đã kiểm tra [các chức năng chính đã xác minh]. Nếu bạn vẫn gặp
lỗi, vui lòng thử lại theo hướng dẫn [nếu có] hoặc liên hệ [kênh hỗ trợ],
kèm thời điểm và mã yêu cầu nếu có.

Cảm ơn bạn đã thông cảm trong thời gian bảo trì.
```

Không khẳng định mọi chức năng đã hoạt động nếu nhóm mới chỉ kiểm tra endpoint hoặc trang chủ. Nội dung thông báo hoàn tất phải dựa trên kết quả smoke test và phạm vi đã xác minh.

## 8. Điều phối trong cửa sổ bảo trì

Một người điều phối nên giữ vai trò đầu mối cập nhật trạng thái và ra quyết định theo tiêu chí đã thống nhất. Các vai trò có thể gồm:

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident/change lead | Xác nhận bắt đầu, theo dõi timeline, quyết định tiếp tục hay rollback theo ngưỡng đã duyệt |
| Người triển khai | Thực hiện thay đổi Kubernetes, theo dõi Pod, event và endpoint |
| Chủ ứng dụng | Kiểm tra log, health check và luồng nghiệp vụ |
| DBA/data owner | Theo dõi migration, backup, tính toàn vẹn và khả năng tương thích dữ liệu |
| Người truyền thông | Cập nhật status page, thông báo khách hàng và nhóm phụ thuộc |
| Người xác nhận nghiệp vụ | Chạy các kịch bản thực tế và xác nhận dịch vụ có thể mở lại |

Với nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng cần phân biệt rõ ai có quyền dừng thay đổi và ai xác nhận kết quả nghiệp vụ. Không nên để người triển khai tự suy đoán rằng dịch vụ đã sẵn sàng chỉ dựa vào trạng thái Pod.

### Checklist trước khi bắt đầu

- [ ] Đúng phiên bản image, manifest, cấu hình và namespace đã được duyệt.
- [ ] Có backup hoặc điểm phục hồi theo yêu cầu; đã kiểm tra trạng thái và quyền truy cập.
- [ ] Các phụ thuộc và nhóm bị ảnh hưởng đã nhận thông báo.
- [ ] Có người trực kỹ thuật, chủ dịch vụ và người quyết định rollback.
- [ ] Metric, log, trace và dashboard cần thiết đang hoạt động.
- [ ] Có tiêu chí bắt đầu, tiêu chí dừng, giới hạn thời gian và phương án rollback.
- [ ] Đã xác định cách drain request, job nền và xử lý retry.

### Checklist khi triển khai

- [ ] Ghi timestamp bắt đầu và cập nhật trạng thái bảo trì.
- [ ] Ngừng nhận thao tác mới theo kế hoạch; theo dõi request và job còn hoạt động.
- [ ] Thực hiện thay đổi Recreate và theo dõi trạng thái Pod/Deployment.
- [ ] Kiểm tra image, cấu hình, volume mount, probe, event và log khởi động.
- [ ] Xác nhận EndpointSlice/Service có backend Ready.
- [ ] Chạy smoke test từ đường truy cập tương tự người dùng.
- [ ] Kiểm tra dữ liệu, queue, worker và các tích hợp quan trọng.
- [ ] Chỉ mở lại lưu lượng sau khi người phụ trách xác nhận các tiêu chí đạt.

### Checklist sau khi mở dịch vụ

- [ ] Theo dõi error rate, timeout, latency, restart và tài nguyên trong khoảng quan sát đã định.
- [ ] Kiểm tra request thực và các giao dịch nghiệp vụ đại diện.
- [ ] Đối soát job, message và thao tác bị trì hoãn trong cửa sổ bảo trì.
- [ ] Gửi thông báo hoàn tất dựa trên kết quả đã xác minh.
- [ ] Lưu timeline, thời gian downtime thực tế, sai lệch so với ước lượng và bài học cải thiện.

## 9. Đặt tiêu chí dừng và phương án rollback

Trước bảo trì, nhóm phải thống nhất khi nào tiếp tục, khi nào tạm dừng và khi nào quay lại phiên bản trước. Ví dụ, các điều kiện dừng có thể là:

- Pod mới không đạt Ready trong thời hạn đã định.
- Ứng dụng không thể kết nối database, cache hoặc dịch vụ xác thực thiết yếu.
- Smoke test nghiệp vụ thất bại hoặc dữ liệu không nhất quán.
- Error rate, timeout hoặc latency vượt ngưỡng đã duyệt.
- Không còn đủ thời gian để hoàn thành kiểm tra trong cửa sổ và việc tiếp tục làm tăng rủi ro.

Rollback ứng dụng bằng revision trước có thể thực hiện bằng:

```bash
kubectl rollout history deployment/checkout-api -n checkout
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout status deployment/checkout-api -n checkout
```

Với Recreate, rollback cũng phải dừng nhóm Pod hiện tại trước khi tạo nhóm Pod của revision cũ, vì vậy có thể phát sinh thêm một khoảng downtime. Hãy tính khoảng thời gian này vào kế hoạch dự phòng. Lệnh `rollout undo` không khôi phục database, queue, file hoặc giao dịch đã thay đổi.

Nếu rollback không an toàn do schema đã thay đổi, nhóm cần cân nhắc roll forward, sửa cấu hình hoặc phục hồi dữ liệu có kiểm soát. Quyết định phải dựa trên tương thích dữ liệu và hậu quả đối với giao dịch phát sinh trong thời gian bảo trì.

Khi cửa sổ sắp hết mà dịch vụ chưa đạt tiêu chí, người điều phối cần thông báo tình trạng và thời gian cập nhật tiếp theo. Không mở lại traffic chỉ để đáp ứng giờ kết thúc đã thông báo nếu kiểm tra an toàn chưa đạt.

## 10. Thực hành: lập kế hoạch một lần triển khai Recreate

**Bối cảnh:** Nhóm vận hành chuẩn bị cập nhật `checkout-api` từ `v1` lên `v2`. API tạo đơn cần ngừng nhận request trong thời gian thay thế. Nhóm đã chọn Recreate vì hai phiên bản không thể cùng chạy an toàn với một thành phần phụ thuộc. Môi trường thực hành có Kubernetes Deployment, Service, database, dashboard và một kênh status page giả lập.

### Phần A — Xác định ảnh hưởng

1. Vẽ đường đi request từ client tới Service và các phụ thuộc.
2. Liệt kê chức năng bị ảnh hưởng, chức năng có thể tiếp tục và nhóm tích hợp cần nhận thông báo.
3. Kiểm tra lịch traffic, batch job, backup và các sự kiện nghiệp vụ trong ngày dự kiến.
4. Xác định cách từ chối request mới, drain request đang chạy và xử lý client retry.

### Phần B — Ước lượng cửa sổ

1. Thực hiện diễn tập trên môi trường tương tự production và ghi thời gian dừng Pod cũ.
2. Đo thời gian tải image, khởi động ứng dụng, readiness và smoke test.
3. Ước lượng thời gian drain, xác minh dữ liệu và phần dự phòng.
4. Tính tổng cửa sổ, chọn múi giờ và ghi rõ mức độ bất định.

### Phần C — Soạn thông báo

Soạn thông báo trước bảo trì với dịch vụ, phạm vi, thời gian, múi giờ, ảnh hưởng và hành động người dùng cần thực hiện. Chuẩn bị sẵn nội dung cập nhật khi kéo dài và thông báo hoàn tất. Nhờ một người khác kiểm tra xem người nhận có hiểu đúng chức năng nào bị gián đoạn hay không.

### Phần D — Diễn tập triển khai và quyết định

1. Ghi baseline về request rate, lỗi, latency, Pod, endpoint và kết quả tạo đơn.
2. Đăng trạng thái bảo trì, ngừng nhận request mới và drain các thao tác đang chạy.
3. Cập nhật Deployment sang Recreate; ghi lại timestamp khi Pod cũ kết thúc, Pod mới Ready và Service có endpoint.
4. Chạy smoke test và đối soát dữ liệu, queue, worker.
5. Nếu tiêu chí đạt, mở traffic và quan sát sau phát hành. Nếu tiêu chí không đạt, thực hành rollback trong môi trường thử nghiệm và đo thời gian phục hồi.
6. Gửi thông báo hoàn tất hoặc thông báo kéo dài theo tình huống.

### Phiếu ghi kết quả

| Nội dung | Kết quả cần ghi |
| --- | --- |
| Cửa sổ đã thông báo | Bắt đầu, kết thúc dự kiến, múi giờ |
| Timeline thực tế | Bắt đầu bảo trì, dừng nhận request, Pod cũ kết thúc, Pod mới Ready, mở traffic |
| Downtime thực tế | Khoảng thời gian và chức năng thực sự không khả dụng |
| Kiểm tra kỹ thuật | Pod, probe, endpoint, log và metric |
| Kiểm tra nghiệp vụ | Request đại diện, giao dịch, dữ liệu và queue |
| Truyền thông | Các thông báo đã gửi và thời điểm cập nhật |
| Rollback | Có/không; thời gian và kết quả xác minh |
| Sai lệch | Chênh lệch giữa kế hoạch và thực tế, nguyên nhân và hành động cải thiện |

## 11. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích vì sao Recreate tạo khoảng trống phục vụ và vì sao nhiều replica trong cùng Deployment không loại bỏ khoảng downtime đó.
2. Phân biệt cửa sổ bảo trì với downtime thực tế, đồng thời ghi được các mốc đo có thể kiểm chứng.
3. Ước lượng thời lượng dựa trên drain, thay thế Pod, readiness, xác minh và phần dự phòng.
4. Xác định người dùng, API client, tác vụ nền và hệ thống phụ thuộc bị ảnh hưởng.
5. Chuẩn bị backup, tương thích dữ liệu, artifact phiên bản cũ và điều kiện rollback.
6. Soạn được thông báo trước/trong/sau bảo trì với thời gian, múi giờ, phạm vi và hành động cụ thể.
7. Thực hành triển khai hoặc rollback trong môi trường thử nghiệm, ghi downtime thực tế và xác minh các luồng nghiệp vụ.

Một cửa sổ bảo trì tốt giúp người dùng chuẩn bị, giúp đội vận hành kiểm soát thay đổi và tạo đủ thời gian để xác minh trước khi mở lại dịch vụ. Với Recreate, thông báo trung thực và kế hoạch phục hồi là một phần của thiết kế triển khai, bởi khoảng downtime là hệ quả cần quản lý ngay từ đầu.
