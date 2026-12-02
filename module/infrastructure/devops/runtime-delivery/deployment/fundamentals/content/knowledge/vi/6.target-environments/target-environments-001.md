# Vai trò của môi trường phát triển, kiểm thử, tiền sản xuất và sản xuất

Một ứng dụng có thể chạy tốt trên máy của lập trình viên nhưng gặp lỗi khi đưa lên máy chủ thật. Nguyên nhân thường nằm ở khác biệt giữa các môi trường: phiên bản runtime, cấu hình, quyền truy cập, dịch vụ phụ thuộc, dữ liệu, mạng hoặc cách triển khai. Vì vậy, vòng đời phát hành thường sử dụng nhiều **môi trường đích** với mục đích và mức kiểm soát khác nhau.

Bốn môi trường phổ biến là phát triển (development), kiểm thử (testing), tiền sản xuất (pre-production hoặc staging) và sản xuất (production). Mỗi môi trường tạo một bước kiểm chứng trước khi thay đổi đi đến người dùng thật. Chúng cần đủ nhất quán để kết quả kiểm thử có ý nghĩa, đồng thời được cô lập để lỗi thử nghiệm không ảnh hưởng đến dữ liệu và dịch vụ đang vận hành.

## 1. Môi trường đích là gì?

Môi trường đích là tập hợp tài nguyên và điều kiện mà ứng dụng được triển khai và thực thi. Một môi trường có thể gồm:

- Máy chủ vật lý, máy ảo, node Kubernetes hoặc nền tảng serverless.
- Hệ điều hành, runtime, thư viện hệ thống và công cụ thực thi.
- Network, DNS, firewall, load balancer, ingress và service discovery.
- Database, cache, message broker, object storage và dịch vụ bên ngoài.
- File cấu hình, biến môi trường, secret, certificate và danh tính thực thi.
- Tài nguyên giám sát như log, metric, trace, alert và dashboard.
- Chính sách bảo mật, quyền truy cập, backup, lưu giữ dữ liệu và phục hồi.

Môi trường không chỉ là một máy chủ hay một namespace. Hai cụm máy có cùng mã nguồn nhưng khác database, DNS, quyền IAM hoặc phiên bản runtime vẫn là hai môi trường khác nhau về hành vi.

Một cách mô tả môi trường đầy đủ cần trả lời: ứng dụng chạy ở đâu, dùng phiên bản nền tảng nào, kết nối tới những phụ thuộc nào, nhận cấu hình từ đâu, dữ liệu thuộc phạm vi nào, ai có quyền thay đổi và cách xác minh trạng thái ra sao.

## 2. Vì sao cần nhiều môi trường?

Mỗi giai đoạn của phát triển phần mềm cần một mức độ tự do và kiểm soát khác nhau. Nếu lập trình viên thử mọi thay đổi trực tiếp trên production, lỗi thử nghiệm có thể gây gián đoạn dịch vụ hoặc làm hỏng dữ liệu thật. Nếu chỉ kiểm tra trên máy cá nhân, đội ngũ lại không phát hiện được khác biệt của hạ tầng và cấu hình trước phát hành.

Nhiều môi trường giúp:

- **Giảm rủi ro:** phát hiện lỗi sớm trước khi thay đổi tiếp cận người dùng.
- **Tách biệt công việc:** thử nghiệm, kiểm thử tích hợp và vận hành thật không can thiệp lẫn nhau.
- **Tăng khả năng tái lập:** cùng một phiên bản artifact có thể được triển khai qua các bước kiểm tra đã định.
- **Xác minh cấu hình:** phát hiện thiếu secret, sai endpoint, quyền chưa đủ hoặc phụ thuộc không tương thích.
- **Kiểm soát thay đổi:** mỗi lần promotion có bằng chứng, người chịu trách nhiệm và điều kiện tiếp tục.
- **Chuẩn bị phục hồi:** diễn tập quy trình triển khai, rollback và khôi phục trước khi áp dụng cho production.

Không phải dự án nào cũng cần bốn cụm hạ tầng hoàn toàn riêng. Môi trường có thể dùng chung một cluster nhưng phải tách namespace, danh tính, dữ liệu, network policy và quyền quản trị phù hợp. Mức cô lập cần dựa trên tác động nếu một thử nghiệm gây lỗi hoặc truy cập nhầm tài nguyên.

## 3. Development — môi trường phát triển

Môi trường development phục vụ việc xây dựng và thử thay đổi trong quá trình lập trình. Nó thường có vòng phản hồi ngắn, dễ reset và cho phép thử nghiệm thường xuyên.

Các hoạt động thường diễn ra ở đây:

- Chạy ứng dụng ở chế độ debug hoặc hot reload.
- Kiểm tra chức năng mới và sửa lỗi theo từng thay đổi nhỏ.
- Chạy unit test, kiểm tra component và thử tích hợp với dịch vụ giả lập.
- Thử schema, migration và cấu hình trước khi tạo bản build dùng chung.
- Kiểm tra log, exception và hành vi của ứng dụng trong điều kiện phát triển.

Development có thể nằm trên máy cá nhân, container cục bộ, môi trường dùng chung của nhóm hoặc một môi trường cloud tạm thời. Dù ở đâu, môi trường này cần được tạo và làm mới dễ dàng. Script khởi tạo, container image và file cấu hình mẫu giúp nhiều lập trình viên có điều kiện làm việc gần nhau.

Một số nguyên tắc quan trọng:

- Dùng dữ liệu giả lập hoặc dữ liệu tổng hợp; không sao chép tùy tiện dữ liệu production về máy cá nhân.
- Dùng credential riêng cho development, giới hạn quyền và phạm vi tài nguyên.
- Không đặt secret thật trong repository hoặc file mẫu.
- Cho phép reset database và queue mà không ảnh hưởng nhóm khác.
- Ghi rõ các khác biệt có chủ đích, ví dụ dùng mock payment gateway hoặc mail sink thay vì dịch vụ thật.
- Giữ phiên bản runtime và dependency đủ gần với môi trường sẽ triển khai.

Development tối ưu cho tốc độ phản hồi, nhưng không thể là bằng chứng duy nhất cho khả năng vận hành. Một ứng dụng chạy trên laptop có thể dùng quyền rộng, network mở và database cục bộ khác xa production.

## 4. Testing — môi trường kiểm thử

Môi trường testing dùng để xác minh ứng dụng và các thành phần tích hợp hoạt động theo yêu cầu. Môi trường này thường được kiểm soát chặt hơn development để kết quả kiểm thử có thể lặp lại và so sánh.

Các loại kiểm thử có thể được thực hiện trong một hoặc nhiều môi trường testing:

| Loại kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Unit và component | Xác minh logic ở phạm vi nhỏ | Quy tắc tính phí, kiểm tra validation |
| Integration | Kiểm tra tương tác giữa các thành phần | API kết nối database hoặc message broker |
| System và end-to-end | Kiểm tra hành trình hoàn chỉnh | Đăng nhập, đặt hàng và xác nhận giao dịch |
| Regression | Đảm bảo chức năng cũ không bị hỏng | Chạy lại bộ kiểm thử quan trọng sau thay đổi |
| Performance | Đo độ trễ, thông lượng và mức dùng tài nguyên | Tăng tải theo kịch bản đã xác định |
| Security | Tìm cấu hình yếu và lỗ hổng | Kiểm tra quyền, dependency và bề mặt API |
| Compatibility | Kiểm tra phiên bản và nền tảng được hỗ trợ | Runtime, browser, hệ điều hành hoặc schema |

Testing cần dữ liệu có thể kiểm soát. Dữ liệu thử nên có cấu trúc, khối lượng và trường hợp biên phù hợp với mục tiêu kiểm thử. Cần quản lý dữ liệu giữa các lần chạy: tạo mới, seed, reset hoặc dùng fixture có phiên bản. Nếu các test dùng chung tài khoản hay bản ghi có trạng thái thay đổi, kết quả có thể phụ thuộc thứ tự chạy và trở nên không ổn định.

Với kiểm thử tích hợp, có thể dùng service thật trong môi trường cô lập, container phụ trợ hoặc test double. Lựa chọn này cần được ghi nhận vì mock không thể phát hiện mọi khác biệt về giao thức, hiệu năng, quyền và hành vi của dịch vụ thật.

Testing phải có kết quả có thể đánh giá: test nào chạy, phiên bản artifact nào được kiểm tra, dữ liệu nào được dùng, tỷ lệ pass/fail và lỗi nào còn mở. Một dòng chữ “tests passed” không đủ nếu không biết bộ kiểm thử và phiên bản đã chạy.

## 5. Pre-production hoặc staging — môi trường tiền sản xuất

Pre-production (thường gọi là staging) mô phỏng điều kiện production để diễn tập lần triển khai trước khi phát hành thật. Đây là nơi kiểm tra sự phối hợp giữa artifact, cấu hình, hạ tầng, dữ liệu và quy trình vận hành.

Mục tiêu chính gồm:

- Xác minh đúng artifact dự kiến phát hành có thể khởi động trong môi trường gần production.
- Kiểm tra cấu hình theo môi trường, secret reference, quyền và kết nối phụ thuộc.
- Diễn tập migration, backup, rollout, smoke test và rollback.
- Kiểm tra health check, readiness, logging, metric, tracing và cảnh báo.
- Xác nhận quy trình vận hành, runbook và phân quyền có thể thực hiện được.
- Phát hiện khác biệt về hiệu năng hoặc tương thích mà testing thông thường chưa bao phủ.

Staging nên gần production về các thuộc tính ảnh hưởng đến kết quả: phiên bản hệ điều hành và runtime, cách đóng gói, kiến trúc mạng, chính sách bảo mật, service topology, loại database, cơ chế lưu trữ và cách triển khai. Không nhất thiết phải có cùng quy mô hoặc dữ liệu thật, nhưng mọi khác biệt phải được hiểu và đánh giá.

Ví dụ, nếu production dùng PostgreSQL với replication và connection pooling, còn staging chỉ dùng một database SQLite đơn giản, staging có thể không phát hiện vấn đề về transaction, lock, query planner hoặc connection limit. Tương tự, nếu production dùng TLS termination ở ingress nhưng staging gọi thẳng ứng dụng qua HTTP, lỗi redirect, cookie secure hoặc certificate có thể bị bỏ sót.

Staging không phải bản sao hoàn hảo của production. Nó là môi trường đại diện đủ tốt cho những rủi ro mà đội ngũ muốn kiểm tra. Cần liệt kê rõ khác biệt như số replica, kích thước dữ liệu, loại instance, quota, tích hợp ngoài và chính sách backup.

### Kiểm soát dữ liệu và tích hợp trong staging

Dữ liệu staging có thể được tạo tổng hợp, sinh từ fixture hoặc lấy từ bản sao đã xử lý an toàn. Nếu cần dữ liệu gần thực tế để kiểm thử, phải loại bỏ hoặc biến đổi thông tin nhạy cảm và kiểm soát quyền truy cập. Không để staging gửi email, SMS, thanh toán hoặc webhook đến khách hàng thật ngoài ý muốn.

Có thể dùng sandbox account, fake gateway, mail sink và endpoint thử nghiệm cho các tích hợp bên ngoài. Cần đánh dấu rõ môi trường và credential để tránh nhầm lẫn với production. Một test giao dịch thành công trên sandbox chỉ chứng minh luồng thử nghiệm hoạt động với sandbox, chưa chứng minh tài khoản hoặc cấu hình production hợp lệ.

## 6. Production — môi trường sản xuất

Production là môi trường cung cấp ứng dụng và dữ liệu cho người dùng hoặc quy trình kinh doanh thật. Mọi thay đổi tại đây có thể ảnh hưởng trực tiếp đến tính sẵn sàng, tính toàn vẹn dữ liệu, bảo mật, chi phí và uy tín dịch vụ.

Production cần các kiểm soát nghiêm ngặt hơn:

- Quyền triển khai theo nguyên tắc least privilege và có audit.
- Artifact có nguồn gốc, phiên bản và tính toàn vẹn xác minh được.
- Cấu hình và secret được quản lý riêng, có kiểm soát truy cập và rotation.
- Backup, replication, retention và phương án phục hồi phù hợp với mục tiêu RPO/RTO.
- Health check, monitoring, alerting, log và trace đủ để phát hiện sự cố.
- Rollout theo chiến lược giảm rủi ro và có điều kiện dừng rõ ràng.
- Migration dữ liệu có kế hoạch tương thích, kiểm tra và phục hồi.
- Runbook, người trực và kênh xử lý sự cố được xác định.
- Theo dõi tác động đến người dùng và chỉ số nghiệp vụ sau phát hành.

Thay đổi production cần có bằng chứng đã qua các bước kiểm tra phù hợp. Mức phê duyệt có thể phụ thuộc độ rủi ro: thay đổi nội dung tĩnh nhỏ có thể theo quy trình tự động, trong khi migration dữ liệu lớn hoặc thay đổi mạng có thể cần đánh giá và thời điểm triển khai riêng.

Không nên dùng production như nơi thử cấu hình hoặc dữ liệu tùy tiện. Các thao tác chẩn đoán cũng cần giới hạn tác động, tránh truy vấn nặng, ghi dữ liệu thử hoặc thay đổi quyền ngoài kế hoạch.

## 7. So sánh vai trò của bốn môi trường

| Khía cạnh | Development | Testing | Pre-production / Staging | Production |
|---|---|---|---|---|
| Mục tiêu | Phát triển và phản hồi nhanh | Xác minh yêu cầu và tích hợp | Diễn tập phát hành gần thực tế | Phục vụ người dùng thật |
| Người sử dụng chính | Lập trình viên | QA, developer, automation | Release, platform, SRE, QA | Người dùng và đội vận hành |
| Dữ liệu | Mock, synthetic, dữ liệu cục bộ | Fixture và dữ liệu kiểm soát | Dữ liệu tổng hợp hoặc đã xử lý | Dữ liệu nghiệp vụ thật |
| Quyền thay đổi | Linh hoạt trong phạm vi cá nhân/nhóm | Có kiểm soát để giữ test ổn định | Hạn chế theo quy trình release | Chặt chẽ, audit và least privilege |
| Tần suất triển khai | Rất thường xuyên | Theo build hoặc test cycle | Theo candidate phát hành | Theo lịch hoặc quy trình release |
| Độ giống production | Đủ cho phát triển | Theo mục tiêu test | Cao ở các thuộc tính quan trọng | Môi trường vận hành thực |
| Tiêu chí hoàn thành | Chức năng phát triển chạy được | Bộ test yêu cầu đạt | Diễn tập và release gate đạt | Ổn định, an toàn và đạt mục tiêu dịch vụ |

Ranh giới giữa testing và staging có thể khác nhau giữa tổ chức. Một số đội có nhiều testing environment theo loại test; một số đội gọi môi trường tích hợp cuối cùng là staging. Điều quan trọng là định nghĩa rõ mục đích, dữ liệu, quyền và tiêu chí pass của từng môi trường.

## 8. Promotion — đưa cùng một artifact qua các môi trường

Một quy trình phát hành đáng tin cậy thường tạo artifact một lần rồi promotion artifact đó qua các môi trường. Ví dụ:

```mermaid
flowchart TD
    A["Commit và build"] --> B["Artifact có version và digest"]
    B --> C["Deploy Development"]
    C --> D["Kiểm tra chức năng ban đầu"]
    D --> E["Deploy Testing"]
    E --> F["Integration, regression, security và performance test"]
    F --> G["Deploy Pre-production"]
    G --> H["Diễn tập rollout, migration và rollback"]
    H --> I{"Release gates đạt?"}
    I -- "Không" --> J["Sửa lỗi hoặc loại candidate"]
    I -- "Có" --> K["Phê duyệt promotion"]
    K --> L["Deploy Production"]
    L --> M["Smoke test và theo dõi sau phát hành"]
```

Tạo lại artifact riêng cho từng môi trường có thể làm nội dung build khác nhau dù cùng một commit. Khi đó, kết quả testing không còn chắc chắn áp dụng cho artifact production. Thay vào đó, giữ nguyên artifact và truyền cấu hình phù hợp cho môi trường đích.

Mỗi lần promotion nên lưu:

- Artifact name, version, digest hoặc immutable identifier.
- Commit và build pipeline đã tạo artifact.
- Môi trường nguồn và đích.
- Config revision và phiên bản schema tương ứng.
- Kết quả test, smoke test và release gate.
- Thời điểm, người hoặc quy trình phê duyệt.
- Kết quả deploy và xác minh sau deploy.

Nếu một candidate bị lỗi ở staging, sửa mã và tạo artifact mới; candidate mới phải chạy lại các bước kiểm tra cần thiết. Không sửa trực tiếp file binary trong môi trường đích vì sẽ làm mất tính xác định của artifact.

## 9. Giữ môi trường nhất quán và kiểm soát drift

**Environment drift** là tình trạng các môi trường hoặc các instance trong cùng một môi trường dần khác nhau ngoài dự kiến. Drift có thể xuất hiện do sửa tay trên máy chủ, cập nhật package không qua pipeline, khác phiên bản runtime, thay đổi firewall, secret không đồng bộ hoặc cấu hình bị ghi đè.

Một số hậu quả:

- Ứng dụng chạy ở staging nhưng lỗi khi deploy production.
- Chỉ một replica nhận traffic bị lỗi do khác config.
- Rollback không tái lập được vì môi trường đã thay đổi ngoài bản ghi.
- Sự cố khó tái hiện vì không biết chính xác trạng thái hệ thống trước phát hành.

Có thể giảm drift bằng các biện pháp:

1. Quản lý hạ tầng bằng code hoặc cấu hình có phiên bản.
2. Dùng pipeline để triển khai và thay đổi cấu hình theo quy trình nhất quán.
3. Ghi nhận phiên bản runtime, package, image và config revision.
4. Hạn chế thao tác sửa tay; nếu cần emergency change, phải ghi nhận và đưa thay đổi trở lại nguồn quản lý chuẩn.
5. Chạy kiểm tra định kỳ để phát hiện sai khác về cấu hình và tài nguyên.
6. Dùng immutable infrastructure hoặc thay thế instance khi cần thay đổi nền tảng.
7. Chuẩn hóa cách cấp secret và quyền theo từng môi trường.

Không cần làm mọi môi trường giống nhau tuyệt đối. Production có thể có nhiều replica, dữ liệu lớn và chính sách bảo mật chặt hơn. Cần phân biệt khác biệt được thiết kế có chủ đích với drift không được kiểm soát.

## 10. Cô lập quyền, dữ liệu và phụ thuộc giữa các môi trường

Tên môi trường trong biến `ENV=staging` không tự tạo ra ranh giới bảo mật. Cô lập cần được thực hiện ở các lớp thực tế:

- **Identity:** tài khoản service, role, workload identity và token riêng theo môi trường.
- **Network:** subnet, security group, firewall, network policy và DNS phù hợp.
- **Data:** database, schema, bucket, queue và namespace riêng hoặc có chính sách cách ly rõ ràng.
- **Secrets:** secret path, key, certificate và quyền đọc riêng.
- **Compute:** cluster, namespace, account hoặc quota riêng tùy mức rủi ro.
- **Access:** nhóm người dùng, quyền deploy, quyền xem log và quyền quản trị.
- **External integrations:** sandbox endpoint và credential riêng để tránh gửi tác động thử nghiệm ra ngoài.

Một lỗi phổ biến là staging dùng chung database hoặc message queue với production để tiết kiệm chi phí. Test có thể xóa bản ghi thật, gửi thông điệp vào consumer thật hoặc làm tăng tải hệ thống đang phục vụ khách hàng. Nếu không thể tách hoàn toàn, phải có cơ chế cách ly dữ liệu, quyền và topic/schema được thiết kế rõ ràng; không dùng chung tài nguyên nhạy cảm theo mặc định.

## 11. Tiêu chí promotion giữa các môi trường

Promotion không chỉ là sao chép artifact sang môi trường kế tiếp. Mỗi bước cần điều kiện đủ để chứng minh candidate phù hợp với mức rủi ro tiếp theo.

| Chặng | Bằng chứng nên có trước khi promotion |
|---|---|
| Development → Testing | Build thành công, unit/component test đạt, cấu hình mẫu hợp lệ |
| Testing → Pre-production | Integration/regression test đạt, lỗi nghiêm trọng đã xử lý, artifact và digest xác định |
| Pre-production → Production | Smoke test, migration rehearsal, rollout/rollback rehearsal, security và operational checks đạt |
| Sau production deploy | Readiness, smoke test, error/latency guardrails và chỉ số nghiệp vụ không vượt ngưỡng |

Các release gate cần được định nghĩa trước: điều kiện pass, điều kiện fail, ai có quyền quyết định và bằng chứng nào được lưu. Nếu test thất bại, candidate không được promotion cho đến khi lỗi được xử lý hoặc có quyết định chấp nhận rủi ro được ghi nhận theo quy trình.

Với thay đổi có rủi ro cao, có thể yêu cầu canary, giới hạn nhóm người dùng hoặc thời gian quan sát dài hơn. Với thay đổi khẩn cấp, quy trình có thể rút gọn nhưng vẫn cần kiểm soát quyền, ghi nhận quyết định và kiểm tra sau phát hành.

## 12. Checklist thiết kế và vận hành môi trường đích

Trước khi dùng một môi trường trong quy trình phát hành, hãy xác nhận:

- [ ] Mục đích của môi trường và nhóm chịu trách nhiệm được định nghĩa rõ.
- [ ] Phiên bản hệ điều hành, runtime và các dependency quan trọng được ghi nhận.
- [ ] Cấu hình được tách khỏi artifact và có revision.
- [ ] Identity, quyền truy cập và secret được phân tách theo môi trường.
- [ ] Database, queue, storage và tích hợp ngoài được cô lập phù hợp.
- [ ] Dữ liệu test được kiểm soát, reset hoặc xử lý an toàn.
- [ ] Mức độ tương đồng với production đáp ứng mục tiêu kiểm thử.
- [ ] Khác biệt có chủ đích giữa staging và production được ghi lại.
- [ ] Artifact được promotion nhất quán và có thể truy xuất nguồn gốc.
- [ ] Release gate, người phê duyệt và điều kiện dừng được xác định.
- [ ] Log, metric, trace, backup và runbook sẵn sàng theo vai trò môi trường.
- [ ] Drift được phát hiện và xử lý qua quy trình có kiểm soát.

Mỗi môi trường đảm nhiệm một phần khác nhau trong việc giảm rủi ro phát hành. Development hỗ trợ xây dựng nhanh, testing xác minh hành vi, pre-production diễn tập điều kiện vận hành gần thực tế và production phục vụ người dùng thật với mức kiểm soát cao nhất. Khi mục đích, dữ liệu, quyền, cấu hình và tiêu chí promotion được định nghĩa rõ, đội ngũ có thể đưa cùng một artifact qua các bước kiểm chứng có thể lặp lại và biết được bằng chứng nào cho phép phát hành tiếp.

