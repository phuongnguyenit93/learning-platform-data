# Chuẩn bị môi trường khi chạy offline hoặc mạng bị giới hạn

Một đợt kiểm thử có thể phải chạy trong môi trường không có Internet, mạng nội bộ bị giới hạn, kết nối chập chờn hoặc chỉ cho phép truy cập một số dịch vụ được phê duyệt. Các tình huống này thường gặp ở mạng doanh nghiệp, phòng lab, hệ thống tách biệt, runner CI đặt trong mạng riêng hoặc nơi cần kiểm soát chặt việc truyền dữ liệu ra ngoài.

Khi đó, việc chuẩn bị môi trường cần được thực hiện trước khi bắt đầu test. Nhóm phải biết những thành phần nào cần tải hoặc đồng bộ, phiên bản nào được phép sử dụng, cách xác minh tính toàn vẹn và nguồn gốc artifact, dịch vụ phụ thuộc nào có thể chạy nội bộ, dữ liệu nào cần chuẩn bị và giới hạn nào ảnh hưởng tới phạm vi kiểm thử. Mục tiêu là tạo được môi trường **đầy đủ, nhất quán, có thể tái lập và có bằng chứng truy vết**, ngay cả khi không thể tải dependency hoặc gọi dịch vụ bên ngoài trong lúc chạy.

## 1. Phân biệt offline và mạng bị giới hạn

Hai tình huống này có liên quan nhưng không giống nhau. Cần xác định chính xác mức kết nối trước khi thiết kế cách chuẩn bị.

| Tình huống | Đặc điểm | Cách chuẩn bị thường dùng |
| --- | --- | --- |
| Offline hoàn toàn | Máy hoặc mạng chạy test không có đường kết nối tới Internet hay mạng bên ngoài | Chuẩn bị trước toàn bộ artifact, package, image, dữ liệu và tài liệu; chuyển qua kênh được kiểm soát |
| Air-gapped | Mạng được tách biệt vật lý hoặc logic khỏi mạng khác theo chính sách bảo mật | Quy trình nhập/xuất dữ liệu có kiểm soát, vùng trung chuyển, kiểm tra và phê duyệt artifact |
| Mạng nội bộ giới hạn | Chỉ truy cập được registry, mirror, repository hoặc endpoint trong allowlist | Cấu hình proxy, DNS, firewall và mirror nội bộ |
| Kết nối chập chờn | Có thể truy cập mạng nhưng độ ổn định hoặc băng thông không bảo đảm | Cache, retry có giới hạn, tải trước và kiểm tra khả năng phục hồi |
| Chỉ cho phép một chiều | Có thể nhận artifact từ vùng trung chuyển nhưng không được gửi ngược dữ liệu | Chuẩn bị gói đầu vào và báo cáo theo quy trình xuất dữ liệu đã được cho phép |

Không nên mặc định “offline” chỉ có nghĩa là Internet bị chặn. Môi trường có thể vẫn truy cập được DNS, package mirror hoặc registry nội bộ. Ngược lại, một mạng có proxy vẫn có thể không cho phép một số endpoint hoặc giao thức. Cần lập danh sách kết nối thực sự cần thiết và xác nhận với người quản lý mạng trước khi chọn giải pháp.

## 2. Lập danh mục mọi dependency trước khi ngắt mạng

Việc quan trọng nhất là xác định những gì test cần trước khi chuyển vào mạng giới hạn. Một dependency bị bỏ sót có thể khiến cả suite dừng giữa chừng hoặc tạo ra kết quả `BLOCKED` khó phân tích.

Danh mục nên bao gồm:

- **Source và artifact ứng dụng:** repository snapshot, package, binary, image, build output và các submodule cần thiết.
- **Dependency phát triển:** thư viện runtime, package manager, compiler, SDK, plugin build, test framework và browser driver.
- **Container và hệ điều hành:** base image, service image, OS package, runtime image và image cho công cụ hỗ trợ.
- **Dữ liệu và schema:** migration, seed, fixture, file mẫu, schema registry export và dữ liệu kiểm thử tổng hợp.
- **Dịch vụ phụ thuộc:** database, cache, message broker, identity provider, mail server, object storage, simulator và stub.
- **Công cụ vận hành:** test runner, report converter, log collector, trace collector, CLI và script provisioning.
- **Trust material:** certificate CA, certificate nội bộ, public key, checksum, chữ ký số và metadata nguồn gốc artifact.
- **Tài liệu:** hướng dẫn cài đặt, cấu hình, runbook, lệnh chạy, quy trình khôi phục và danh sách phiên bản tương thích.

Mỗi dependency cần có tên, phiên bản, nguồn, checksum hoặc digest, người/nhóm sở hữu và cách đưa vào môi trường. Ghi rõ dependency bắt buộc và dependency tùy chọn để có thể đánh giá tác động khi một thành phần không sẵn có.

Ví dụ bảng kiểm kê:

| Dependency | Phiên bản | Nguồn chuẩn | Bằng chứng cần lưu | Bắt buộc? |
| --- | --- | --- | --- | --- |
| Runtime ứng dụng | Phiên bản đã khóa trong dự án | Internal artifact repository | Package digest và nguồn phát hành | Có |
| Thư viện test | Theo lockfile | Package mirror nội bộ | Lockfile và checksum | Có |
| PostgreSQL image | Tag và digest đã duyệt | Internal container registry | Image digest và signature nếu có | Có |
| Browser/driver | Cặp phiên bản tương thích | Internal tools repository | Version manifest và checksum | Tùy suite |
| Payment simulator | Phiên bản phù hợp contract | Internal artifact repository | Digest, config và test data profile | Tùy suite |

Không dùng tag thay đổi theo thời gian như `latest` làm định danh duy nhất cho dependency. Hãy khóa phiên bản cụ thể và, với container image, ghi digest để biết chính xác image nào được sử dụng.

## 3. Chuẩn bị dependency bằng cache và mirror nội bộ

Nếu mạng vẫn cho phép truy cập một số hệ thống nội bộ, cách thuận tiện là duy trì package mirror, artifact repository hoặc container registry nội bộ. Các runner lấy dependency từ nguồn nội bộ thay vì truy cập Internet trong mỗi lần chạy.

### Package manager và dependency cache

Mỗi ngôn ngữ hoặc công cụ có cơ chế lưu dependency riêng. Nhóm cần cấu hình nguồn package nội bộ, khóa phiên bản và bảo đảm cache chứa toàn bộ dependency bắc cầu cần thiết.

Ví dụ cấu hình tổng quát:

```text
Project lockfile
      |
      v
Internal package mirror
      |
      v
Runner cache / local package store
      |
      v
Build and test without external network
```

Cache chỉ là bản sao phục vụ hiệu năng; không phải nguồn chân lý về dependency. Lockfile hoặc manifest đã duyệt mới xác định phiên bản cần dùng. Khi cache miss, runner offline phải báo dependency chưa có thay vì tự chọn phiên bản gần nhất.

### Container registry nội bộ

Nếu test dùng Docker hoặc container, cần đồng bộ toàn bộ image cần thiết, bao gồm base image và image phụ thuộc. Ghi digest, architecture/platform và nguồn image. Kiểm tra image đã có trên runner trước khi tắt mạng; không chỉ kiểm tra image chính mà bỏ sót database, broker, browser hoặc service simulator.

### Khi không có mirror

Có thể tạo gói dependency ngoại tuyến trên một máy hoặc vùng có quyền truy cập, sau đó chuyển vào môi trường đích qua quy trình được phép. Gói phải đi kèm manifest, checksum và tài liệu cài đặt. Với package manager hỗ trợ chế độ offline, cần kiểm tra trước rằng cache hoặc bundle chứa cả dependency bắc cầu và plugin cần thiết.

Không nên tải dependency thủ công ngay trên runner kiểm thử rồi không lưu dấu vết. Cách đó làm các lần chạy khó tái lập và không giải thích được package đến từ nguồn nào.

## 4. Tạo gói chuyển giao artifact ngoại tuyến

Trong môi trường air-gapped, artifact thường được chuyển qua một vùng trung chuyển. Gói chuyển giao cần có cấu trúc và manifest rõ ràng để người nhận có thể xác minh trước khi cài đặt.

Một gói ví dụ:

```text
offline-test-bundle/
  manifest.yml
  checksums.txt
  signatures/
  application/
  packages/
  container-images/
  test-tools/
  database/
    migrations/
    seed/
  fixtures/
  configuration-templates/
  documentation/
```

Manifest nên ghi:

- Mã bundle và ngày tạo.
- Commit hoặc release được kiểm thử.
- Tên, phiên bản, nguồn và digest của từng artifact.
- Nền tảng hoặc kiến trúc CPU tương thích.
- Danh sách dependency bắt buộc và tùy chọn.
- Phiên bản schema, migration và fixture.
- Người/nhóm tạo, người/nhóm phê duyệt và trạng thái xác minh.
- Hướng dẫn cài đặt, kiểm tra và gỡ bỏ.

Bundle cần được tạo từ nguồn có thể truy vết. Sau khi đóng gói, tính checksum hoặc digest và ký manifest nếu quy trình của tổ chức yêu cầu. Ở phía nhận, xác minh chữ ký và checksum trước khi giải nén hoặc cài đặt. Nếu checksum không khớp, chữ ký không hợp lệ hoặc manifest không rõ nguồn, dừng quy trình và xử lý theo chính sách quản lý artifact.

Checksum giúp phát hiện thay đổi ngoài dự kiến trong quá trình lưu trữ hoặc truyền tải. Chữ ký số giúp xác minh nguồn phát hành và tính xác thực khi có khóa tin cậy. Hai cơ chế này có mục đích khác nhau và nên được sử dụng theo yêu cầu của tổ chức.

## 5. Khóa phiên bản và bảo đảm tính tái lập

Môi trường offline dễ gặp vấn đề khi một package đã biến mất khỏi cache, một tag image được cập nhật hoặc công cụ build tự tải plugin mới. Vì vậy, mọi dependency ảnh hưởng tới kết quả cần được khóa phiên bản và lưu lại.

Các biện pháp thường dùng:

- Commit lockfile và kiểm tra lockfile không tự thay đổi trong pipeline.
- Khóa phiên bản runtime, compiler, SDK, test framework và plugin build.
- Dùng container image theo digest thay vì chỉ theo tag.
- Lưu manifest dependency cùng build hoặc release artifact.
- Dùng cấu hình package manager trỏ tới nguồn nội bộ được phép.
- Tắt chế độ tự động cập nhật dependency trong lần chạy cần tái lập.
- Ghi phiên bản OS package và công cụ hệ thống nếu chúng ảnh hưởng tới test.
- Lưu script provisioning và phiên bản của script.

Ví dụ, một lần chạy test nên ghi nhận `commit`, image digest của runner, phiên bản runtime, lockfile hash và phiên bản database image. Khi test fail ở lần sau, nhóm có thể so sánh các giá trị này để biết môi trường đã thay đổi ở đâu.

## 6. Chuẩn bị dữ liệu và database khi không thể kết nối nguồn ngoài

Dữ liệu cần được chuẩn bị trước hoặc được tạo từ các fixture nằm sẵn trong môi trường. Cần bảo đảm dữ liệu đủ để thực hiện test nhưng không mang theo dữ liệu thật không cần thiết.

### Database và migration

- Đóng gói schema và migration đúng phiên bản.
- Kiểm tra thứ tự migration và khả năng áp dụng trên database trống hoặc snapshot đã định.
- Chuẩn bị seed có thể chạy lặp an toàn hoặc có quy trình reset rõ ràng.
- Xác định encoding, collation, timezone, extension và cấu hình database cần thiết.
- Lưu phiên bản database server và image digest.
- Kiểm tra backup/restore nếu suite cần khởi tạo dữ liệu lớn.

### Test data và fixture

Fixture nên được tạo từ dữ liệu tổng hợp, có ID ổn định và được phiên bản hóa. Nếu test cần dữ liệu nhạy cảm để mô phỏng trường hợp thực tế, chỉ dùng dữ liệu đã được xử lý theo chính sách được phê duyệt. Không đưa token, mật khẩu hoặc thông tin cá nhân thật vào bundle offline.

Với test chạy song song, tạo namespace, tenant hoặc database riêng theo run ID. Nếu dùng một snapshot chung, cần quy định rõ test nào được đọc, test nào được ghi và cách hoàn nguyên trạng thái.

### Đồng bộ dữ liệu có kiểm soát

Nếu phải nhập dữ liệu từ vùng khác, manifest cần ghi nguồn, thời điểm tạo, phiên bản schema, quy trình ẩn danh và checksum. Sau khi nhập, kiểm tra số lượng bản ghi, ràng buộc tham chiếu và một số invariant nghiệp vụ trước khi chạy suite.

## 7. Thay thế dịch vụ bên ngoài bằng simulator, stub hoặc sandbox

Một môi trường offline không thể gọi trực tiếp nhà cung cấp bên ngoài. Tùy mục tiêu, nhóm có thể sử dụng fake, stub, simulator hoặc một sandbox nội bộ đã được chuẩn bị trước.

| Cách thay thế | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| Fake | Cần mô phỏng hành vi đơn giản trong test code | Không xác minh giao thức hoặc triển khai thật |
| Stub server | Cần trả response cố định hoặc theo kịch bản | Không mô phỏng đầy đủ trạng thái và lỗi của hệ thống ngoài |
| Simulator | Cần mô phỏng nhiều trạng thái, callback, timeout hoặc event | Chỉ chính xác trong phạm vi kịch bản được xây dựng |
| Sandbox nội bộ đã đồng bộ | Cần kiểm tra gần hơn với contract của nhà cung cấp | Có thể không có dữ liệu, cấu hình hoặc cập nhật mới nhất |

Ví dụ, test thanh toán có thể dùng payment simulator để tạo callback thành công, thất bại, timeout và callback lặp. Simulator cần hỗ trợ các response và schema mà ứng dụng đang kỳ vọng. Contract test có thể xác minh mapping request/response dựa trên tài liệu hoặc contract đã được phê duyệt.

Kết quả từ simulator chứng minh ứng dụng xử lý đúng các kịch bản đã mô phỏng. Nó không chứng minh kết nối Internet, chứng thực TLS, quota hoặc trạng thái dịch vụ thật của nhà cung cấp đang hoạt động. Phần xác minh đó cần được thực hiện ở môi trường có kết nối phù hợp, thường là integration hoặc staging.

## 8. Chuẩn bị cấu hình mạng nội bộ, proxy và certificate

Với mạng bị giới hạn nhưng vẫn có một số kết nối, cần lập danh sách endpoint, cổng và giao thức thực sự cần thiết. Danh sách này nên được phối hợp với nhóm quản trị mạng và bảo mật.

Những yếu tố cần xác minh gồm:

- DNS nội bộ phân giải đúng hostname của package mirror, registry và service.
- Proxy được cấu hình cho đúng công cụ; các biến proxy không bị bỏ qua trong container hoặc subprocess.
- Allowlist chứa endpoint và port cần thiết, không mở rộng tùy tiện.
- Certificate CA nội bộ được cài đúng trust store của OS, runtime, package manager và container.
- Đồng hồ hệ thống đồng bộ để TLS, token và timestamp hoạt động đúng.
- Routing giữa runner và database, broker, artifact repository được xác nhận.
- Secret reference và service identity có quyền tối thiểu cần thiết.

Không tắt xác minh TLS hoặc bỏ qua certificate check chỉ để làm cho lệnh tải package chạy được. Nếu có lỗi chứng chỉ, xác định đúng CA, chain, hostname và trust store cần cấu hình. Tương tự, không nên đưa mật khẩu proxy hoặc token vào command line, log hoặc manifest có thể chia sẻ.

## 9. Chuẩn bị runner CI chạy offline

Runner offline cần có khả năng lấy source, build, chạy test và lưu report mà không phụ thuộc endpoint ngoài trong thời gian thực thi. Có thể chuẩn bị runner theo một trong hai cách: image runner đã được đóng gói sẵn hoặc provisioning từ bundle đã được xác minh.

Một quy trình chuẩn bị điển hình:

1. Chọn runner image và nền tảng phù hợp với dự án.
2. Cài runtime, compiler, package manager, test framework và công cụ báo cáo từ nguồn nội bộ hoặc bundle.
3. Đồng bộ dependency theo lockfile và xác nhận cache đầy đủ.
4. Nạp container image của database, broker, browser và simulator cần thiết.
5. Cấu hình DNS, proxy, certificate và quyền truy cập nội bộ.
6. Chuẩn bị fixture, seed, schema và dữ liệu test.
7. Chạy một preflight job để xác minh mọi dependency có thể được tìm thấy mà không cần truy cập mạng ngoài.
8. Chạy một bộ smoke test nhỏ, lưu report và so sánh kết quả với baseline.

Runner nên có phiên bản hoặc image digest cố định. Nếu runner được cập nhật, tạo phiên bản mới và chạy kiểm tra tương đương trước khi thay thế runner đang được sử dụng.

### Tránh phụ thuộc mạng ẩn

Một số công cụ có thể tự tải browser, plugin, schema hoặc binary khi lần đầu khởi chạy. Hãy xác định các hành vi này trong giai đoạn chuẩn bị và tải trước artifact tương ứng. Preflight nên chạy với chế độ mạng bị giới hạn thật sự để phát hiện dependency còn thiếu, thay vì chỉ kiểm tra trên máy vẫn có Internet.

## 10. Thiết kế test phù hợp với giới hạn mạng

Không phải test nào cũng có thể thực hiện đầy đủ khi offline. Cần phân loại test theo mức phụ thuộc mạng và xác định kết quả nào có thể kết luận.

| Nhóm test | Có thể chạy offline? | Điều kiện hoặc giới hạn |
| --- | --- | --- |
| Unit test | Thường có | Dependency đã được cài hoặc thay bằng test double |
| Component test | Có | Component và dependency cục bộ đã sẵn sàng |
| Contract test | Có | Contract/schema được lưu cục bộ và còn đúng phiên bản |
| Integration test nội bộ | Có | Tất cả service, database và broker cần thiết chạy trong mạng nội bộ |
| Test tích hợp nhà cung cấp bên ngoài | Có giới hạn | Dùng simulator hoặc sandbox mirror; không chứng minh kết nối thật |
| Test TLS/DNS/Internet connectivity | Không thể xác minh đầy đủ khi đường mạng tương ứng bị chặn | Cần môi trường có kết nối được phê duyệt |
| Test gửi email/SMS hoặc webhook thật | Có giới hạn | Dùng mail sink, simulator hoặc endpoint nội bộ |
| Performance test | Có thể, trong phạm vi môi trường | Kết quả phụ thuộc tài nguyên và không đại diện tải production nếu topology khác |

Nếu một test cần dịch vụ ngoài mà không có simulator tương đương, đánh dấu `BLOCKED` hoặc `NOT RUN` theo chính sách, kèm lý do và môi trường cần thiết để chạy. Không tự động đánh dấu `PASS` chỉ vì phần còn lại của suite đã chạy thành công.

## 11. Lưu bằng chứng và khả năng truy vết

Môi trường offline cần lưu bằng chứng cẩn thận vì việc tra cứu trực tuyến hoặc tải lại artifact có thể không khả thi sau lần chạy. Report nên chứa đủ thông tin để người khác tái lập hoặc điều tra.

Thông tin nên lưu:

- Run ID, job ID, thời gian bắt đầu/kết thúc và người hoặc pipeline khởi chạy.
- Commit, build ID, artifact digest và bundle ID.
- Phiên bản runner, OS, runtime, test framework và package lockfile hash.
- Phiên bản container image, database schema, migration và fixture.
- Cấu hình mạng liên quan như proxy profile, registry/mirror và certificate bundle version; không lưu secret.
- Danh sách dependency được sử dụng và checksum/digest.
- Test đã chạy, test bị skip, blocked hoặc not run cùng lý do.
- Log, test report, trace nội bộ và kết quả kiểm tra tính toàn vẹn artifact.

Nếu không thể xuất report ra khỏi mạng, lưu artifact tại nơi nội bộ có chính sách retention phù hợp. Nếu có quy trình chuyển report ra vùng khác, chỉ xuất dữ liệu được phép và kiểm tra nội dung trước khi chuyển.

## 12. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra và xử lý |
| --- | --- | --- |
| Build báo thiếu package | Cache hoặc bundle chưa chứa dependency bắc cầu | Đối chiếu lockfile với manifest, bổ sung đúng phiên bản và xác minh checksum |
| Container không khởi động | Image chưa được nạp, sai architecture hoặc thiếu image phụ thuộc | Kiểm tra digest, platform và danh sách image trong bundle |
| Package manager vẫn cố truy cập Internet | Repository URL hoặc plugin chưa trỏ tới mirror/offline cache | Kiểm tra cấu hình công cụ và chạy lại trong chế độ network-restricted |
| Lỗi TLS khi truy cập mirror | CA chain hoặc trust store chưa đúng | Xác minh hostname, certificate chain và cài CA được phê duyệt |
| Test timeout khi gọi service | DNS, routing, port hoặc dependency chưa sẵn sàng | Kiểm tra kết nối nội bộ, health check và log service |
| Test fail do dữ liệu khác baseline | Seed/schema/fixture không đồng bộ | Kiểm tra version dữ liệu, migration và bước reset |
| Simulator trả response không phù hợp | Simulator lệch contract hoặc kịch bản | Đối chiếu schema, phiên bản contract và test fixture |
| Không thể tái lập lần chạy trước | Thiếu bundle ID, digest, config hoặc report | Bổ sung manifest và ghi nhận đầy đủ run context |

Khi mạng chập chờn, retry có giới hạn có thể giúp xử lý lỗi truyền tải tạm thời. Tuy nhiên, cần lưu attempt ban đầu và không để retry che khuất việc dependency chưa có hoặc nguồn package không hợp lệ. Khi offline hoàn toàn, không nên cấu hình retry cho một endpoint chắc chắn không thể truy cập; hãy phát hiện thiếu dependency ở bước preflight.

## 13. Ví dụ: dựng môi trường kiểm thử thanh toán trong mạng air-gapped

Giả sử nhóm cần chạy regression cho Payment service trong một phòng lab không có Internet. Bộ test cần runtime ứng dụng, thư viện test, PostgreSQL, message broker, payment simulator và fixture đơn hàng.

Nhóm thực hiện như sau:

1. Tạo manifest liệt kê commit, runtime, package, image database/broker, simulator, schema và fixture version.
2. Thu thập các artifact từ nguồn nội bộ đã duyệt, tạo bundle và tính checksum; ký manifest theo quy trình của tổ chức.
3. Chuyển bundle qua vùng trung chuyển được phép; phía nhận xác minh chữ ký, checksum và nội dung manifest.
4. Nạp image vào registry nội bộ hoặc container runtime của lab; cài package từ cache đã chuẩn bị.
5. Khởi tạo database từ migration và seed; khởi động broker và payment simulator.
6. Chạy preflight để xác minh service health, schema, event topic, simulator endpoint và dữ liệu ban đầu.
7. Chạy unit, component, contract và integration test trong mạng lab; lưu report, log và trace nội bộ.
8. Đối chiếu kết quả với baseline, ghi test bị blocked do thiếu kết nối nhà cung cấp thật và lưu bundle ID cùng artifact digest.

Trong ví dụ này, nhóm có thể kết luận logic xử lý callback và tương tác nội bộ giữa Payment service, database và broker đã đạt theo các test được chạy. Nhóm chưa thể kết luận kết nối TLS hoặc hành vi thực tế của nhà cung cấp thanh toán bên ngoài đã được xác minh nếu simulator là dependency duy nhất. Phần đó cần một lần kiểm tra riêng trong môi trường có kết nối được phê duyệt.

## 14. Checklist trước khi chạy offline

Trước khi bắt đầu, người vận hành có thể xác nhận:

- [ ] Đã xác định loại giới hạn mạng: offline, air-gapped, allowlist hay kết nối chập chờn.
- [ ] Đã kiểm kê source, package, tool, image, dữ liệu và dịch vụ phụ thuộc.
- [ ] Phiên bản dependency đã được khóa và có manifest.
- [ ] Package cache, mirror hoặc bundle chứa cả dependency bắc cầu.
- [ ] Container image có đúng digest và platform cần thiết.
- [ ] Checksum/chữ ký artifact đã được xác minh theo chính sách.
- [ ] Runtime, certificate, DNS, proxy và routing nội bộ đã sẵn sàng.
- [ ] Database schema, migration, seed và fixture đã được chuẩn bị.
- [ ] Simulator/stub có contract phù hợp và các giới hạn đã được ghi rõ.
- [ ] Runner có thể build và chạy test trong chế độ mạng bị giới hạn thực tế.
- [ ] Test không thể chạy offline được phân loại và có lý do rõ ràng.
- [ ] Report lưu bundle ID, run context, dependency digest và bằng chứng.
- [ ] Có quy trình cập nhật bundle, thu hồi artifact lỗi thời và khôi phục môi trường.

Chuẩn bị tốt cho môi trường offline hoặc mạng bị giới hạn bắt đầu từ việc biết chính xác test cần gì và kiểm soát nguồn gốc của từng dependency. Khi package, image, dữ liệu, cấu hình và bằng chứng được đóng gói có phiên bản, xác minh trước khi sử dụng và lưu cùng run ID, nhóm vẫn có thể tổ chức kiểm thử tái lập và truy vết được. Đồng thời, việc nêu rõ giới hạn của simulator và các test chưa thể chạy giúp báo cáo phản ánh đúng phạm vi đã được xác minh.
