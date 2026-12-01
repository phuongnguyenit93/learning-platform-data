# Đánh giá khả năng chạy đồng thời nhiều phiên bản

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, khả năng chạy đồng thời nhiều phiên bản là một tiêu chí quan trọng khi chọn chiến lược triển khai. Tiêu chí này cho biết hệ thống có thể duy trì phiên bản đang phục vụ trong lúc đưa phiên bản mới vào hay không, có thể phân phối lưu lượng giữa chúng ở mức nào, và các phiên bản có cùng hoạt động an toàn trên dữ liệu cùng những dịch vụ phụ thuộc hay không.

Đây là điểm khác biệt cốt lõi giữa Recreate, Rolling Update, Blue-Green và Canary. Một chiến lược có thể giảm downtime nhưng vẫn tạo rủi ro nếu hai phiên bản không tương thích dữ liệu. Ngược lại, giữ được hai phiên bản cùng chạy chưa đủ để gọi là Canary: muốn giới hạn mức ảnh hưởng, hệ thống còn phải điều khiển được tỷ lệ lưu lượng và quan sát được kết quả của phiên bản mới.

Sau bài học, người học có thể xác định thời gian và phạm vi cùng tồn tại của các phiên bản, đọc cấu hình rollout trên Kubernetes, đánh giá mức tiêu thụ tài nguyên, kiểm tra tương thích dữ liệu và chọn cách chuyển lưu lượng hoặc rollback phù hợp.

## 1. “Chạy đồng thời nhiều phiên bản” có nghĩa gì?

Hai phiên bản được xem là chạy đồng thời khi tiến trình của phiên bản cũ và phiên bản mới cùng tồn tại trong một khoảng thời gian có ý nghĩa trong môi trường triển khai. Ví dụ, một số Pod chạy `v1` trong khi các Pod khác đã chạy `v2`. Với Blue-Green, hai môi trường đầy đủ có thể cùng hoạt động. Với Canary, phiên bản mới chạy cạnh phiên bản ổn định và chỉ nhận một phần lưu lượng.

Khi đánh giá khả năng này, cần tách bốn câu hỏi:

1. **Cùng tồn tại ở tầng chạy:** Hai phiên bản có thể cùng khởi động, nhận tài nguyên và hoạt động trong cluster hoặc trên cloud không?
2. **Cùng tồn tại ở tầng lưu lượng:** Bộ định tuyến có thể gửi request đến cả hai phiên bản không? Có kiểm soát được tỷ lệ hay chỉ phân phối theo số endpoint sẵn sàng?
3. **Cùng tồn tại ở tầng dữ liệu và hợp đồng:** Hai phiên bản có thể đọc, ghi cùng database, gọi cùng API hoặc xử lý cùng message mà không làm sai dữ liệu không?
4. **Cùng tồn tại trong quy trình vận hành:** Đội vận hành có thể theo dõi sức khỏe từng phiên bản, dừng rollout và quay lại phiên bản cũ trong khi hệ thống vẫn phục vụ không?

Một đợt triển khai chỉ thực sự an toàn khi cả bốn khía cạnh được xem xét. Chẳng hạn, hai phiên bản có thể chạy đồng thời về mặt Pod nhưng không tương thích schema; khi đó rollback ứng dụng có thể thất bại dù image cũ vẫn còn.

## 2. So sánh bốn chiến lược theo khả năng cùng tồn tại

| Chiến lược | Hai phiên bản cùng chạy? | Cách chuyển lưu lượng | Tài nguyên bổ sung thường gặp | Downtime | Rủi ro phát hành thường gặp |
|---|---|---|---|---|---|
| Recreate | Không trong giai đoạn thay thế của cùng workload: phiên bản cũ dừng trước khi phiên bản mới được tạo | Chuyển sang phiên bản mới sau khi workload mới sẵn sàng | Thấp hơn vì không cần duy trì hai nhóm Pod cùng lúc | Có khoảng gián đoạn | **Cao nếu yêu cầu liên tục:** toàn workload bị ảnh hưởng khi thay thế; rollback cần khởi động lại phiên bản cũ |
| Rolling Update | Có trong giai đoạn rollout nếu cấu hình và số replica tạo ra phần giao nhau | Service hoặc load balancer gửi request đến các endpoint sẵn sàng của cả hai phiên bản | Tăng theo `maxSurge` và số Pod mới cần chạy song song | Thường tránh được downtime nếu luôn có đủ endpoint khỏe | **Trung bình:** lỗi của phiên bản mới ảnh hưởng các request được gửi đến Pod mới; cần tương thích dữ liệu trong giai đoạn giao nhau |
| Blue-Green | Có; hai môi trường xanh và lam được giữ đồng thời | Chuyển Service, ingress, load balancer hoặc route từ môi trường cũ sang môi trường mới | Cao, thường cần gần hai bộ năng lực phục vụ trong thời gian giữ cả hai môi trường | Có thể chuyển nhanh, ít gián đoạn nếu route và môi trường mới sẵn sàng | **Trung bình:** có thể rollback nhanh, nhưng chuyển toàn bộ lưu lượng tạo phạm vi ảnh hưởng lớn nếu lỗi chưa được phát hiện |
| Canary | Có; phiên bản ổn định và phiên bản thử nghiệm cùng chạy | Chia lưu lượng theo tỷ lệ, tăng dần phần dành cho phiên bản mới | Thường thấp đến trung bình, tùy số Pod canary và thời gian giữ song song | Thường không cần downtime nếu phiên bản ổn định tiếp tục phục vụ | **Thấp hơn về phạm vi ảnh hưởng ban đầu:** chỉ một phần lưu lượng tiếp xúc với phiên bản mới; độ phức tạp vận hành và yêu cầu quan sát cao |

Bảng trên mô tả đặc tính thường gặp. Nhãn rủi ro chủ yếu nói về phạm vi ảnh hưởng khi bản phát hành có lỗi; rủi ro tổng thể còn phụ thuộc mức tương thích dữ liệu, chất lượng kiểm thử và khả năng rollback. Downtime và chi phí thực tế còn phụ thuộc số replica, cấu hình rollout, thời gian khởi động, cơ chế định tuyến, giới hạn tài nguyên, loại workload và cách quản lý dữ liệu.

## 3. Khả năng cùng tồn tại của từng chiến lược

### 3.1. Recreate: thay thế tuần tự, không duy trì phiên bản cũ

Recreate dừng các instance của phiên bản hiện tại trước, sau đó mới tạo instance của phiên bản mới. Trong một Kubernetes Deployment, có thể khai báo:

```yaml
spec:
  strategy:
    type: Recreate
```

Với cùng một Deployment, controller chờ các Pod cũ bị kết thúc trước khi tạo Pod mới. Vì vậy, hai phiên bản không có khoảng thời gian cùng phục vụ theo cách mà Rolling Update, Blue-Green hoặc Canary hỗ trợ. Service có thể tạm thời không còn endpoint sẵn sàng, dẫn đến downtime.

Recreate phù hợp khi ứng dụng không thể chạy đồng thời hai phiên bản, khi cần bảo đảm chỉ một phiên bản giữ quyền ghi vào tài nguyên dùng chung, hoặc khi downtime trong cửa sổ bảo trì đã được chấp nhận. Chiến lược này cũng có thể giảm nhu cầu tài nguyên đỉnh vì không phải giữ hai nhóm Pod cùng lúc.

Đổi lại, rollback cần tạo lại phiên bản cũ sau khi phiên bản mới đã bị dừng. Thời gian khôi phục phụ thuộc tốc độ khởi động, tải image, kiểm tra sức khỏe và khả năng tương thích của dữ liệu sau khi nâng cấp. Nếu phiên bản mới đã thực hiện migration phá hủy hoặc ghi dữ liệu theo định dạng cũ không đọc được, quay lại image cũ chưa chắc khôi phục được dịch vụ.

### 3.2. Rolling Update: cùng tồn tại trong một khoảng chuyển tiếp

Rolling Update thay Pod cũ bằng Pod mới theo từng phần. Trong lúc rollout, một số Pod `v1` có thể tiếp tục nhận request trong khi Pod `v2` đã sẵn sàng. Khả năng cùng tồn tại phụ thuộc vào số replica và hai tham số chính:

- `maxSurge`: số Pod có thể vượt quá số replica mong muốn trong quá trình cập nhật.
- `maxUnavailable`: số Pod tối đa được phép không khả dụng trong quá trình cập nhật.

Ví dụ với sáu replica:

```yaml
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
```

Trong cấu hình này, rollout có thể tạo tối đa hai Pod vượt số replica mong muốn và cho phép tối đa một Pod không khả dụng theo giới hạn rollout. Khi Pod mới vượt qua readiness probe, nó có thể được đưa vào endpoint phục vụ; controller tiếp tục giảm dần số Pod cũ. Vì vậy, hai phiên bản thường cùng tồn tại trong thời gian chuyển tiếp.

Service Kubernetes thông thường phân phối request đến các endpoint sẵn sàng. Nếu endpoint của `v1` và `v2` cùng nằm sau một Service, cả hai phiên bản có thể nhận request. Tỷ lệ request thực tế không được bảo đảm là một tỷ lệ phần trăm cố định: nó chịu ảnh hưởng của số endpoint, kết nối, session affinity, thời lượng request và hành vi của client. Rolling Update tự nó không phải cơ chế Canary có định tuyến theo trọng số.

Rolling Update thường là lựa chọn cân bằng giữa downtime và tài nguyên. Nó phù hợp khi ứng dụng hỗ trợ tương thích ngược trong thời gian chuyển tiếp và cluster có đủ headroom để chạy thêm Pod. Nếu đặt `maxSurge` bằng 0, controller phải giải phóng chỗ trước khi tạo Pod mới; hai phiên bản vẫn có thể giao nhau tùy `maxUnavailable` và tiến trình rollout, nhưng mức song song bị giới hạn. Cấu hình cực đoan cho phép toàn bộ Pod cũ ngừng trước khi Pod mới sẵn sàng có thể tạo gián đoạn đáng kể.

Để rollout ổn định, nên kết hợp readiness probe để chỉ đưa Pod khỏe vào Service, `minReadySeconds` để yêu cầu Pod duy trì trạng thái Ready đủ lâu trước khi tính là tiến triển ổn định, và theo dõi tiến trình rollout. Liveness probe chỉ nên kiểm tra tiến trình có cần khởi động lại hay không; không dùng nó thay cho readiness để điều khiển nhận lưu lượng.

### 3.3. Blue-Green: giữ hai môi trường hoàn chỉnh

Blue-Green duy trì hai môi trường có khả năng chạy ứng dụng: môi trường đang phục vụ (ví dụ Blue) và môi trường mới (Green). Phiên bản mới được triển khai, kiểm tra sức khỏe và kiểm thử trên Green trong khi Blue tiếp tục nhận toàn bộ lưu lượng sản xuất. Khi Green đạt điều kiện phát hành, bộ định tuyến chuyển lưu lượng sang Green.

Một cách triển khai đơn giản trên Kubernetes là tạo hai Deployment với nhãn khác nhau, sau đó để Service chọn môi trường đang hoạt động. Ví dụ Service hiện trỏ đến Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Khi Green đã sẵn sàng, cập nhật selector `track` thành `green` để chuyển endpoint của Service sang nhóm Pod mới. Trong hệ thống thực tế, thao tác chuyển có thể được thực hiện qua ingress, load balancer, DNS hoặc công cụ rollout. Thời gian hội tụ của các thành phần định tuyến và các kết nối đang mở cần được tính đến; việc đổi selector không có nghĩa mọi request đang chạy lập tức chuyển sang môi trường mới.

Ưu điểm lớn nhất là Blue vẫn có thể được giữ nguyên để rollback nhanh: chuyển route về Blue nếu Green có lỗi. Mô hình này cũng tạo điều kiện kiểm thử Green trước khi đưa người dùng vào. Đổi lại, trong thời gian song song, hệ thống thường phải dự trù gần gấp đôi năng lực ứng dụng, chưa kể database, cache, queue và các dịch vụ phụ trợ nếu chúng cũng được nhân đôi. Nếu hai môi trường dùng chung database, yêu cầu tương thích schema vẫn tồn tại.

Blue-Green phù hợp khi cần chuyển đổi toàn bộ lưu lượng trong một thao tác có kiểm soát, có đủ tài nguyên cho hai môi trường và cần giữ phiên bản cũ sẵn sàng để quay lại. Chiến lược này không tự động giới hạn ảnh hưởng như Canary: sau khi chuyển, phần lớn hoặc toàn bộ lưu lượng có thể lập tức đến Green.

### 3.4. Canary: cùng tồn tại và tăng dần mức tiếp xúc

Canary triển khai phiên bản mới bên cạnh phiên bản ổn định, sau đó chỉ gửi một phần nhỏ lưu lượng đến phiên bản mới. Đội vận hành quan sát lỗi, độ trễ, mức sử dụng tài nguyên và các chỉ số nghiệp vụ. Nếu kết quả tốt, tỷ lệ lưu lượng được tăng theo từng bước; nếu kết quả xấu, dừng tăng tỷ lệ hoặc chuyển lưu lượng về phiên bản ổn định.

Một tiến trình minh họa có thể là 1%, 5%, 10%, 25%, 50% rồi 100%. Đây chỉ là ví dụ; tỷ lệ và thời gian giữ ở mỗi bước cần căn cứ vào lưu lượng thực tế, mức độ rủi ro và thời gian cần để thu thập đủ dữ liệu. Với lưu lượng thấp, tỷ lệ 1% có thể không tạo đủ mẫu để kết luận.

Canary cần cơ chế định tuyến có thể chia lưu lượng theo trọng số hoặc theo điều kiện, chẳng hạn ingress controller hỗ trợ weighted routing, service mesh hoặc controller triển khai như Argo Rollouts hay Flagger. Kubernetes Deployment tích hợp chỉ cung cấp `Recreate` và `RollingUpdate`; nó không tự cung cấp quy trình Canary có trọng số. Nếu chỉ đặt Pod canary và Pod ổn định sau cùng một Service thông thường, tỷ lệ request có thể gần với tỷ lệ endpoint nhưng không được bảo đảm chính xác.

Canary giới hạn phạm vi ảnh hưởng ban đầu và hỗ trợ so sánh phiên bản mới với phiên bản ổn định trong cùng điều kiện vận hành. Tuy nhiên, nó đòi hỏi định tuyến, nhãn phiên bản, dashboard và ngưỡng dừng rõ ràng. Nếu không tách được metric theo phiên bản hoặc không biết request nào đã đi qua canary, đội vận hành khó xác định nguyên nhân khi chất lượng suy giảm.

## 4. Tương thích dữ liệu quyết định việc cùng tồn tại có an toàn hay không

Khi hai phiên bản cùng chạy, chúng thường cùng truy cập database, cache, message broker, object storage hoặc API nội bộ. Vì vậy, phải kiểm tra khả năng tương thích theo cả hai chiều:

- **Backward compatibility:** phiên bản mới có tiếp tục đọc và xử lý dữ liệu do phiên bản cũ tạo ra không?
- **Forward compatibility:** phiên bản cũ có tiếp tục hoạt động khi dữ liệu hoặc thông điệp mới đã được phiên bản mới tạo ra không?

Trong giai đoạn Rolling Update, Blue-Green hoặc Canary, câu hỏi thực tế thường là: `v1` và `v2` có thể cùng đọc/ghi schema đang tồn tại không? Nếu `v2` thêm trường mới nhưng `v1` không biết trường đó, thao tác ghi của `v2` không nên làm `v1` lỗi khi đọc bản ghi. Nếu `v2` đổi kiểu dữ liệu hoặc xóa cột mà `v1` vẫn cần, việc chạy đồng thời có thể gây lỗi ngay cả khi health check của Pod đều xanh.

Một quy trình migration an toàn thường dùng mẫu **Expand-Migrate-Contract**:

1. **Expand:** mở rộng schema theo hướng tương thích, ví dụ thêm cột mới có thể để trống hoặc thêm bảng mới; giữ nguyên cấu trúc mà `v1` đang sử dụng.
2. **Deploy tương thích:** phát hành phiên bản có thể đọc dữ liệu cũ và mới, hoặc ghi đồng bộ theo quy tắc đã thiết kế. Trong giai đoạn này, cả `v1` và `v2` phải hoạt động được trên schema mở rộng.
3. **Migrate:** chuyển đổi dữ liệu hiện có theo lô, có kiểm tra số lượng bản ghi, tính toàn vẹn và khả năng chạy lại an toàn.
4. **Chuyển hoàn toàn:** chỉ sau khi không còn instance, worker hoặc consumer cũ mới ngừng ghi theo định dạng cũ.
5. **Contract:** xóa cột, bảng hoặc API cũ trong một lần phát hành sau, khi đã xác nhận không còn client nào phụ thuộc.

Không phải migration nào cũng có thể rollback bằng cách chạy ngược câu lệnh SQL. Cần đánh giá riêng khả năng khôi phục dữ liệu, backup, thời gian migration và cách xử lý khi rollout dừng giữa chừng. Rollback image chỉ khôi phục mã ứng dụng; nó không tự đảo ngược các thay đổi dữ liệu đã ghi.

Ngoài database, cần kiểm tra các hợp đồng khác:

- **API:** phiên bản mới có giữ tương thích với client hoặc dịch vụ gọi API cũ không? Thay đổi tên field, kiểu dữ liệu, mã lỗi hoặc quy tắc xác thực có thể làm hỏng client chưa nâng cấp.
- **Message và event:** consumer cũ có bỏ qua field lạ an toàn không? Producer mới có phát message mà consumer cũ không giải mã được không? Cần cân nhắc version schema và thứ tự nâng cấp producer/consumer.
- **Cache và session:** hai phiên bản có hiểu cùng cấu trúc cache, session hoặc token không? Thay đổi định dạng có thể khiến người dùng bị đăng xuất hoặc đọc dữ liệu sai.
- **Background worker và cron job:** worker cũ có thể tiếp tục xử lý job do worker mới tạo ra không? Tránh để hai phiên bản cùng thực hiện một tác vụ không idempotent.
- **Tệp và dữ liệu lưu trữ:** định dạng tệp mới có còn được phiên bản cũ đọc được trong thời gian rollback không?

Feature flag có thể giúp tách việc triển khai mã khỏi thời điểm bật tính năng. Tuy nhiên, flag không thay thế thiết kế schema tương thích; cả hai phiên bản vẫn phải xử lý an toàn các trạng thái dữ liệu trong suốt thời gian chuyển tiếp.

## 5. Đánh giá tài nguyên và sức khỏe trong thời gian song song

Khả năng chạy đồng thời cần được kiểm chứng bằng ngân sách tài nguyên tại thời điểm đỉnh, không chỉ bằng mức tiêu thụ sau khi rollout hoàn tất.

| Chiến lược | Cách ước lượng phần tài nguyên ứng dụng | Điểm cần kiểm tra |
|---|---|---|
| Recreate | Chủ yếu phục vụ một nhóm phiên bản tại một thời điểm | Khoảng trống phục vụ trong lúc dừng và khởi động; tài nguyên khởi động đột biến |
| Rolling Update | Năng lực hiện tại cộng phần Pod vượt mức do `maxSurge` | CPU, memory, quota, giới hạn node và khả năng đặt Pod mới lên node |
| Blue-Green | Năng lực Blue cộng năng lực Green trong thời gian giữ cả hai | Cluster quota, chi phí cloud, kết nối database, cache và tài nguyên phụ trợ |
| Canary | Năng lực ổn định cộng phần năng lực canary | Tải thử nghiệm có đủ lớn để đại diện nhưng không làm cạn tài nguyên; autoscaling có phản ứng đúng theo từng phiên bản |

Với workload có giới hạn CPU hoặc memory chặt, Pod mới có thể Pending vì thiếu tài nguyên, khiến rollout không tiến triển. Cần tính cả `requests`, `limits`, số replica, `maxSurge`, khả năng autoscale, dung lượng node và quota của cloud. Nếu hai phiên bản cùng truy cập một database, việc tăng Pod cũng có thể làm tăng kết nối hoặc tải truy vấn dù CPU của ứng dụng còn dư.

Readiness probe là điều kiện quan trọng để tránh gửi request đến Pod chưa sẵn sàng. Có thể bổ sung startup probe cho ứng dụng khởi động lâu. Liveness probe phục vụ phát hiện tiến trình bị treo và khởi động lại; cấu hình liveness quá nhạy có thể tạo vòng lặp restart trong lúc hệ thống đang chịu tải. Health check cần phản ánh khả năng phục vụ thật, đồng thời không nên phụ thuộc vào một dịch vụ ngoài khiến toàn bộ Pod bị loại khỏi Service khi dịch vụ đó gặp sự cố diện rộng.

## 6. Theo dõi và rollback khi nhiều phiên bản cùng hoạt động

Trước rollout, ghi nhận đường cơ sở của phiên bản ổn định. Trong và sau khi chuyển lưu lượng, theo dõi tối thiểu:

- Tỷ lệ request thành công và lỗi theo phiên bản, endpoint hoặc nhóm canary.
- Độ trễ p50, p95 và p99, đặc biệt với các luồng nghiệp vụ quan trọng.
- CPU, memory, số lần restart, số Pod Ready/NotReady và lỗi cấp phát tài nguyên.
- Kết nối database, thời gian truy vấn, queue lag, tỷ lệ retry và dead-letter message.
- Chỉ số nghiệp vụ như tỷ lệ thanh toán thành công, tạo đơn thành công hoặc xử lý job đúng hạn.

Không nên chỉ dựa vào trạng thái Pod `Running` hoặc `Ready` để kết luận bản phát hành tốt. Pod có thể khỏe ở tầng tiến trình nhưng vẫn trả lỗi nghiệp vụ, làm tăng độ trễ hoặc ghi dữ liệu không đúng.

Khả năng rollback khác nhau theo chiến lược:

- **Recreate:** triển khai lại image cũ và chờ Pod cũ khởi động, kiểm tra rồi nhận lưu lượng. Cần dự trù downtime và kiểm tra schema hiện tại còn tương thích với mã cũ.
- **Rolling Update:** dừng rollout hoặc đưa Deployment về revision trước. Kubernetes có thể hỗ trợ `kubectl rollout undo deployment/<ten-deployment>` khi revision trước còn được lưu. Việc undo không khôi phục dữ liệu đã bị migration phá hủy.
- **Blue-Green:** chuyển route hoặc selector về môi trường cũ còn được giữ. Cần xác nhận môi trường cũ vẫn khỏe, đủ tài nguyên và chưa bị thay đổi trạng thái theo cách không tương thích.
- **Canary:** ngừng tăng tỷ lệ, đưa trọng số về phiên bản ổn định hoặc chuyển toàn bộ lưu lượng khỏi canary; sau đó điều tra và chỉ xóa canary khi không còn cần dữ liệu chẩn đoán.

Định nghĩa trước điều kiện dừng và rollback, ví dụ tỷ lệ lỗi vượt ngưỡng trong một cửa sổ quan sát, p95 tăng đáng kể so với baseline, queue lag tăng liên tục hoặc chỉ số nghiệp vụ giảm. Ngưỡng phải phù hợp với SLO và lưu lượng thực tế; không nên dùng một con số chung cho mọi dịch vụ. Với Canary, nên so sánh cùng thời điểm giữa nhóm canary và nhóm ổn định để giảm ảnh hưởng của biến động tải nền.

## 7. Quy trình đánh giá trước khi chọn chiến lược

Có thể dùng trình tự sau trong một buổi thiết kế triển khai:

1. **Liệt kê phiên bản cần cùng tồn tại.** Xác định ứng dụng, API, worker, consumer và job nào có thể chạy song song; xác định thời gian cần giữ phiên bản cũ.
2. **Lập ma trận tương thích.** Kiểm tra từng cặp phiên bản ứng dụng với schema database, message, cache, API và định dạng tệp. Ghi rõ thao tác đọc/ghi nào không tương thích.
3. **Xác định mức điều khiển lưu lượng.** Nếu chỉ cần thay dần Pod, Rolling Update có thể đủ. Nếu cần chuyển toàn bộ giữa hai môi trường, xem xét Blue-Green. Nếu cần giới hạn tỷ lệ người dùng nhận phiên bản mới, cần Canary cùng bộ định tuyến hỗ trợ trọng số.
4. **Tính tài nguyên đỉnh.** Ước lượng số Pod hoặc môi trường chạy đồng thời, CPU, memory, quota, kết nối database và chi phí trong toàn bộ cửa sổ rollout.
5. **Định nghĩa sức khỏe và quan sát.** Chọn readiness/startup/liveness probe phù hợp; chuẩn hóa metric theo phiên bản; đặt ngưỡng dừng và người chịu trách nhiệm theo dõi.
6. **Diễn tập rollback.** Thử quay về phiên bản cũ trên dữ liệu đã được phiên bản mới tạo ra. Đo thời gian khôi phục và xác minh dữ liệu sau rollback.

Một bảng quyết định ngắn có thể giúp chốt lựa chọn:

| Điều kiện ưu tiên | Chiến lược nên xem xét | Điều kiện bắt buộc |
|---|---|---|
| Chấp nhận downtime và hai phiên bản không thể cùng chạy | Recreate | Có cửa sổ bảo trì và quy trình khôi phục rõ ràng |
| Muốn cập nhật dần, hạn chế downtime và giữ chi phí vừa phải | Rolling Update | Hai phiên bản tương thích trong thời gian chuyển tiếp; có đủ headroom cho surge |
| Muốn kiểm tra môi trường mới riêng biệt và chuyển đổi nhanh | Blue-Green | Đủ tài nguyên cho hai môi trường; dữ liệu dùng chung tương thích |
| Muốn giới hạn mức ảnh hưởng và tăng lưu lượng theo từng bước | Canary | Có định tuyến theo trọng số, metric tách theo phiên bản và ngưỡng rollback |

Không có chiến lược tốt nhất cho mọi workload. Lựa chọn cần phản ánh khả năng tương thích của ứng dụng và dữ liệu, yêu cầu downtime, mức tài nguyên có thể cấp, độ chính xác của định tuyến và thời gian khôi phục mong muốn.

## 8. Ví dụ thực hành: kiểm tra khả năng cùng chạy `v1` và `v2`

Giả sử một dịch vụ có sáu replica `v1`, dùng chung database và được truy cập qua một Kubernetes Service. Nhóm phát triển chuẩn bị phát hành `v2` có thêm trường `delivery_status`.

**Bước 1 — Kiểm tra hợp đồng dữ liệu.** Trước khi phát hành, xác nhận `v1` vẫn đọc được bản ghi có `delivery_status` và không ghi đè hoặc loại bỏ trường này. Migration thêm cột mới theo cách tương thích; chưa xóa cột cũ hay đổi kiểu dữ liệu đang được `v1` sử dụng.

**Bước 2 — Chọn hình thức rollout.** Nếu chỉ cần thay dần sáu replica và chấp nhận Service phân phối đến endpoint của cả hai phiên bản trong giai đoạn chuyển tiếp, dùng Rolling Update. Cấu hình `maxSurge: 2` cho phép tạo tối đa hai Pod vượt mức replica mong muốn; `maxUnavailable: 1` giới hạn số Pod không khả dụng theo chính sách rollout. Nếu yêu cầu chỉ 5% request đến `v2`, cần thêm cơ chế weighted routing hoặc controller Canary; cấu hình Rolling Update đơn thuần không bảo đảm tỷ lệ đó.

**Bước 3 — Kiểm tra sức khỏe.** Chờ Pod `v2` vượt qua startup và readiness probe. Quan sát tỷ lệ lỗi, độ trễ, truy vấn database và chỉ số nghiệp vụ, đồng thời gắn nhãn metric để phân biệt `v1` với `v2`.

**Bước 4 — Quyết định tiếp tục hay rollback.** Nếu `v2` đạt ngưỡng đã định, tiếp tục thay các Pod còn lại. Nếu lỗi tăng, dừng rollout và quay về revision `v1`; xác nhận `v1` vẫn đọc được dữ liệu đã được `v2` ghi. Nếu dữ liệu không tương thích, rollback image sẽ không đủ để khôi phục dịch vụ.

**Bước 5 — Hoàn tất migration sau phát hành.** Chỉ xóa cấu trúc cũ trong một lần phát hành sau, khi đã xác nhận không còn Pod, worker, consumer hoặc client nào cần nó. Đây là điều kiện để việc cùng tồn tại phiên bản và khả năng rollback thực sự an toàn.

## 9. Checklist đánh giá

Trước khi duyệt chiến lược triển khai, hãy trả lời được các câu hỏi sau:

- [ ] Có cần hai phiên bản cùng chạy không? Nếu có, thời gian cùng tồn tại tối đa là bao lâu?
- [ ] Những workload nào sẽ cùng chạy: web/API, worker, consumer, cron job hay tác vụ nền?
- [ ] Phiên bản cũ và mới có thể cùng đọc/ghi schema, message, cache, session và API hiện tại không?
- [ ] Cơ chế định tuyến có hỗ trợ mức điều khiển cần thiết: thay dần endpoint, chuyển toàn bộ hay chia lưu lượng theo trọng số?
- [ ] Cluster hoặc cloud có đủ tài nguyên ở thời điểm đỉnh, kể cả surge hoặc hai môi trường đầy đủ không?
- [ ] Readiness và health check có ngăn Pod chưa sẵn sàng nhận request không?
- [ ] Dashboard có phân biệt metric của từng phiên bản và so sánh với baseline không?
- [ ] Điều kiện dừng rollout, rollback và người ra quyết định đã được xác định chưa?
- [ ] Đã thử rollback sau khi phiên bản mới ghi dữ liệu chưa, và thời gian khôi phục có đáp ứng yêu cầu không?

Nếu chưa trả lời được câu hỏi về tương thích dữ liệu hoặc rollback, chưa nên coi khả năng chạy đồng thời là an toàn, dù Kubernetes báo rollout thành công.
