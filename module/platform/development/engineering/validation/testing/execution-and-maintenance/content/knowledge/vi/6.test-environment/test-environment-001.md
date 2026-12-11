# Phân biệt môi trường cục bộ, CI, tích hợp, staging và production

Kiểm thử cần được thực hiện trong một môi trường phù hợp với mục tiêu xác minh. Cùng một test có thể cho kết quả khác nhau nếu phiên bản ứng dụng, cấu hình, dữ liệu, dịch vụ phụ thuộc hoặc quyền truy cập thay đổi. Vì vậy, tổ chức kiểm thử cần phân biệt rõ môi trường cục bộ, môi trường CI, môi trường tích hợp, staging và production; đồng thời xác định test nào nên chạy ở đâu, cần chuẩn bị gì và bằng chứng nào phải được lưu.

Năm môi trường này phục vụ những mục đích khác nhau trong vòng đời phát triển. Môi trường cục bộ hỗ trợ phát triển và chẩn đoán nhanh. CI xác minh thay đổi một cách tự động và lặp lại. Môi trường tích hợp xác minh nhiều thành phần hoạt động cùng nhau. Staging kiểm tra bản phát hành trong điều kiện gần production. Production là hệ thống thật đang phục vụ người dùng, nơi việc xác minh phải gắn với trạng thái vận hành thực tế và giới hạn tác động phù hợp.

## 1. Môi trường kiểm thử gồm những gì?

Môi trường kiểm thử không chỉ là một URL hoặc máy chủ. Nó là tập hợp các yếu tố quyết định điều kiện thực thi và kết quả kiểm thử, thường gồm:

- **Artifact ứng dụng:** phiên bản, commit, build number, image hoặc package được triển khai.
- **Runtime và nền tảng:** hệ điều hành, runtime, trình duyệt, thư viện, container và phiên bản công cụ.
- **Cấu hình:** biến môi trường, endpoint, feature flag, timeout, giới hạn tài nguyên và cấu hình dịch vụ.
- **Dữ liệu:** database, schema, seed, fixture, tài khoản, dữ liệu giả lập và trạng thái ban đầu.
- **Dịch vụ phụ thuộc:** database, cache, message broker, object storage, dịch vụ định danh và nhà cung cấp bên ngoài.
- **Mạng và bảo mật:** DNS, routing, firewall, certificate, secret reference, quyền và danh tính truy cập.
- **Cơ chế quan sát:** log, metric, trace, dashboard, test report và nơi lưu artifact.
- **Vòng đời môi trường:** cách tạo, làm mới, cô lập, reset, dọn dẹp và thu hồi tài nguyên.

Hai lần chạy chỉ có thể so sánh trực tiếp khi các yếu tố liên quan tới test được kiểm soát hoặc mọi khác biệt được ghi nhận. Khi một test pass ở local nhưng fail ở CI, cần so sánh runtime, cấu hình, dữ liệu, dependency và cách thực thi trước khi kết luận đó là lỗi sản phẩm.

## 2. So sánh năm môi trường

| Môi trường | Mục tiêu chính | Đặc điểm thường gặp | Phạm vi test phù hợp |
| --- | --- | --- | --- |
| Local | Phát triển, thử nghiệm và chẩn đoán nhanh | Do developer kiểm soát; dễ thay đổi; có thể dùng service giả lập hoặc container | Unit, component, API test nhanh và tái hiện lỗi |
| CI | Xác minh thay đổi tự động, nhất quán | Được pipeline tạo hoặc cấp phát; cấu hình có phiên bản; có thể dùng runner/container tạm thời | Build verification, unit, component, contract, smoke và một phần integration test |
| Integration | Xác minh các thành phần và dependency phối hợp | Có nhiều service, database, broker hoặc adapter cùng hoạt động; thường có dữ liệu và cấu hình dành riêng cho kiểm thử | Integration, contract verification, service-to-service và luồng liên thành phần |
| Staging | Kiểm tra ứng viên phát hành trong điều kiện gần production | Phiên bản và topology gần production; tích hợp với dịch vụ tương tự; có thể kiểm tra quy trình triển khai và vận hành | Regression, acceptance, smoke, migration, hiệu năng hoặc kiểm tra phát hành có kiểm soát |
| Production | Phục vụ người dùng thật và xác minh hành vi vận hành | Dữ liệu và lưu lượng thật; thay đổi có ảnh hưởng trực tiếp tới khách hàng | Monitoring, health check, synthetic check và xác minh canary/read-only phù hợp |

Tên môi trường không tự bảo đảm chất lượng. Một staging có cấu hình lỗi thời không thể đại diện tốt cho production. Một CI runner dùng dependency dùng chung thiếu cô lập cũng có thể tạo kết quả không ổn định. Nhóm cần định nghĩa đặc điểm, quyền sử dụng và tiêu chí sẵn sàng cho từng môi trường.

## 3. Môi trường cục bộ (local environment)

Môi trường local chạy trên máy developer hoặc môi trường phát triển cá nhân. Nó giúp phản hồi nhanh khi viết code, sửa test, kiểm tra dữ liệu và tái hiện lỗi mà không cần chờ pipeline hoặc triển khai lên môi trường dùng chung.

### Đặc điểm

- Developer có thể điều chỉnh cấu hình và khởi động/tắt các dịch vụ theo nhu cầu.
- Dependency có thể chạy bằng container, process cục bộ, emulator hoặc fake/mock.
- Dữ liệu thường được seed nhanh và reset thường xuyên.
- Thời gian phản hồi ngắn, phù hợp với vòng lặp sửa code và chạy test.
- Mức độ tương đồng với CI hoặc production phụ thuộc vào cách chuẩn hóa môi trường.

### Test phù hợp

Unit test thường chạy trực tiếp trên local vì không cần nhiều dependency. Component test có thể chạy với database hoặc broker cục bộ. API test và một số integration test có thể sử dụng Docker Compose hoặc môi trường local tương đương.

Local cũng phù hợp để tái hiện một defect cụ thể bằng dữ liệu nhỏ, log chi tiết và debugger. Tuy nhiên, kết quả local chưa đủ chứng minh thay đổi hoạt động trong môi trường triển khai thực tế, vì máy developer có thể có thư viện, biến môi trường, dữ liệu hoặc quyền khác với pipeline.

### Cách chuẩn hóa

- Cung cấp hướng dẫn cài đặt và lệnh khởi động thống nhất.
- Quản lý phiên bản runtime, dependency và công cụ bằng file cấu hình hoặc container image.
- Dùng fixture/seed có thể tạo lại thay vì phụ thuộc dữ liệu thủ công.
- Cung cấp fake hoặc sandbox cho dịch vụ bên ngoài khi phù hợp.
- Ghi rõ các khác biệt có chủ ý giữa local và các môi trường khác.

Ví dụ, developer có thể chạy Order service cùng PostgreSQL trong container và dùng payment gateway simulator. Test callback thanh toán xác minh trạng thái đơn và số giao dịch trong database local. Khi test pass, pipeline vẫn cần chạy lại trên cấu hình CI đã chuẩn hóa để xác nhận kết quả không phụ thuộc máy cá nhân.

## 4. Môi trường CI (continuous integration environment)

CI là môi trường thực thi các bước tự động khi có thay đổi code hoặc theo lịch. Pipeline thường lấy source, cài dependency, build artifact, chuẩn bị dịch vụ cần thiết, chạy test, thu thập kết quả và báo trạng thái.

### Đặc điểm

- Được kích hoạt bởi pull request, commit, merge, lịch chạy hoặc sự kiện khác.
- Runner có thể là máy ảo, container hoặc worker dùng chung theo chính sách của tổ chức.
- Cấu hình và lệnh chạy cần được quản lý trong repository hoặc pipeline definition.
- Mỗi lần chạy cần ghi nhận commit, build, runner, dependency và test report.
- Môi trường có thể tạm thời, được tạo cho job rồi thu hồi sau khi hoàn tất.

CI giúp giảm khác biệt giữa người chạy test và tạo bằng chứng có thể truy vết. Tuy vậy, pipeline xanh chỉ có ý nghĩa khi bộ test được chọn đúng, dependency sẵn sàng và artifact báo cáo được lưu đầy đủ.

### Test phù hợp

CI thường chạy unit test, static checks, component test, contract test và smoke test. Một số integration test có thể chạy bằng dependency container hoặc môi trường ephemeral. Bộ test nhanh nên chạy sớm để phát hiện lỗi cơ bản; các suite tốn thời gian có thể chạy ở job hoặc stage riêng theo rủi ro.

### Quản lý runner và tính cô lập

Mỗi job nên có workspace và dữ liệu riêng. Nếu nhiều job dùng chung database, tài khoản hoặc queue mà không cô lập, test có thể ảnh hưởng lẫn nhau. Cần dùng namespace theo run ID, database riêng, container riêng hoặc cơ chế điều phối tài nguyên phù hợp.

Pipeline nên lưu:

- Commit, build ID và artifact digest.
- Phiên bản runner, container image và runtime.
- Cấu hình không bí mật có ảnh hưởng tới kết quả.
- Danh sách test được chọn, test bị skip và lý do.
- Log, report, trace và artifact liên quan.
- Trạng thái cleanup và thông tin test bị ngắt.

Secret nên được lấy từ secret store hoặc cơ chế cấp phát của CI, không ghi vào log hay file cấu hình công khai. Nếu job cần quyền truy cập dịch vụ, chỉ cấp quyền và thời hạn cần thiết cho job đó.

## 5. Môi trường tích hợp (integration environment)

Môi trường tích hợp dùng để xác minh nhiều component hoặc hệ thống phụ thuộc hoạt động đúng khi kết nối với nhau. Đây có thể là một môi trường dùng chung của nhiều nhóm hoặc môi trường tạm thời được dựng cho một nhánh, pull request hay bộ kiểm thử.

### Đặc điểm

- Có nhiều service hoặc component chạy cùng lúc.
- Database, message broker, cache và API gateway được cấu hình để các thành phần giao tiếp.
- Có thể kết nối tới sandbox của nhà cung cấp bên ngoài.
- Cần dữ liệu xuyên service và quy trình reset/cleanup rõ ràng.
- Có thể thay đổi thường xuyên khi nhiều nhánh hoặc nhóm cùng triển khai.

### Test phù hợp

Integration test xác minh request, event, transaction và dữ liệu đi qua nhiều thành phần. Contract test có thể được thực thi ở đây để xác minh consumer và provider tương thích trong cấu hình triển khai thực tế. Các luồng như tạo đơn, giữ tồn kho, thanh toán và gửi thông báo thường cần môi trường tích hợp để phát hiện lỗi kết nối hoặc thứ tự xử lý.

### Những điều cần kiểm soát

- Phiên bản từng component và khả năng tương thích giữa chúng.
- Schema database, migration và cấu hình kết nối.
- Event topic, queue, routing key và retry policy.
- Danh tính dịch vụ, certificate và quyền truy cập.
- Dữ liệu dùng chung, tenant và trạng thái còn lại sau test.
- Khả năng quan sát xuyên nhiều service bằng correlation ID hoặc trace ID.

Môi trường tích hợp thường có nhiều dependency nên test có thể thất bại do hạ tầng thay vì defect sản phẩm. Khi có lỗi, cần lưu log của cả phía gửi và nhận, message ID, correlation ID, trạng thái database và phiên bản component để khoanh vùng.

## 6. Môi trường staging

Staging là môi trường dùng để kiểm tra ứng viên phát hành trong cấu hình gần với production. Mục tiêu là phát hiện vấn đề chỉ xuất hiện khi triển khai toàn bộ hệ thống với topology, network, quyền, cấu hình và quy trình vận hành tương tự môi trường thật.

### Đặc điểm

- Phiên bản artifact nên giống artifact dự kiến phát hành.
- Topology, ingress, routing, service discovery và cấu hình triển khai gần production.
- Tích hợp với sandbox hoặc endpoint thử nghiệm của các dịch vụ ngoài khi cần.
- Có dữ liệu kiểm thử đại diện nhưng được quản lý và làm mới có kiểm soát.
- Có thể dùng để diễn tập migration, rollback, backup/restore và quy trình release.

Staging không nhất thiết phải có dữ liệu hoặc lưu lượng giống production hoàn toàn. Điều quan trọng là các yếu tố ảnh hưởng tới hành vi cần được mô phỏng đủ sát và khác biệt phải được ghi nhận.

### Test phù hợp

- Regression suite theo rủi ro phát hành.
- Acceptance test với tiêu chí nghiệp vụ.
- Smoke test sau triển khai.
- Kiểm tra migration và tương thích dữ liệu.
- Kiểm tra cấu hình, quyền, routing và tích hợp.
- Performance hoặc resilience test nếu hạ tầng được chuẩn bị cho mục tiêu đó.
- Diễn tập quy trình triển khai, rollback và khôi phục.

Staging là nơi thích hợp để xác minh bản build đã qua CI và integration có hoạt động đúng trong cấu hình gần production. Tuy nhiên, staging chỉ đáng tin cậy khi được quản lý về cấu hình, phiên bản và dữ liệu. Nếu staging dùng artifact khác hoặc feature flag khác mà không được ghi lại, kết quả có thể không đại diện cho bản phát hành.

## 7. Môi trường production

Production là môi trường đang phục vụ người dùng, xử lý dữ liệu và giao dịch thật. Mục tiêu chính là cung cấp dịch vụ ổn định. Việc kiểm tra trong production tập trung vào xác minh sức khỏe và hành vi vận hành sau triển khai, đồng thời giới hạn tác động tới người dùng và dữ liệu.

### Các hình thức xác minh phù hợp

- **Health check:** kiểm tra tiến trình, endpoint sức khỏe và dependency thiết yếu.
- **Synthetic monitoring:** tạo các giao dịch thử nghiệm được thiết kế riêng, có dữ liệu nhận diện và cơ chế dọn dẹp hoặc loại trừ khỏi báo cáo nghiệp vụ.
- **Read-only verification:** truy vấn trạng thái, metric hoặc dữ liệu đã được cho phép để xác nhận dịch vụ đang hoạt động.
- **Canary validation:** theo dõi một phần lưu lượng hoặc một nhóm người dùng được kiểm soát khi triển khai phiên bản mới.
- **Post-deployment smoke check:** xác minh một số luồng cơ bản sau khi triển khai, với thao tác và dữ liệu được phê duyệt.

Test có thao tác ghi dữ liệu, gửi thanh toán, gửi thông báo hoặc thay đổi trạng thái thật cần có thiết kế riêng, giới hạn và cơ chế hoàn nguyên phù hợp. Không chạy toàn bộ regression suite trên production như thể đó là môi trường thử nghiệm. Nếu cần synthetic transaction, phải phân biệt dữ liệu thử với dữ liệu nghiệp vụ và tránh tạo tác động không mong muốn cho khách hàng.

### Bằng chứng và giám sát

Production validation cần liên kết với release ID, phiên bản artifact, thời điểm triển khai, vùng/cluster, tỷ lệ lỗi, latency, saturation, log và trace. Kết quả cần được đọc cùng các chỉ số vận hành để xác định phiên bản mới có dấu hiệu bất thường hay không.

Một health check thành công không chứng minh mọi capability đều đúng. Nó chỉ xác minh những điều kiện mà check đó quan sát. Do đó, kết quả production cần được hiểu trong đúng phạm vi của synthetic checks, canary metrics và monitoring đã cấu hình.

## 8. Phân biệt môi trường tích hợp và staging

Hai môi trường này thường bị nhầm vì cả hai đều chạy nhiều thành phần cùng nhau. Điểm khác biệt nằm ở câu hỏi chính mà chúng cần trả lời.

| Tiêu chí | Integration | Staging |
| --- | --- | --- |
| Câu hỏi chính | Các component có giao tiếp và phối hợp đúng không? | Ứng viên phát hành có hoạt động đúng trong cấu hình gần production không? |
| Trọng tâm | Interface, contract, event, dữ liệu xuyên service | Release artifact, topology, cấu hình, migration và vận hành |
| Tần suất thay đổi | Có thể thay đổi thường xuyên theo nhánh và nhóm | Thường được kiểm soát chặt hơn theo ứng viên phát hành |
| Dữ liệu | Dữ liệu tích hợp, seed và fixture có thể reset thường xuyên | Dữ liệu đại diện, được làm mới và kiểm soát gần quy trình phát hành |
| Phụ thuộc | Có thể dùng mock, fake hoặc sandbox theo mục tiêu | Ưu tiên mô phỏng sát các dependency production quan trọng |
| Kết quả mong đợi | Xác nhận tương tác giữa component | Tạo bằng chứng chấp nhận ứng viên phát hành |

Integration có thể được triển khai bằng môi trường ephemeral và staging có thể có các integration test. Tên gọi không quyết định loại test; mục tiêu, topology, dữ liệu và mức kiểm soát mới xác định môi trường phù hợp.

## 9. Chọn môi trường theo loại kiểm thử

Không phải mọi test đều cần chạy ở cả năm môi trường. Chọn nơi chạy dựa trên phạm vi cần xác minh, chi phí, độ tin cậy của dependency và mức rủi ro.

| Loại kiểm thử | Local | CI | Integration | Staging | Production |
| --- | --- | --- | --- | --- | --- |
| Unit | Rất phù hợp | Rất phù hợp | Thường không cần | Thường không cần | Không chạy như test suite thông thường |
| Component | Phù hợp | Rất phù hợp | Phù hợp nếu cần dependency thật | Có thể chọn lọc | Chỉ xác minh vận hành phù hợp |
| Contract | Có thể chạy với contract fixture | Rất phù hợp | Phù hợp với provider/consumer đã triển khai | Có thể chạy trước release | Theo dõi tương thích có kiểm soát nếu cần |
| Integration | Có thể dùng container cục bộ | Phù hợp với dependency ephemeral | Rất phù hợp | Phù hợp cho luồng release quan trọng | Không chạy tùy tiện |
| End-to-end | Có thể chạy hành trình nhỏ | Có thể chạy smoke chọn lọc | Có thể chạy luồng liên thành phần | Rất phù hợp cho acceptance/regression chọn lọc | Synthetic/canary có giới hạn |
| Performance/resilience | Chỉ kiểm tra cục bộ có giới hạn | Có thể chạy benchmark nhỏ | Có thể kiểm tra tải tích hợp | Phù hợp khi tài nguyên được chuẩn bị | Theo dõi lưu lượng thật và thử nghiệm có kiểm soát |

Bảng này là định hướng, không phải quy tắc tuyệt đối. Ví dụ unit test vẫn có thể được đóng gói và chạy trong container; một integration test có thể chạy trong CI nếu pipeline dựng đủ dependency. Mục tiêu là chọn môi trường đáp ứng được điều kiện test và tạo kết quả có thể diễn giải.

## 10. Luồng promotion từ local đến production

Một luồng phát triển phổ biến đưa thay đổi qua các bước kiểm tra với phạm vi tăng dần:

```mermaid
flowchart LR
    A[Local development] --> B[CI build and tests]
    B --> C[Integration verification]
    C --> D[Staging acceptance]
    D --> E[Production deployment]
    E --> F[Health, synthetic and canary checks]
    F -->|Có dấu hiệu bất thường| G[Rollback hoặc mitigation]
    F -->|Ổn định| H[Tiếp tục rollout và monitoring]
```

Luồng này không có nghĩa mọi test chỉ chạy một lần. Unit test có thể chạy ở local và CI; contract test có thể chạy ở CI và integration; smoke test có thể chạy sau mỗi lần triển khai. Điều cần bảo đảm là artifact được kiểm tra và phát hành có thể truy vết về cùng một phiên bản.

### Giữ tính nhất quán của artifact

Nếu có thể, hãy build artifact một lần rồi promote cùng artifact qua các môi trường. Tránh build lại riêng cho staging hoặc production theo cách tạo ra binary khác mà không có lý do được kiểm soát. Ghi nhận checksum hoặc image digest để xác nhận artifact ở các bước là cùng một bản.

Mỗi lần promotion cần ghi lại:

- Artifact, commit và release ID.
- Môi trường đích và thời điểm triển khai.
- Phiên bản cấu hình hoặc manifest triển khai.
- Migration đã thực hiện và trạng thái migration.
- Test suite đã chạy, kết quả và artifact bằng chứng.
- Quyết định tiếp tục, dừng rollout hoặc rollback.

## 11. Quản lý cấu hình và tránh configuration drift

Configuration drift xảy ra khi môi trường thay đổi theo thời gian và không còn khớp với cấu hình được khai báo. Ví dụ staging có một biến timeout khác production, CI dùng phiên bản database cũ hoặc local dùng feature flag mặc định khác.

Để giảm drift:

- Quản lý cấu hình bằng code hoặc manifest có phiên bản.
- Dùng cùng cách đóng gói artifact và runtime ở các môi trường khi phù hợp.
- Tách cấu hình theo môi trường khỏi source code, nhưng ghi lại giá trị không bí mật có ảnh hưởng tới test.
- Quản lý secret qua secret store; không commit secret vào repository.
- Chuẩn hóa feature flag và ghi trạng thái flag trong test report.
- Dùng infrastructure as code hoặc công cụ provisioning có thể tái lập.
- Định kỳ so sánh cấu hình thực tế với cấu hình mong đợi.
- Ghi nhận khác biệt có chủ ý, ví dụ staging dùng gateway sandbox thay cho endpoint production.

Không nên ép tất cả môi trường có cùng mọi giá trị. Một số khác biệt là cần thiết, như endpoint, credential, dung lượng hoặc dữ liệu. Điều quan trọng là giữ nguyên các thuộc tính ảnh hưởng tới hành vi cần xác minh và công khai những khác biệt còn lại.

## 12. Dữ liệu và dịch vụ phụ thuộc theo môi trường

Dữ liệu cần phản ánh mục tiêu của môi trường. Local và CI thường ưu tiên dữ liệu nhỏ, tổng hợp và có thể reset. Integration cần dữ liệu liên kết giữa nhiều component. Staging cần dữ liệu đại diện cho các luồng nghiệp vụ và migration. Production chứa dữ liệu thật nên mọi hoạt động xác minh phải tuân thủ quyền và chính sách dữ liệu của hệ thống.

Một số nguyên tắc:

- Ưu tiên synthetic data hoặc dữ liệu đã được ẩn danh khi cần dữ liệu đại diện.
- Không sao chép dữ liệu cá nhân hoặc bí mật từ production sang môi trường thấp hơn nếu không có cơ chế được phê duyệt.
- Ghi rõ seed, fixture version và cách tạo lại dữ liệu.
- Dùng namespace hoặc tenant riêng để cô lập test song song.
- Xác định rõ ai có quyền tạo, đọc, sửa và xóa dữ liệu ở từng môi trường.
- Kiểm tra cleanup sau test có ghi dữ liệu và lưu bằng chứng nếu cleanup thất bại.
- Dùng sandbox hoặc simulator cho dịch vụ ngoài khi phù hợp, đồng thời hiểu giới hạn của mô phỏng.

Một fake có thể xác minh cách ứng dụng xử lý response đã biết, nhưng không chứng minh kết nối thật với nhà cung cấp hoạt động. Vì vậy, contract test, integration test với sandbox và kiểm tra vận hành sau triển khai có thể bổ sung cho nhau.

## 13. Kiểm tra độ sẵn sàng trước khi chạy test

Trước khi khởi chạy một suite, cần xác nhận môi trường đáp ứng các điều kiện cần thiết. Một bước preflight hoặc health check có thể kiểm tra:

1. Đúng artifact, commit và phiên bản component đã triển khai.
2. Runtime, database schema và migration ở phiên bản tương thích.
3. Các service phụ thuộc và endpoint cần thiết đang sẵn sàng.
4. Credential, certificate, role và quyền truy cập hoạt động.
5. Feature flag và cấu hình phù hợp với mục tiêu test.
6. Dữ liệu seed, tài khoản và tiền điều kiện đã sẵn sàng.
7. Tài nguyên, quota, dung lượng và giới hạn kết nối đủ cho tải dự kiến.
8. Log, metric, trace và nơi lưu test report có thể truy cập.

Nếu preflight thất bại, cần phân biệt môi trường chưa sẵn sàng với defect sản phẩm. Không nên tiếp tục một suite lớn khi database chưa kết nối hoặc dữ liệu chưa được chuẩn bị vì kết quả có thể tạo nhiều lỗi thứ cấp khó phân tích.

## 14. Ghi nhận môi trường trong test report

Để kết quả có thể tái lập, test report cần ghi đủ thông tin về điều kiện thực thi. Tối thiểu nên có:

| Nhóm thông tin | Trường gợi ý |
| --- | --- |
| Nhận diện | Run ID, pipeline ID, job/shard ID, thời điểm bắt đầu và kết thúc |
| Artifact | Commit, build number, image digest, release ID |
| Environment | Tên môi trường, region/cluster, namespace, runner ID |
| Runtime | Hệ điều hành, runtime, browser, test framework và version |
| Configuration | Config revision, feature flags, endpoint profile, timeout profile |
| Data | Seed/fixture version, data profile, tenant hoặc namespace test |
| Dependencies | Phiên bản service, database, broker và sandbox liên quan |
| Outcome | Test ID, trạng thái, attempt, log, trace và artifact |

Không ghi giá trị secret hoặc token vào report. Có thể ghi tên secret reference hoặc version identifier theo chính sách để biết cấu hình nào đã được sử dụng mà không làm lộ thông tin nhạy cảm.

Khi test thất bại ở một môi trường, báo cáo phải giúp nhóm so sánh với môi trường nơi test đã pass. Việc so sánh cần tập trung vào khác biệt có liên quan, chẳng hạn version dependency, feature flag, dữ liệu, network policy hoặc concurrency.

## 15. Ví dụ xuyên suốt: kiểm thử luồng đặt hàng và thanh toán

Giả sử một thay đổi cập nhật cách xử lý callback thanh toán. Nhóm có thể sử dụng năm môi trường như sau:

| Môi trường | Việc thực hiện | Kết quả cần thu thập |
| --- | --- | --- |
| Local | Chạy unit test cho logic idempotency và component test với database local | Assertion, log và trạng thái payment record |
| CI | Build commit, chạy unit/component/contract test tự động trên runner cô lập | Commit/build ID, danh sách test, report và artifact |
| Integration | Triển khai Order và Payment service cùng broker, database và callback simulator | Trace xuyên service, event ID, trạng thái đơn và giao dịch |
| Staging | Promote cùng artifact, chạy regression và acceptance cho callback thành công, lỗi, lặp và timeout | Release candidate, kết quả regression, migration và smoke report |
| Production | Sau rollout, theo dõi health, error rate, latency và synthetic/canary check đã được kiểm soát | Release ID, metric, log, trace và quyết định rollout |

Nếu local pass nhưng CI fail, nhóm kiểm tra runtime, dependency và dữ liệu của runner. Nếu CI pass nhưng integration fail, cần xem phiên bản service, broker, schema và cách truyền event. Nếu integration pass nhưng staging fail, cần so sánh topology, cấu hình, migration và feature flag. Nếu staging pass nhưng production có tỷ lệ lỗi tăng, nhóm dùng monitoring và canary evidence để quyết định tiếp tục rollout hay áp dụng biện pháp giảm thiểu.

Ví dụ này cho thấy mỗi môi trường bổ sung một loại bằng chứng. Không môi trường đơn lẻ nào chứng minh mọi khía cạnh của hệ thống.

## 16. Các sai lệch thường gặp khi quản lý môi trường

| Sai lệch | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Local phụ thuộc cấu hình cá nhân | Test chỉ pass trên một số máy | Chuẩn hóa runtime, dependency và hướng dẫn khởi động |
| CI dùng dữ liệu hoặc tài nguyên chung | Test cạnh tranh và flaky | Cô lập workspace, namespace và dữ liệu theo run |
| Integration có phiên bản service không tương thích | Lỗi khó phân biệt với defect sản phẩm | Ghi phiên bản từng component và quản lý bộ triển khai |
| Staging khác production mà không được ghi nhận | Kết quả staging không đại diện cho release | Quản lý cấu hình và topology, ghi rõ khác biệt có chủ ý |
| Dùng lại dữ liệu thật không kiểm soát | Rủi ro dữ liệu và kết quả khó tái lập | Dùng synthetic/anonymized data và quyền tối thiểu |
| Chạy regression đầy đủ trên production | Có thể tạo tác động không mong muốn | Dùng health, synthetic, read-only và canary check phù hợp |
| Build lại artifact ở mỗi môi trường | Các môi trường không kiểm tra cùng một binary | Promote artifact bất biến và xác minh digest |
| Không lưu thông tin môi trường trong report | Không thể giải thích khác biệt giữa các lần chạy | Lưu run context, config revision và dependency version |

## 17. Checklist vận hành môi trường kiểm thử

Trước khi chạy một đợt kiểm thử, người vận hành có thể xác nhận:

- [ ] Mục tiêu test và môi trường được chọn phù hợp.
- [ ] Artifact, commit và phiên bản component đã được xác định.
- [ ] Runtime, cấu hình và feature flag khớp với mục tiêu kiểm thử.
- [ ] Database, broker, API và dịch vụ phụ thuộc sẵn sàng.
- [ ] Dữ liệu và tiền điều kiện được chuẩn bị, cô lập và có thể tái tạo.
- [ ] Quyền truy cập và secret reference hoạt động theo nguyên tắc quyền tối thiểu.
- [ ] Tài nguyên đủ cho số lượng test và mức chạy song song.
- [ ] Log, metric, trace, test report và artifact được thu thập.
- [ ] Có quy trình cleanup, reset hoặc thu hồi tài nguyên sau khi chạy.
- [ ] Các khác biệt giữa môi trường hiện tại và môi trường mục tiêu được ghi nhận.

Phân biệt rõ local, CI, integration, staging và production giúp nhóm chọn đúng nơi chạy test và hiểu giới hạn của từng kết quả. Khi artifact, cấu hình, dữ liệu, dependency và bằng chứng được quản lý nhất quán, các đợt kiểm thử có thể tái lập hơn, lỗi dễ khoanh vùng hơn và quyết định phát hành có cơ sở rõ ràng hơn.
