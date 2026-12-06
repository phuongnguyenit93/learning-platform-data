# Kiểm tra độ tin cậy của agent trước khi triển khai

## 1. Vì sao Java agent cần được kiểm tra riêng?

Java agent được nạp vào cùng JVM với ứng dụng. Startup agent chạy qua tùy chọn -javaagent và thực thi premain trước main của ứng dụng. Agent có thể đăng ký ClassFileTransformer, quan sát class, thay đổi bytecode trong phạm vi Instrumentation API và tác động đến luồng thực thi của ứng dụng.

Vì agent chạy trong process của ứng dụng, cần xem nó như một thành phần mã thực thi có quyền rất cao. Một agent không đáng tin có thể đọc dữ liệu trong bộ nhớ, quan sát request, ghi log thông tin nhạy cảm, mở kết nối mạng, sửa bytecode hoặc làm JVM mất ổn định.

Trước khi triển khai, cần trả lời được:

- Ai phát hành agent và nguồn mã có được tổ chức phê duyệt không?
- File JAR có đúng là artifact đã được review và build từ nguồn đã duyệt không?
- Manifest, entry point, dependency và capability có đúng với mục đích không?
- Agent có tương thích JDK, framework và môi trường production không?
- Agent chạy với quyền nào, có thể tiếp cận dữ liệu nào và có cơ chế rollback không?

Tên file, tên package hoặc việc agent khởi chạy thành công không chứng minh được độ tin cậy.

## 2. Mô hình kiểm tra nhiều lớp

Một quy trình kiểm tra tốt kết hợp nhiều loại bằng chứng:

| Lớp kiểm tra | Câu hỏi chính | Bằng chứng |
| --- | --- | --- |
| Nguồn và người phát hành | Ai chịu trách nhiệm cho agent? | Repository, release, người review, quy trình phê duyệt |
| Nguồn gốc artifact | JAR có đúng artifact được phát hành? | SHA-256 digest, build provenance, release metadata |
| Chữ ký | JAR có bị thay đổi sau khi ký và chữ ký thuộc signer nào? | JAR signature, certificate chain, signer fingerprint |
| Nội dung | Agent có thực hiện đúng chức năng đã công bố? | Manifest, class list, dependency inventory, code review |
| Runtime | Agent có phù hợp với JDK và ứng dụng? | Compatibility test, startup test, load test |
| Quyền và vận hành | Agent có bị giới hạn và có thể rollback? | OS permissions, deployment policy, monitoring, rollback plan |

Không có một phép kiểm tra đơn lẻ nào thay thế được toàn bộ các lớp trên. Ví dụ, digest khớp không chứng minh tác giả đáng tin; chữ ký hợp lệ không chứng minh logic agent an toàn; test thành công không chứng minh artifact production giống artifact đã test nếu không kiểm tra digest.

## 3. Xác minh nguồn và người phát hành

Chỉ nhận agent từ nguồn phát hành được tổ chức phê duyệt:

- Repository hoặc package registry có chủ sở hữu rõ ràng.
- Release có version, changelog và ngày phát hành.
- Mã nguồn có review và lịch sử thay đổi truy vết được.
- Build được thực hiện trong pipeline có kiểm soát.
- Artifact có thông tin provenance hoặc attestation nếu tổ chức hỗ trợ.
- Dependency được khóa version và có inventory/SBOM để phục vụ rà soát.

Với agent của bên thứ ba, xác minh tổ chức phát hành, kênh tải xuống và tài liệu hỗ trợ. Tránh tải JAR từ mirror không rõ nguồn, file đính kèm email hoặc thư mục chia sẻ không có kiểm soát.

Nếu agent là mã nội bộ, gắn artifact với commit/tag đã review và build ID. Không build lại một cách không kiểm soát trên máy production rồi giả định kết quả tương đương artifact đã kiểm thử.

## 4. Kiểm tra SHA-256 digest

SHA-256 giúp nhận biết file có đúng từng byte so với artifact đã được phê duyệt hay không. Trên Windows PowerShell:

~~~powershell
Get-FileHash .\approved-agent.jar -Algorithm SHA256
~~~

Trên Linux:

~~~bash
sha256sum approved-agent.jar
~~~

Trên macOS:

~~~bash
shasum -a 256 approved-agent.jar
~~~

So sánh kết quả với digest lấy từ kênh phát hành đáng tin cậy, chẳng hạn release metadata được ký hoặc artifact repository đã xác thực.

Digest chỉ chứng minh hai file giống nhau nếu giá trị tham chiếu đáng tin. Kẻ tấn công có thể thay cả JAR lẫn file checksum đặt cạnh nó. Vì vậy, không tải JAR và checksum từ cùng một nguồn không được xác thực rồi coi việc so khớp là đủ.

Khi triển khai, tính digest lại trên đúng file nằm tại đường dẫn mà JVM sẽ nạp. Nếu pipeline sao chép hoặc đóng gói lại artifact, kiểm tra digest sau bước cuối cùng đó.

## 5. Kiểm tra chữ ký JAR

JAR signing cho phép kiểm tra digest của các entry đã ký và nhận diện certificate dùng để ký. Có thể kiểm tra bằng công cụ JDK:

~~~bash
jarsigner -verify -strict -verbose -certs approved-agent.jar
~~~

Đọc kết quả để xác định:

- Các entry cần thiết có chữ ký hợp lệ không?
- Có entry không được ký hoặc có digest không khớp không?
- Certificate signer là ai?
- Certificate có cảnh báo về thời hạn, chain hoặc chính sách thuật toán không?
- Kết quả strict verification có thành công không?

Để xem certificate được dùng trong JAR:

~~~bash
keytool -printcert -jarfile approved-agent.jar
~~~

Việc JAR có chữ ký hợp lệ không đồng nghĩa signer tự động được tổ chức tin cậy. Cần xác minh certificate chain tới trust anchor được chấp nhận hoặc đối chiếu signer fingerprint với thông tin được xác nhận qua kênh độc lập.

Chính sách phát hành nên yêu cầu thuật toán chữ ký và digest còn được chấp nhận, certificate thuộc đúng tổ chức phát hành, và không có entry thực thi ngoài dự kiến bị thêm sau khi ký. Nếu artifact có entry không ký, phải có lý do và chính sách rõ ràng; không bỏ qua cảnh báo chỉ để lệnh verify trả kết quả thuận tiện.

## 6. Phân biệt digest, chữ ký và trust

Ba khái niệm thường bị nhầm:

| Khái niệm | Chứng minh điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| SHA-256 digest | File có giống file tham chiếu theo từng byte | Ai tạo file hoặc code có an toàn không |
| JAR signature hợp lệ | Nội dung các entry được ký khớp digest trong chữ ký và có signer tương ứng | Signer có được tổ chức tin cậy hoặc agent không có hành vi nguy hiểm |
| Trust decision | Tổ chức chấp nhận signer, nguồn, mục đích và rủi ro của artifact | Agent không có lỗi hoặc không thể bị khai thác |

Chữ ký số hỗ trợ xác thực nguồn phát hành và phát hiện sửa đổi. Nó không phải sandbox, không kiểm tra logic nghiệp vụ và không ngăn agent dùng quyền mà JVM/process đang có.

Một agent độc hại được ký bởi một certificate hợp lệ vẫn là agent độc hại. Trust decision cần kết hợp danh tính signer với review mã nguồn, lịch sử phát hành, dependency và kiểm thử.

## 7. Rà soát manifest và entry point

Kiểm tra manifest trước khi nạp:

~~~bash
jar tf approved-agent.jar
~~~

Để đọc manifest, giải nén riêng entry này trong một thư mục kiểm tra tạm:

~~~bash
jar xf approved-agent.jar META-INF/MANIFEST.MF
~~~

Sau đó mở META-INF/MANIFEST.MF bằng trình soạn thảo hoặc công cụ đọc file. Chạy thao tác giải nén trong thư mục kiểm tra riêng để tránh ghi đè file cùng tên trong workspace. Xác nhận:

- Premain-Class trỏ tới class đã được review.
- Tên class và package khớp entry thực tế trong JAR.
- Các capability Can-Redefine-Classes, Can-Retransform-Classes và Can-Set-Native-Method-Prefix chỉ được bật khi có nhu cầu được phê duyệt.
- Không có thuộc tính manifest bất ngờ làm thay đổi cách nạp hoặc dependency.
- Không có class, script, native library hoặc resource lạ ngoài inventory phát hành.

Đối chiếu class agent và dependency với danh sách trong build artifact. Kiểm tra các file service provider, cấu hình logging, native library và resource có thể được nạp trong quá trình premain.

Không cho rằng manifest có chữ ký là đủ. Manifest chỉ mô tả entry point và capability; cần xác minh chữ ký của JAR và kiểm tra nội dung thực tế.

## 8. Đánh giá quyền instrumentation

Agent nên yêu cầu đúng capability cần thiết:

| Capability | Tác động | Câu hỏi review |
| --- | --- | --- |
| Redefine classes | Cho phép thay định nghĩa class đã nạp trong giới hạn JVM | Có thực sự cần thay bytecode của class đang chạy không? |
| Retransform classes | Cho phép chạy lại transformer trên class đã nạp khi runtime hỗ trợ | Có cần tác động class đã được nạp trước khi agent đăng ký không? |
| Native method prefix | Hỗ trợ kỹ thuật instrumentation liên quan native method | Có use case cụ thể và đã kiểm thử trên runtime mục tiêu không? |

Đối chiếu capability trong manifest với các lời gọi Instrumentation API trong code. Nếu agent chỉ quan sát class khi nạp mới, không yêu cầu capability redefine/retransform nếu không cần.

Không cấp quyền theo kiểu bật tất cả để tránh lỗi tương thích. Khả năng thực tế còn phụ thuộc JVM; kiểm tra các phương thức isRedefineClassesSupported(), isRetransformClassesSupported() và isNativeMethodPrefixSupported() trong runtime mục tiêu.

## 9. Rà soát mã nguồn và hành vi của agent

Code review nên tập trung vào các hành vi có thể ảnh hưởng dữ liệu hoặc tính ổn định của JVM:

- Đọc file, biến môi trường, system property và secret.
- Gửi dữ liệu ra mạng hoặc tạo kết nối đến endpoint bên ngoài.
- Tạo thread, executor, timer hoặc shutdown hook.
- Ghi log request, token, credential hoặc dữ liệu cá nhân.
- Dùng reflection, method handle, class loader hoặc native library.
- Đăng ký transformer và thay đổi bytecode.
- Tải thêm class/JAR trong runtime.
- Xử lý agentArgs và cấu hình bên ngoài.

Kiểm tra đường đi dữ liệu: agent đọc dữ liệu gì, lưu ở đâu, truyền cho ai và trong bao lâu. Xác định endpoint mạng, file path, class/package bị instrument và loại dữ liệu có thể xuất hiện trong log.

Với transformer, kiểm tra filter class có giới hạn đúng package không, có bỏ qua class của chính agent để tránh recursion không, có xử lý class loader khác nhau không và có tránh làm chậm class loading không. Nếu transformer biến đổi bytecode, cần test verifier, stack map frame và tương thích JDK.

Không chỉ dựa vào tên class hoặc mô tả marketing. Rà soát hành vi từ code và dependency thực tế.

## 10. Rà soát dependency và chuỗi cung ứng

Agent thường kéo theo thư viện phụ thuộc. Một dependency có thể thực thi code trong quá trình khởi tạo, cung cấp service provider hoặc chứa lỗ hổng ảnh hưởng đến process.

Trước khi triển khai:

1. Liệt kê dependency trực tiếp và bắc cầu.
2. Khóa version và repository nguồn.
3. Sinh SBOM theo định dạng tổ chức sử dụng.
4. Quét lỗ hổng đã biết và kiểm tra license theo chính sách.
5. Xác minh dependency được đóng gói trong JAR hoặc được cung cấp qua classpath.
6. Kiểm tra thư viện trùng package hoặc class có thể gây shadowing.
7. Đánh giá việc tải dependency động trong runtime; ưu tiên artifact đã được đóng gói và xác minh trước.

Một JAR agent có thể chứa dependency bên trong hoặc dựa vào classpath của ứng dụng. Kiểm tra đúng cách class loader nhìn thấy các dependency khi premain chạy. Không giả định JAR lồng trong agent tự động được system class loader tìm thấy.

## 11. Kiểm tra cấu hình và agent arguments

Chuỗi agentArgs được chuyển vào premain như dữ liệu cấu hình. Agent phải parse và validate theo allowlist:

- Chỉ chấp nhận tên mode và option đã định nghĩa.
- Giới hạn độ dài chuỗi, số lượng option và kích thước giá trị.
- Kiểm tra đường dẫn theo thư mục được phép.
- Không diễn giải giá trị cấu hình thành lệnh shell hoặc script tùy ý.
- Không cho phép người dùng không có quyền thay đổi cấu hình agent.
- Không đặt password, access token hoặc secret trực tiếp trong command line.

Command line và process arguments thường có thể được quan sát bởi công cụ quản trị hoặc người có quyền trên host. Secret nên được cung cấp qua secret manager hoặc cơ chế bảo vệ phù hợp, với quyền truy cập tối thiểu và không ghi vào log.

Nếu cấu hình ngoài có thể bật class transformer, endpoint, file path hoặc chế độ debug, cần review riêng các giá trị đó. Một agent được ký và xác minh vẫn có thể bị vận hành sai qua cấu hình không an toàn.

## 12. Tương thích JDK và ứng dụng đích

Kiểm tra agent trên đúng tổ hợp môi trường dự kiến:

- JDK vendor và phiên bản chính xác.
- Phiên bản bytecode mà agent và dependency được biên dịch.
- Các API Instrumentation mà agent sử dụng.
- Framework, class loader và module layout của ứng dụng.
- Các agent khác được nạp cùng JVM và thứ tự của chúng.
- Container, OS, architecture và giới hạn tài nguyên.

Thử nghiệm ít nhất các kịch bản startup, shutdown, class loading bình thường, tải cao, lỗi khởi tạo, redeploy và rollback. Nếu agent dùng redefine/retransform, kiểm tra cả class đã nạp và class nạp mới.

Không kết luận tương thích chỉ từ việc agent compile thành công. Agent có thể phụ thuộc chi tiết JVM hoặc framework chỉ xuất hiện khi chạy production workload.

## 13. Chạy thử và đo tác động

Trước production, chạy agent trong môi trường gần production với dữ liệu đại diện. So sánh baseline không có agent và khi có agent:

| Chỉ số | Điều cần quan sát |
| --- | --- |
| Startup time | Thời gian khởi động tăng bao nhiêu |
| Class loading | Độ trễ nạp class, lỗi transformer và số class bị biến đổi |
| CPU | Overhead khi instrument method hoặc xử lý event |
| Heap và allocation | Bộ nhớ tăng, object giữ lại và nguy cơ leak |
| Thread | Thread mới, blocked time, deadlock hoặc executor không shutdown |
| Latency/error rate | Ảnh hưởng đến p95/p99 và tỷ lệ lỗi request |
| Logging/network | Dung lượng log, endpoint và lưu lượng phát sinh |

Đặt ngưỡng chấp nhận trước khi test. Nếu agent vượt ngưỡng CPU, memory hoặc latency, tìm nguyên nhân và điều chỉnh filter, sampling hoặc cấu hình trước khi phát hành.

Không bật chế độ debug ghi toàn bộ payload trong production chỉ để xác nhận agent hoạt động. Dữ liệu quan sát cần được giới hạn và bảo vệ.

## 14. Giới hạn bảo mật: agent không phải sandbox

Agent chạy bên trong JVM và nhìn chung có cùng quyền hệ điều hành với process ứng dụng. Chữ ký JAR, manifest capability và Instrumentation API không tạo ranh giới cô lập bảo mật cho agent.

Nếu agent không đáng tin, không nạp nó vào JVM chứa dữ liệu nhạy cảm. Các biện pháp giảm rủi ro gồm:

- Chỉ cho phép agent đã được phê duyệt và xác minh.
- Chạy ứng dụng với user hệ điều hành có quyền tối thiểu.
- Giới hạn file system, network egress, secret và quyền truy cập tài nguyên ở cấp OS/container.
- Tách workload nhạy cảm sang process hoặc service riêng khi cần ranh giới mạnh.
- Bảo vệ thư mục agent và cấu hình khỏi user không có quyền sửa.
- Theo dõi thay đổi artifact và command line khi khởi động.

Không dựa vào Security Manager làm sandbox cho agent hiện nay. Cơ chế này đã bị vô hiệu hóa trong các JDK hiện đại; việc cấp quyền cho agent cần được thiết kế ở cấp process, OS, container và kiến trúc triển khai.

## 15. Bảo vệ artifact và đường dẫn triển khai

JVM nạp agent từ đường dẫn được chỉ định trong command line. Người có quyền sửa file tại đường dẫn đó có thể thay agent cho lần khởi động tiếp theo.

Vì vậy:

- Đặt agent trong thư mục triển khai do tài khoản release quản lý.
- Không dùng thư mục tạm hoặc thư mục writable bởi user không tin cậy.
- Giới hạn quyền ghi; tài khoản chạy ứng dụng chỉ cần quyền đọc agent.
- Dùng đường dẫn tuyệt đối và version cụ thể.
- Không dùng wildcard hoặc symlink có thể bị thay đổi ngoài quy trình release.
- Xác minh digest/chữ ký sau khi artifact được đặt vào vị trí cuối cùng.
- Ghi nhận version, signer, digest và release ID trong deployment record.

Nếu cập nhật agent, triển khai artifact mới theo quy trình atomic/immutable phù hợp với nền tảng. Tránh ghi đè một JAR đang được quy trình release khác sử dụng.

## 16. Rollout, rollback và xử lý sự cố

Startup agent được nạp khi JVM khởi động. Không thiết kế rollback dựa trên giả định có thể gỡ agent khỏi process đang chạy một cách an toàn và tổng quát.

Một quy trình rollout có kiểm soát:

1. Triển khai trước trên môi trường test/staging.
2. Phê duyệt digest, signer và cấu hình.
3. Canary trên một phần nhỏ instance.
4. Theo dõi startup, latency, CPU, memory, log và lỗi ứng dụng.
5. Mở rộng rollout khi các chỉ số đạt ngưỡng.
6. Nếu có sự cố, dừng rollout, khôi phục command line không có agent hoặc dùng version trước đã được xác minh, rồi restart JVM theo kế hoạch.

Khi rollback, kiểm tra lại command line và artifact path để chắc chắn JVM mới không còn nạp agent lỗi. Giữ lại digest, version, log và thread dump cần thiết cho điều tra.

Nếu nghi ngờ artifact bị thay đổi hoặc signer bị xâm phạm, ngừng phân phối, thu hồi phê duyệt release liên quan và xác minh lại toàn bộ instance đã nhận artifact đó.

## 17. Checklist trước khi triển khai

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Nguồn phát hành | Có owner và release được phê duyệt |
| Code review | Đã review logic agent và thay đổi kể từ release trước |
| SHA-256 | Khớp digest tham chiếu lấy từ kênh tin cậy |
| JAR signature | Verify strict thành công theo policy; signer và certificate chain được xác minh |
| Manifest | Premain-Class và capability đúng mục đích |
| Nội dung JAR | Class/dependency/resource khớp inventory |
| Dependency | Có version, SBOM và kết quả vulnerability review |
| Cấu hình | AgentArgs và file config được validate, không chứa secret lộ |
| Compatibility | Đã test trên đúng JDK/OS/framework |
| Performance | Overhead nằm trong ngưỡng chấp nhận |
| Runtime permissions | User, file access, network và secret có quyền tối thiểu |
| Deployment path | Artifact không thể bị user không tin cậy thay thế |
| Rollback | Có version trước và kế hoạch restart/khôi phục |
| Monitoring | Có dashboard/log/alert cho các chỉ số cần thiết |

Nếu một điều kiện bắt buộc chưa đạt, chưa đưa agent vào production. Ghi rõ người phê duyệt, bằng chứng và ngoại lệ nếu tổ chức có quy trình chấp nhận rủi ro.

## 18. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Chỉ kiểm tra tên file hoặc version | File có thể bị thay nội dung | So sánh digest và xác minh chữ ký |
| Tải JAR và checksum từ cùng nguồn không tin cậy | Kẻ tấn công có thể thay cả hai | Lấy digest từ release channel đã xác thực |
| Coi chữ ký hợp lệ là code an toàn | Chữ ký chỉ hỗ trợ nguồn gốc/toàn vẹn | Review code, dependency và hành vi |
| Không xác minh signer fingerprint | Certificate có thể không thuộc publisher được duyệt | Đối chiếu chain/fingerprint với kênh độc lập |
| Bỏ qua unsigned entry | JAR có thể chứa nội dung ngoài phần được ký | Kiểm tra toàn bộ entry và fail theo policy |
| Bật mọi Instrumentation capability | Tăng quyền và bề mặt ảnh hưởng không cần thiết | Chỉ yêu cầu capability có lý do |
| Cho agent đọc secret không cần thiết | Mở rộng hậu quả khi agent bị xâm phạm | Áp dụng least privilege và secret scoping |
| Cho phép cấu hình agentArgs tùy ý | Có thể dẫn tới tải class, chạy lệnh hoặc truy cập file ngoài dự kiến | Parse allowlist và giới hạn input |
| Chỉ test startup | Lỗi có thể xuất hiện dưới tải hoặc lúc shutdown | Test workload, failure, shutdown và rollback |
| Dùng Security Manager làm sandbox | Không còn là ranh giới bảo vệ khả dụng trong JDK hiện đại | Cô lập ở cấp OS/container/process |
| Cho rằng có thể gỡ agent an toàn khi JVM đang chạy | Transformer và state có thể đã tác động class/process | Rollback bằng cấu hình khởi động và restart |

## 19. Bài tập tự kiểm tra

### Bài 1: Digest

SHA-256 digest khớp với file release chứng minh điều gì?

**Đáp án:** File đang kiểm tra giống file tham chiếu theo từng byte. Nó không tự chứng minh ai phát hành file hoặc code có an toàn không.

### Bài 2: JAR signature

JAR signature hợp lệ có đồng nghĩa agent được phép chạy trong production không?

**Đáp án:** Không. Cần xác minh signer có được tin cậy, artifact có được phê duyệt, code/dependency đã review và runtime test đạt yêu cầu.

### Bài 3: Premain-Class

Vì sao cần kiểm tra Premain-Class trong manifest trước khi triển khai?

**Đáp án:** JVM dùng thuộc tính này để tìm startup entry point. Sai class hoặc manifest ngoài dự kiến có thể khiến agent không khởi chạy hoặc chạy code không được phê duyệt.

### Bài 4: Capability

Agent chỉ quan sát class mới được nạp có cần bật Can-Retransform-Classes không?

**Đáp án:** Không nếu không có use case retransform. Chỉ yêu cầu capability thật sự cần và đã kiểm thử.

### Bài 5: Chữ ký và sandbox

Chữ ký JAR có ngăn agent đọc secret của ứng dụng không?

**Đáp án:** Không. Agent chạy trong cùng process và có thể tiếp cận dữ liệu mà process có quyền đọc. Cần giới hạn quyền ở cấp kiến trúc và OS.

### Bài 6: Dependency

Vì sao phải rà soát dependency bắc cầu của agent?

**Đáp án:** Dependency cũng có thể thực thi code, chứa lỗ hổng hoặc đưa thêm class/service provider vào runtime.

### Bài 7: Rollback

Nếu startup agent gây lỗi sau khi JVM đã chạy, cách rollback tổng quát đáng tin cậy là gì?

**Đáp án:** Dừng rollout, loại bỏ hoặc đổi về agent version đã xác minh trong cấu hình khởi động, sau đó restart JVM theo kế hoạch.

### Bài 8: Security boundary

Nên dựa vào đâu để cô lập agent không đáng tin?

**Đáp án:** Không nạp agent không đáng tin vào JVM nhạy cảm. Dùng process/service riêng và kiểm soát quyền OS/container, file system, network và secret.

## 20. Tài liệu đối chiếu

- [Java SE 25 API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): quyền và khả năng instrumentation của agent.
- [Java SE 25 Tools — jarsigner](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jarsigner.html): ký và xác minh JAR.
- [Java SE 25 Tools — keytool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html): quản lý và xem certificate.
- [JAR File Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): cấu trúc JAR và manifest.
- [Java SE 25 Tools — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): tùy chọn startup -javaagent.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf): thực hành bảo vệ chuỗi cung ứng và quy trình phát triển phần mềm.

**Ghi nhớ:** Chỉ triển khai agent có nguồn gốc và người phát hành được phê duyệt, digest khớp, chữ ký và signer được xác minh, nội dung/manifest/dependency đã review, runtime test đạt yêu cầu và có rollback. Chữ ký không biến agent thành sandbox: agent vẫn chạy với quyền của process JVM, nên phải kiểm soát quyền và cô lập ở cấp hệ điều hành hoặc kiến trúc.
