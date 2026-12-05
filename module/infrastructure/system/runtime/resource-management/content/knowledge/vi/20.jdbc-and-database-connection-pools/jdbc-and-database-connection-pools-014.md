# Phân bổ connection budget giữa nhiều instance ứng dụng

## Mục tiêu

Một JDBC connection pool thường tồn tại bên trong từng process ứng dụng. Khi một service chạy nhiều instance, mỗi instance có thể mở connection riêng tới database. Vì vậy, cấu hình pool an toàn trên một máy vẫn có thể làm database quá tải khi nhân lên theo số replica, rolling deployment, autoscaling hoặc failover.

Connection budget phải được thiết kế ở cấp database và toàn bộ hệ thống, sau đó mới chia cho service, workload và instance. Mỗi pool cần có giới hạn cục bộ sao cho tổng connection có thể mở trong kịch bản lớn nhất vẫn nằm trong ngân sách đã phân bổ.

Sau bài học, người học có thể:

- Tính connection budget toàn database và phần dành cho ứng dụng.
- Phân bổ quota cho nhiều service, pool và instance.
- Tính cả max replica, deployment surge và blue/green overlap.
- So sánh pool size cố định theo max replica với phân bổ động.
- Phân biệt connection tới proxy với backend connection tới database.
- Thiết kế fairness giữa request chính, batch, reporting và tenant.
- Lập ngân sách riêng cho failover, multi-region và reconnect storm.
- Kiểm soát pool warmup, minimum idle và startup ramp.
- Theo dõi tổng connection toàn cluster và phát hiện vượt budget.

Các ví dụ dùng JDBC và pool kiểu HikariCP. Số liệu là giả định để minh họa phương pháp; cần xác nhận giới hạn, hành vi proxy và khả năng chịu tải của database đang triển khai.

## 1. Vì sao phải tính connection ở cấp toàn hệ thống?

Mỗi instance ứng dụng chỉ nhìn thấy pool cục bộ của nó. Database lại nhìn thấy tổng tất cả session đến từ:

- Các replica của cùng một service.
- Những service khác cùng dùng database.
- Background worker, scheduler và batch job.
- Reporting, migration, backup và monitoring.
- Công cụ quản trị hoặc tác vụ khẩn cấp.
- Instance cũ và mới cùng tồn tại trong lúc deploy.
- Kết nối từ region khác khi failover.

Ví dụ, một service có 8 replica, mỗi replica có maximumPoolSize bằng 15. Mỗi pool riêng lẻ chỉ cho phép 15 connection, nhưng database có thể nhận tới:

\[
C_{\text{service}} = 8 \times 15 = 120
\]

Nếu còn 3 service khác dùng cùng database, tổng connection tiềm năng là tổng pool của tất cả service cộng với các kết nối vận hành. Database không tự biết rằng mỗi pool được cấu hình “nhỏ”.

**Nguyên tắc:** mọi giới hạn pool cục bộ phải được cộng lại ở đúng database endpoint hoặc backend pool mà chúng tiêu thụ.

## 2. Xác định connection budget ở database

Đầu tiên, xác định hai giới hạn:

- **Hard connection limit**: giới hạn cấu hình hoặc quota của database, proxy hay user/role.
- **Safe operating concurrency**: mức connection đồng thời đã được kiểm chứng qua load test mà database vẫn giữ throughput và latency trong SLA.

Safe concurrency thường thấp hơn hard limit. Khi database đã bão hòa CPU, memory, lock hoặc I/O, tăng connection chỉ làm thêm công việc cạnh tranh.

Đặt:

- \(C_{\text{hard}}\): hard connection limit.
- \(C_{\text{safe}}\): safe operating concurrency.
- \(R_{\text{admin}}\): phần dành cho quản trị và truy cập khẩn cấp.
- \(R_{\text{ops}}\): monitoring, backup, migration và health check.
- \(R_{\text{other}}\): service hoặc workload ngoài phạm vi phân bổ.
- \(R_{\text{batch}}\): batch/reporting có ngân sách riêng.
- \(R_{\text{headroom}}\): dự phòng cho biến động và sự cố.

Budget có thể phân bổ cho nhóm ứng dụng đang xét:

\[
B_{\text{apps}} =
\min(C_{\text{hard}}, C_{\text{safe}})
- R_{\text{admin}}
- R_{\text{ops}}
- R_{\text{other}}
- R_{\text{batch}}
- R_{\text{headroom}}
\]

Nếu database có giới hạn theo user, role, database hoặc proxy, áp dụng giới hạn chặt nhất trên đường kết nối thực tế. Nếu có nhiều endpoint độc lập, lập budget riêng cho từng endpoint; nếu chúng có thể failover sang cùng một endpoint, phải tính cả tình huống dồn tải.

### Ví dụ budget toàn database

Giả sử:

| Hạng mục | Connection |
| --- | ---: |
| Hard limit | 300 |
| Safe operating concurrency sau load test | 240 |
| Admin và emergency access | 10 |
| Monitoring, backup, migration | 10 |
| Workload khác | 50 |
| Batch/reporting được quản lý riêng | 20 |
| Headroom vận hành | 30 |

Budget cho nhóm service đang phân bổ là:

\[
B_{\text{apps}} = 240 - 10 - 10 - 50 - 20 - 30 = 120
\]

Hard limit là 300 nhưng nhóm service chỉ được sử dụng tối đa 120 connection trong kế hoạch này. Phần chênh lệch giữa hard limit và safe concurrency không phải capacity nên tự động tiêu thụ.

## 3. Chia budget theo service trước khi chia theo instance

Không nên để mỗi service tự chọn pool size độc lập. Hãy phân bổ một quota rõ ràng cho từng workload:

| Service/workload | Budget minh họa |
| --- | ---: |
| API giao dịch chính | 72 |
| Reporting | 18 |
| Async workers | 20 |
| Shared reserve chưa phân bổ | 10 |
| **Tổng** | **120** |

Quota của service là tổng tối đa trên tất cả instance và tất cả pool kết nối tới cùng database. Nếu service có pool primary, pool read replica hoặc pool riêng cho batch, phải ghi rõ endpoint và quota của từng pool.

Việc chia budget theo service giúp:

- Một workload batch không chiếm hết connection của API giao dịch.
- Có thể xác định owner khi một service tăng connection bất thường.
- Thay đổi pool size mà vẫn giữ tổng ngân sách.
- Đặt cảnh báo theo quota thay vì chỉ nhìn giới hạn database.

Không phân bổ trùng một phần reserve cho nhiều service. Shared reserve phải có owner hoặc cơ chế cấp phát; nếu không, mọi service có thể cùng nghĩ phần đó thuộc về mình.

## 4. Tính pool size từ số instance tối đa

Pool thường có giới hạn theo từng process. Với service có quota \(B_s\), số instance tối đa \(N_{\max}\) và các pool khác trong mỗi instance \(P_{\text{other}}\), giới hạn pool chính có thể tính:

\[
P_{\text{instance}} \leq
\left\lfloor \frac{B_s}{N_{\max}} \right\rfloor
- P_{\text{other}}
\]

N_max phải phản ánh số instance có thể kết nối đồng thời trong tình huống lớn nhất, không chỉ số replica bình thường.

Bao gồm:

- Max replicas do autoscaling.
- MaxSurge của rolling deployment.
- Blue/green deployment nếu cả hai nhóm cùng phục vụ.
- Replica cũ đang drain nhưng chưa đóng pool.
- Instance khởi động lại trong lúc instance mới đã mở pool.
- Region hoặc zone khác có thể chuyển traffic về cùng database.

### Ví dụ API service

API service có budget 72 connection. Hệ thống có tối đa 6 instance cùng tồn tại, trong đó con số 6 đã tính deployment surge:

\[
P_{\text{instance}} = \left\lfloor \frac{72}{6} \right\rfloor = 12
\]

Mỗi instance được cấu hình tối đa 12 connection. Tổng potential connection của service là:

\[
6 \times 12 = 72
\]

Nếu hệ thống thực tế có thể chạy 8 instance trong blue/green deployment, pool 12 sẽ tạo potential 96 connection và vượt quota. Phải tăng N_max trong phép tính, giảm pool mỗi instance hoặc thay đổi deployment policy.

## 5. Tính tổng mọi pool bên trong một instance

Một instance có thể mở nhiều DataSource. Tổng connection của instance là tổng maximum của mọi pool hướng tới cùng endpoint:

\[
C_{\text{instance}} =
\sum_{j=1}^{m} P_j
\]

Trong đó \(P_j\) là maximum size của pool thứ j. Với các endpoint khác nhau, tính riêng theo từng endpoint và thêm kịch bản failover nếu traffic có thể chuyển hướng.

Ví dụ một instance có:

- Pool giao dịch: 8.
- Pool reporting: 2.
- Pool job nền: 2.

Tổng potential của instance là 12, không phải 8. Khi nhân với 6 instance, database có thể nhận 72 connection từ service.

Đừng quên pool được tạo bởi thư viện, scheduler hoặc module phụ. Inventory connection cần bao gồm tất cả DataSource và mọi client trực tiếp mở JDBC connection.

## 6. Đếm đúng số instance trong deployment

Steady-state replica count thường không đủ để tính budget.

### Rolling deployment

Nếu deployment có 4 replica mong muốn và maxSurge là 1, trong lúc cập nhật có thể có 5 pod cùng tồn tại. Nếu mỗi pod mở pool 10, tổng potential là 50.

### Blue/green deployment

Nếu blue và green mỗi nhóm có 4 instance và cả hai cùng giữ pool trong thời gian chuyển traffic, tổng có thể là 8 instance. Nếu pool 10, potential connection là 80.

### Autoscaling

HPA có thể tăng replica nhanh hơn quá trình scale down giải phóng connection. Pool của instance cũ vẫn có thể tồn tại trong thời gian drain.

### Restart storm

Khi node hoặc database phục hồi, nhiều instance có thể khởi động lại cùng lúc và mở connection gần như đồng thời. Tính cả pool warmup và thời gian shutdown chưa hoàn tất.

Nên ghi thành một bảng topology:

| Kịch bản | Instance có thể kết nối đồng thời |
| --- | ---: |
| Steady state | 4 |
| Rolling surge | 5 |
| Blue/green overlap | 8 |
| Failover toàn vùng | 8 |

Chọn kịch bản lớn nhất thực sự có thể xảy ra cho endpoint đó, hoặc thiết kế các kịch bản có quota riêng và admission control rõ ràng.

## 7. Static allocation: pool cố định theo max replica

Static allocation chia quota bằng cách dùng số instance tối đa để tính pool size. Ví dụ budget 72, tối đa 6 instance, mỗi instance có pool tối đa 12.

Ưu điểm:

- Dễ tính và dễ kiểm toán.
- Không cần coordination giữa các instance.
- Có thể bảo đảm tổng potential không vượt quota nếu N_max đúng.
- Hoạt động được khi autoscaler thay đổi replica trong phạm vi đã dự trù.

Nhược điểm:

- Khi chỉ có 2 instance, mỗi instance vẫn chỉ được mở tối đa 12; tổng potential lúc đó là 24 dù database còn capacity.
- Một instance nóng không thể tự mượn quota nhàn rỗi của instance khác.
- Chọn N_max quá lớn có thể làm pool mỗi instance nhỏ và tăng acquire wait.

Static allocation phù hợp khi cần giới hạn cứng, topology có thể dự đoán và an toàn database quan trọng hơn việc tận dụng tối đa mọi slot.

## 8. Dynamic allocation: chia quota theo số instance đang hoạt động

Dynamic allocation thay đổi pool quota theo số instance hiện tại hoặc tải. Ví dụ budget 72:

| Instance đang hoạt động | Budget lý thuyết mỗi instance |
| ---: | ---: |
| 2 | 36 |
| 3 | 24 |
| 4 | 18 |
| 6 | 12 |

Phép chia này chỉ an toàn nếu mọi instance cùng tuân thủ một cơ chế cấp phát toàn cục. Nếu mỗi instance tự đọc replica count rồi tự tăng pool, thông tin có thể stale và tất cả cùng tăng đồng thời.

Dynamic allocation cần:

- Một coordinator hoặc control plane có trạng thái nhất quán.
- Lease/quota có owner, thời hạn và cơ chế thu hồi.
- Giới hạn tổng toàn cluster, không chỉ giới hạn cục bộ.
- Xử lý instance mất kết nối hoặc crash mà lease chưa được giải phóng.
- Thay đổi pool có kiểm soát và không tạo connection churn.
- Fallback an toàn khi coordinator không khả dụng.

Không xây dựng distributed quota đơn giản bằng cách để từng pod đọc số replica từ orchestration API rồi tự tính. Hai pod có thể quan sát topology khác nhau và cùng tiêu thụ quá budget.

### Khi nào dynamic allocation có ích?

- Số instance biến động lớn.
- Workload giữa các instance không đồng đều.
- Database có capacity thay đổi theo thời gian.
- Có control plane đáng tin cậy để cấp quota.
- Việc tận dụng shared reserve đem lại lợi ích đáng kể.

Nếu không có cơ chế coordination đáng tin cậy, static cap theo max replica thường dễ kiểm soát hơn.

## 9. Không dùng semaphore cục bộ để giả lập quota toàn cluster

Một Semaphore có 10 permit trong mỗi process chỉ giới hạn 10 connection lease trong process đó. Với 6 process, tổng concurrency vẫn có thể là 60.

Local semaphore hữu ích để:

- Giới hạn concurrency trong một instance.
- Bảo vệ pool khỏi một endpoint hoặc một nhóm request.
- Chia fairness giữa foreground và background trong cùng process.

Nó không tạo ra global budget. Muốn giới hạn toàn cluster phải chia quota tĩnh theo instance hoặc dùng một cơ chế cấp phát phân tán có consistency và lifecycle rõ ràng.

## 10. Phân bổ theo trọng số và mức ưu tiên

Khi service có tải khác nhau, có thể chia budget theo trọng số:

\[
B_i = B_{\text{apps}} \times
\frac{w_i}{\sum_j w_j}
\]

Trong đó \(w_i\) là trọng số của service i. Sau đó chia quota của service cho số instance tối đa của chính service đó.

Trọng số có thể dựa trên:

- Throughput mục tiêu.
- Mức ưu tiên nghiệp vụ.
- Hold time và query mix.
- SLA latency.
- Mức độ quan trọng khi failover.

Trọng số chỉ là điểm bắt đầu. Không phân bổ theo request rate đơn thuần nếu các service có hold time hoặc query cost khác nhau nhiều.

### Ví dụ chia budget theo service

Với budget 110 connection có thể phân bổ cho ba workload, trọng số API:reporting:async là 6:2:3:

\[
B_{\text{API}} = 110 \times \frac{6}{11} = 60
\]

\[
B_{\text{reporting}} = 110 \times \frac{2}{11} = 20
\]

\[
B_{\text{async}} = 110 \times \frac{3}{11} = 30
\]

Tổng là 110. Sau đó từng service tiếp tục chia budget theo max instance và deployment surge. Làm tròn phải bảo đảm tổng không vượt ngân sách; phần dư do làm tròn nên được giữ trong shared reserve.

## 11. Fairness giữa foreground và background

Batch, export và reporting có thể giữ connection lâu hơn request giao dịch. Nếu dùng chung một pool không giới hạn theo workload, job nền có thể chiếm hết connection khi chạy đồng thời.

Các cách phân tách:

- Dùng pool riêng với quota nhỏ cho batch/reporting.
- Giới hạn số job đồng thời bằng semaphore hoặc executor bounded.
- Ưu tiên request giao dịch ở tầng admission control.
- Lập lịch batch vào cửa sổ ít tải.
- Đặt query timeout và transaction timeout riêng cho job nền.

Pool riêng không làm tăng capacity database. Tổng maximum của các pool vẫn phải nằm trong budget của endpoint.

Không đặt reporting pool quá lớn chỉ vì query ít thường xuyên. Một report dài có thể giữ connection lâu và chiếm tài nguyên của workload chính.

## 12. Fairness giữa tenant

Một tenant có traffic lớn có thể chiếm phần lớn connection của service đa tenant. Nếu cần isolation, có thể giới hạn concurrency theo tenant trước khi acquire connection.

Ví dụ:

~~~text
Incoming requests
       |
       v
Per-tenant concurrency limits
       |
       v
Service-wide admission limit
       |
       v
JDBC connection pool
       |
       v
Database
~~~

Per-tenant semaphore trong một instance chỉ tạo giới hạn cục bộ. Nếu tenant request được phân phối qua nhiều instance, quota tenant toàn cluster cần được điều phối hoặc chấp nhận giới hạn theo từng instance.

Không tạo một connection pool riêng cho mỗi tenant nếu số tenant có thể tăng không giới hạn. Điều đó có thể tạo hàng nghìn pool và connection. Ưu tiên dùng một số pool có giới hạn và admission control ở tầng request, trừ khi tenant cần ranh giới database/security riêng.

## 13. Connection budget qua database proxy

Một số kiến trúc có proxy hoặc pooler giữa ứng dụng và database:

~~~text
Application instances
   |       |       |
   v       v       v
Client connections to proxy
           |
           v
      Proxy / pooler
           |
           v
   Backend DB connections
           |
           v
        Database
~~~

Khi đó có ít nhất hai ngân sách:

- Client connections từ các instance tới proxy.
- Backend connections từ proxy tới database.

Số client connection có thể lớn hơn số backend connection nếu proxy multiplex session theo transaction hoặc statement. Nhưng hành vi phụ thuộc chế độ pooling.

Với session pooling, backend connection thường gắn với client session trong suốt phiên. Với transaction pooling, backend có thể được trả lại pool sau mỗi transaction; trạng thái session-level như temporary table, session variable hoặc advisory lock có thể không hoạt động như khi giữ một session cố định.

Không dùng số connection phía ứng dụng làm đại diện cho số backend session khi có proxy. Theo dõi cả frontend/client count, backend count, waiting client và transaction duration ở proxy.

## 14. Budget khi failover hoặc chuyển vùng

Khi primary database lỗi, nhiều service có thể chuyển sang standby hoặc endpoint mới. Nếu endpoint đích nhận toàn bộ pool của nhiều region, tổng connection có thể vượt ngân sách dù từng region bình thường không vượt.

Phải tính:

- Tổng instance ở tất cả region có thể chuyển traffic.
- Pool cũ còn sống trong lúc DNS hoặc connection failover diễn ra.
- Retry và reconnect đồng thời.
- Pool warmup/minimum idle của instance mới.
- Monitoring và operator connection trong sự cố.
- Backend capacity của database đích sau failover.

Một chiến lược an toàn:

1. Dành failover headroom trong budget của endpoint đích.
2. Giới hạn concurrency khi chuyển traffic.
3. Dùng exponential backoff và jitter cho reconnect.
4. Tăng pool dần theo capacity đã xác nhận.
5. Tạm dừng batch/reporting nếu database đích thiếu headroom.
6. Theo dõi rejected connections, active sessions và latency.

Không cho mọi instance reconnect cùng một thời điểm với tốc độ tối đa. Connection storm có thể làm database vừa phục hồi lại tiếp tục quá tải.

## 15. Pool warmup và minimum idle

Pool có thể tạo connection khi khởi động hoặc tăng dần khi có request. Nếu nhiều instance cùng khởi động, minimum idle có thể tạo một đợt connection burst.

Giả sử 10 instance, mỗi instance giữ minimumIdle bằng 8. Khi tất cả khởi động và pool cố duy trì mức idle đó, chúng có thể tạo tới 80 connection nhàn rỗi, chưa tính connection đang phục vụ request.

Ngân sách warmup:

\[
C_{\text{warmup}} \leq
N_{\text{starting}} \times
P_{\text{minimum idle}}
\]

Con số thực tế phụ thuộc cách pool khởi tạo và tạo connection; hãy đo hành vi của phiên bản đang dùng.

Các biện pháp:

- Đặt minimum idle theo nhu cầu thật.
- Stagger startup hoặc warmup theo đợt.
- Không khởi động toàn bộ replica cùng lúc nếu database không chịu được burst.
- Dùng readiness probe để không nhận traffic trước khi instance sẵn sàng, nhưng tránh tạo pool full trước readiness.
- Giới hạn tốc độ tạo connection khi database vừa phục hồi.

minimumIdle là mục tiêu số connection nhàn rỗi của pool; nó không thay thế maximumPoolSize và không phải quota toàn cluster.

## 16. Connection budget trong quá trình deploy và shutdown

Một instance mới có thể mở connection trước khi instance cũ đóng hết pool. Do đó, drain traffic và shutdown phải nằm trong kế hoạch budget.

Trình tự gợi ý:

1. Instance cũ ngừng nhận request mới.
2. Hoàn tất hoặc hủy request đang chạy theo grace period.
3. Đảm bảo connection lease được trả về.
4. Đóng DataSource/pool để giải phóng physical connection.
5. Instance mới tăng tải theo rollout policy.

Nếu pod cũ nhận SIGTERM nhưng ứng dụng không drain request hoặc không đóng pool, connection có thể tồn tại tới khi process bị kill. Khi đó số instance thực tế đang giữ connection lớn hơn số replica mà orchestrator hiển thị ở trạng thái ready.

Không shutdown pool trước khi request đang chạy hoàn tất nếu chúng còn cần connection. Ngược lại, cũng không chờ vô hạn; dùng grace period, deadline và chính sách hủy rõ ràng.

## 17. Chọn pool size khi autoscaling

Autoscaling thay đổi số instance theo tải, nhưng connection budget của database không tự tăng theo.

Có ba cách tổ chức phổ biến:

### Cách A: pool cố định theo max replicas

Chia budget cho số instance tối đa. Dễ bảo đảm tổng không vượt cap nhưng có thể không tận dụng hết capacity khi ít replica.

### Cách B: giới hạn max replicas theo budget

Giữ pool size phù hợp với workload và đặt trần autoscaling sao cho tổng pool không vượt budget. Khi tăng replica, orchestrator không được vượt trần đã tính.

### Cách C: quota động có coordinator

Coordinator cấp quota cho instance theo số replica và tải hiện tại. Cách này linh hoạt nhưng cần consistency, lease expiration, xử lý partition và fallback an toàn.

Không để autoscaler tăng replica vô hạn trong khi mỗi replica vẫn giữ pool maximum cố định. Đặt maxReplicas và pool maximum như một cặp cấu hình được review cùng nhau.

## 18. Công thức tổng budget cho nhiều service và instance

Với service i có \(N_i\) instance tối đa và pool j trong mỗi instance có giới hạn \(P_{i,j}\), tổng connection tiềm năng:

\[
C_{\text{potential}} =
\sum_{i=1}^{S}
N_i \times
\left(\sum_{j=1}^{M_i} P_{i,j}\right)
+ C_{\text{external}}
\]

Trong đó \(C_{\text{external}}\) gồm admin, monitoring, migration, batch ngoài các pool đã liệt kê và các client khác kết nối trực tiếp.

Điều kiện budget:

\[
C_{\text{potential}} \leq B_{\text{target}}
\]

Nếu một pool kết nối tới nhiều endpoint hoặc có failover, tính tổng riêng cho từng endpoint trong từng kịch bản. Không cộng tất cả endpoint độc lập nếu chúng không thể hoạt động đồng thời; cũng không bỏ qua tình huống chúng cùng dồn về một endpoint sau failover.

### Bảng inventory cần duy trì

| Service | Endpoint | Max instances incl. surge | Pools/instance | Max per instance | Total potential |
| --- | --- | ---: | ---: | ---: | ---: |
| API | primary | 6 | 1 | 12 | 72 |
| Reporting | primary | 3 | 1 | 6 | 18 |
| Async | primary | 4 | 1 | 5 | 20 |
| **Tổng** | | | | | **110** |

Nếu budget là 120, còn 10 connection shared reserve. Bảng inventory cần có owner, môi trường, ngày review và kịch bản surge được dùng để tính.

## 19. Ví dụ hoàn chỉnh: phân bổ budget cho cluster

Giả sử safe budget dành cho ứng dụng là 120 connection. Phân bổ:

| Workload | Budget | Max instance incl. surge | Pool max/instance | Potential |
| --- | ---: | ---: | ---: | ---: |
| API giao dịch | 72 | 6 | 12 | 72 |
| Reporting | 18 | 3 | 6 | 18 |
| Async workers | 20 | 4 | 5 | 20 |
| Shared reserve | 10 | - | - | 0 khi chưa cấp |
| **Tổng** | **120** | | | **110** |

Trong trạng thái hiện tại, 110 connection được phân bổ cho các pool và 10 connection chưa cấp. Shared reserve không được tính là pool đang chạy.

Nếu API cần thêm 4 connection:

- Kiểm tra database còn safe headroom không.
- Kiểm tra reporting/async có thể giảm quota không.
- Xác định số instance API tối đa có thể chạy.
- Nếu cấp reserve, cập nhật inventory và owner.
- Xác nhận tổng potential mới không vượt 120.

Không tự tăng pool ở từng instance rồi hy vọng tổng vẫn nằm trong giới hạn.

## 20. Capacity guardrails và admission control

Một budget chỉ có giá trị khi có cơ chế ngăn cấu hình vượt budget.

Các guardrails có thể gồm:

- Config repository kiểm tra tổng maximumPoolSize nhân maxInstances.
- Deployment policy giới hạn max replicas và surge.
- CI validation từ inventory connection.
- Database role quota hoặc proxy cap làm lớp bảo vệ cuối.
- Admission control giới hạn concurrency ở service.
- Alert khi actual connections tiến gần allocated budget.
- Review bắt buộc khi thêm DataSource hoặc thay đổi pool.

Ví dụ kiểm tra cấu hình trước deploy:

~~~text
for each database endpoint:
    potential = sum(max_instances(service)
                    * sum(pool_max(service, instance)))
                + external_connections

    if potential > allocated_budget:
        reject deployment
~~~

Đây là pseudocode kiểm tra inventory, không phải script chạy trực tiếp. Cần bảo đảm dữ liệu inventory phản ánh mọi service và các kịch bản deploy.

Database-level quota hoặc proxy cap giúp giới hạn lỗi cấu hình, nhưng không thay thế việc phân bổ hợp lý. Nếu nhiều service tranh nhau một cap chung, service quan trọng vẫn có thể bị starvation.

## 21. Backpressure khi quota của service đã dùng hết

Khi một service chạm allocated budget, request mới nên bị điều tiết ở tầng ứng dụng:

- Chờ lấy connection trong acquisition timeout hữu hạn.
- Giới hạn concurrent request tới database.
- Dùng bounded queue cho background job.
- Ưu tiên workload quan trọng theo chính sách.
- Shed load hoặc trả lỗi retryable có kiểm soát.
- Không tạo thêm pool hoặc connection ngoài inventory.

Không để queue vô hạn trước pool. Queue chỉ chuyển áp lực từ database sang heap, thread và request state.

Nếu service dùng chung pool cho nhiều loại công việc, một nhóm request có thể chiếm hết slot. Dùng admission limit hoặc pool riêng có quota để bảo vệ foreground.

## 22. Quan sát budget toàn cluster

Pool metrics từng instance không đủ để xác nhận tổng budget. Cần tổng hợp theo database endpoint và service.

### Metric ở pool

- Active/leased connections.
- Idle connections.
- Total connections.
- Maximum pool size.
- Pending threads.
- Acquire latency và timeout count.
- Hold time.
- Connection creation và eviction rate.

### Metric ở database/proxy

- Tổng session và active session.
- Connection theo user, role, database hoặc application name.
- Connection rejected.
- CPU, memory, lock wait và I/O.
- Backend connection và client connection ở proxy.
- Waiting clients, transaction duration và pool saturation ở proxy.

### Metric budget

- Allocated budget theo service.
- Potential connection theo inventory.
- Actual connections hiện tại.
- Headroom còn lại.
- Số instance đang chạy và đang terminating.
- Connection mở trong rolling/blue-green overlap.
- Thời gian từ SIGTERM tới lúc pool giải phóng hết connection.

Theo dõi cả actual và potential. Actual thấp ở thời điểm hiện tại không chứng minh cấu hình an toàn nếu autoscaler hoặc deployment có thể làm potential tăng cao hơn budget.

## 23. Cảnh báo và ngưỡng vận hành

Một số điều kiện cảnh báo:

| Mức | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Warning | Actual connections vượt 80% allocated budget trong thời gian kéo dài | Kiểm tra hold time, traffic và pool utilization |
| Critical | Actual connections vượt allocated budget hoặc database từ chối connection | Giảm tải, kiểm tra inventory và quota |
| Capacity risk | Potential connections vượt budget sau config/deploy change | Chặn rollout hoặc giảm pool/replica |
| Pool pressure | Pending acquire và timeout tăng | Xác định lease dài, DB saturation và queue |
| Startup burst | Connection creation rate tăng đột biến | Giãn startup và giảm warmup concurrency |
| Failover risk | Nhiều region cùng trỏ tới một endpoint | Kích hoạt failover allocation và load shedding |

Các tỷ lệ chỉ là ví dụ. Chọn ngưỡng theo SLA, khả năng phản ứng và độ biến động của workload. Cảnh báo potential budget nên được kiểm tra trước deploy; không chờ database thật sự hết connection.

## 24. Runbook khi tổng connection vượt budget

Khi database có quá nhiều connection:

1. Xác định endpoint database hoặc proxy bị ảnh hưởng.
2. Lấy tổng session theo service, user/role và application name.
3. So sánh actual với inventory potential và allocated budget.
4. Kiểm tra instance mới, pod terminating, rolling surge hoặc blue/green overlap.
5. Kiểm tra pool nào có maximum hoặc minimum idle tăng bất thường.
6. Tìm connection lease lâu, leak warning và transaction mở lâu.
7. Tạm dừng batch/reporting hoặc giảm concurrency theo ưu tiên.
8. Ngăn autoscaler/deployment tạo thêm instance vượt kế hoạch.
9. Đóng pool của instance đã drain theo lifecycle owner.
10. Cập nhật inventory và xác nhận headroom đã phục hồi.

Không kill session đang chạy ngẫu nhiên. Việc đó có thể rollback transaction hoặc gây lỗi nghiệp vụ. Nếu cần terminate session, thực hiện qua runbook database và phối hợp owner workload.

## 25. Runbook khi database phục hồi hoặc failover

Sau outage, nhiều instance có thể cùng reconnect:

1. Xác nhận endpoint đích và safe connection budget sau failover.
2. Tạm giới hạn traffic và background job.
3. Kiểm tra số instance đang reconnect và pool warmup.
4. Dùng backoff/jitter và stagger startup.
5. Mở connection theo đợt, không warmup tất cả pool cùng lúc.
6. Theo dõi connection rejected, DB CPU, memory và query latency.
7. Tăng concurrency dần khi database ổn định.
8. Khôi phục batch/reporting sau request chính.

Không chỉ nhìn database đã accept connection. Cần xác nhận query latency và throughput đã trở lại vùng ổn định trước khi mở toàn bộ tải.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tính pool size trên một instance | Tổng cluster vượt DB limit | Nhân với max instance incl. surge |
| Chỉ tính steady-state replicas | Vượt budget lúc deploy | Tính rolling/blue-green overlap |
| Mỗi service tự chọn pool max | Không có global allocation | Phân quota ở cấp database |
| Bỏ qua pool phụ | Tổng potential bị đánh giá thấp | Inventory mọi DataSource |
| Dùng local semaphore như global quota | Tổng cluster vẫn vượt giới hạn | Static allocation hoặc coordinator |
| Tự tăng pool theo replica count mà không coordination | Nhiều instance cùng tăng vượt budget | Global lease/quota nhất quán |
| Đặt minimumIdle cao trên mọi instance | Startup connection burst | Tính warmup và stagger startup |
| Không tính failover nhiều region | Endpoint đích bị connection storm | Dành failover budget và admission control |
| Cấp shared reserve cho nhiều service | Over-allocation | Có owner và cơ chế cấp quota |
| Chỉ theo dõi actual connections | Không thấy potential sau scale/deploy | Theo dõi cả inventory potential |
| Dùng proxy nhưng chỉ đếm client connection | Sai ngân sách backend DB | Theo dõi frontend và backend pool riêng |
| Tăng pool khi DB bão hòa | Query cạnh tranh và latency tăng | Giảm concurrency, tối ưu DB |

## 27. Checklist phân bổ connection budget

- [ ] Đã xác định hard limit và safe concurrency của từng database endpoint.
- [ ] Đã trừ admin, monitoring, migration, batch và headroom.
- [ ] Đã phân bổ quota riêng cho từng service/workload.
- [ ] Đã inventory tất cả DataSource và pool phụ.
- [ ] Đã nhân maximum pool size với số instance tối đa.
- [ ] Đã tính rolling surge, blue/green overlap và pod terminating.
- [ ] Đã kiểm tra autoscaling max replicas phù hợp budget.
- [ ] Đã chọn static allocation hoặc dynamic coordinator có consistency.
- [ ] Không dựa vào local semaphore để giới hạn toàn cluster.
- [ ] Đã xác định fairness giữa foreground, batch và tenant.
- [ ] Đã tách client connection và backend connection khi dùng proxy.
- [ ] Đã tính failover và multi-region connection surge.
- [ ] Đã kiểm soát minimum idle và pool warmup.
- [ ] Có drain và shutdown pool đúng lifecycle.
- [ ] Có admission control, queue hữu hạn và acquisition timeout.
- [ ] Theo dõi actual connections, potential connections và allocated budget.
- [ ] Có validation trước deploy khi thay đổi pool hoặc replica.
- [ ] Có runbook cho over-budget, reconnect storm và failover.

Phân bổ connection budget là bài toán toàn cluster: tính safe capacity của database, dành phần cho vận hành và workload khác, rồi chia quota theo service và số instance tối đa có thể cùng tồn tại. Tổng mọi pool phải tính cả deployment surge, autoscaling, proxy và failover. Static allocation giúp giới hạn cứng dễ kiểm soát; dynamic allocation chỉ an toàn khi có coordinator toàn cục. Kết hợp inventory, admission control, warmup có giới hạn và metric actual/potential giúp nhiều instance dùng chung database mà không tạo connection storm hoặc vượt năng lực xử lý.
