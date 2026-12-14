# Cập nhật hệ điều hành, công cụ và tác nhân thực thi

Trong module `DEVSECOPS_PIPELINE_SECURITY`, runner là nơi mã nguồn, workflow, dependency và công cụ build được thực thi trước khi tạo artifact phát hành. Độ an toàn của pipeline vì thế phụ thuộc trực tiếp vào trạng thái hệ điều hành, runtime, compiler, package manager, container engine và phần mềm runner agent. Một runner chưa được vá có thể trở thành điểm xâm nhập; một công cụ lỗi thời có thể đưa lỗ hổng vào artifact; một bản cập nhật không được kiểm soát có thể làm thay đổi kết quả build hoặc phá vỡ khả năng tái lập.

Cập nhật runner cần được quản lý như một quy trình bảo mật và thay đổi hạ tầng. Nhóm phải biết máy chạy gồm những thành phần nào, thành phần nào chịu trách nhiệm cập nhật, phiên bản nào được phép, bản cập nhật đến từ nguồn nào, đã được kiểm thử ở đâu và cách thay thế hoặc quay lui khi có sự cố. Mục tiêu là duy trì runner được hỗ trợ, đã vá, có cấu hình chuẩn và có thể truy xuất nguồn gốc trong toàn bộ vòng đời pipeline.

## 1. Xác định đầy đủ những gì cần cập nhật

Runner không chỉ là một máy ảo hoặc container. Một môi trường thực thi CI/CD thường gồm nhiều lớp phần mềm, mỗi lớp có chu kỳ phát hành và chủ sở hữu khác nhau.

| Lớp | Thành phần ví dụ | Rủi ro khi lỗi thời |
|---|---|---|
| Hệ điều hành | Kernel, thư viện hệ thống, OpenSSL, CA certificates, SSH, system utilities | Lỗ hổng leo thang đặc quyền, thực thi mã, truy cập mạng hoặc rò rỉ dữ liệu |
| Runtime | Java, Node.js, Python, .NET, Ruby, Go runtime | Lỗ hổng trong môi trường chạy script, build tool hoặc action |
| Công cụ build | Compiler, linker, SDK, build system, test framework | Build sai, lỗ hổng trong công cụ hoặc artifact bị can thiệp |
| Công cụ SCM và package | Git, package manager, registry client, credential helper | Lộ credential, tải dependency sai nguồn hoặc xử lý dữ liệu độc hại |
| Container và image | Container runtime, build engine, base image, helper image | Lỗ hổng ở host/container boundary và image nền không an toàn |
| Runner agent | CI runner service, agent binary, worker process, listener | Mất kiểm soát job, thực thi lệnh trái phép hoặc lỗi xử lý credential |
| Plugin và action | CI plugin, extension, action, task adapter | Mã bên thứ ba chạy trong ngữ cảnh có quyền của job |
| Công cụ bảo mật | Scanner, signing client, SBOM generator, policy agent | Bỏ sót lỗ hổng, tạo bằng chứng không chính xác hoặc ký sai artifact |
| Cấu hình hệ thống | Service account, sudo rule, firewall, certificate, trust store | Quyền vượt mức, xác thực yếu hoặc kết nối đến đích không đáng tin |

Không nên chỉ theo dõi phiên bản runner agent rồi xem đó là trạng thái cập nhật của toàn bộ máy. Agent có thể mới nhưng kernel, Git, container runtime hoặc image nền vẫn chứa lỗ hổng. Ngược lại, cập nhật hệ điều hành không bảo đảm action, plugin hoặc toolchain trong workspace đã được cập nhật.

## 2. Duy trì danh mục và chủ sở hữu phiên bản

Trước khi thiết lập lịch vá, hãy tạo danh mục cho từng loại runner và image thực thi. Danh mục cần trả lời runner nào phục vụ loại job nào, chạy trên hệ điều hành nào, có quyền truy cập gì và ai chịu trách nhiệm cập nhật.

Thông tin nên được ghi nhận:

- Runner ID, pool/group, loại máy và môi trường sử dụng.
- Hệ điều hành, phiên bản, kiến trúc, image ID hoặc digest.
- Phiên bản runner agent và thời điểm cập nhật gần nhất.
- Runtime, compiler, SDK, Git, package manager và container engine.
- Plugin/action hoặc extension được cài sẵn, kèm phiên bản hoặc commit tham chiếu.
- Nguồn image, repository package và cơ chế xác minh chữ ký/checksum.
- Quyền filesystem, service account, mạng, secret và tài nguyên nội bộ có thể truy cập.
- Chủ sở hữu vận hành, nhóm phê duyệt và lịch vá dự kiến.
- Lỗ hổng còn mở, ngoại lệ, biện pháp bù trừ và ngày hết hạn.

Nên quản lý danh mục dưới dạng cấu hình có thể truy vấn hoặc inventory tự động. Dữ liệu inventory cần phản ánh trạng thái thực tế của runner, không chỉ phiên bản mong muốn trong tài liệu. Có thể đối chiếu image manifest, package inventory, runner API và kết quả quét để phát hiện máy chạy lệch chuẩn.

| Nhóm runner | Mục đích | Yêu cầu cập nhật |
|---|---|---|
| PR không tin cậy | Build/test mã từ pull request | Image mới, cô lập mạnh, không secret phát hành, vòng đời ngắn |
| Build tin cậy | Tạo artifact từ revision đã kiểm soát | Toolchain cố định, image được kiểm tra, cập nhật có kiểm thử |
| Publish/sign | Ghi registry hoặc tạo chữ ký/provenance | Thành phần tối thiểu, role hẹp, nguồn cài đặt đã xác minh |
| Deploy | Tác động staging/production | Agent và công cụ triển khai được hỗ trợ, thay đổi có approval và audit |
| Runner quản trị | Điều phối hoặc quản lý hạ tầng CI | Phân tách khỏi job ứng dụng, quyền quản trị hạn chế và vá ưu tiên cao |

Không dùng chung một image cho mọi loại runner chỉ vì việc bảo trì thuận tiện. Runner có quyền production hoặc signing cần tập thành phần nhỏ hơn và quy trình cập nhật nghiêm ngặt hơn runner kiểm thử thông thường.

## 3. Xây dựng chính sách vá theo mức độ rủi ro

Không phải mọi bản cập nhật đều có cùng mức khẩn cấp. Chính sách cần xét mức độ nghiêm trọng, khả năng khai thác, mức phơi nhiễm của runner, quyền của job và khả năng có biện pháp giảm thiểu.

Các yếu tố ưu tiên:

1. Lỗ hổng đã bị khai thác ngoài thực tế hoặc có mã khai thác công khai.
2. Lỗ hổng cho phép thực thi mã từ xa, leo thang đặc quyền, thoát container hoặc lấy credential.
3. Runner có thể truy cập secret, signing service, registry phát hành hoặc mạng production.
4. Runner nhận mã từ pull request bên ngoài hoặc nguồn chưa tin cậy.
5. Thành phần đã hết hỗ trợ hoặc không còn nhận bản vá bảo mật.
6. Có bản vá từ nhà cung cấp và khả năng triển khai an toàn.

Đặt mục tiêu thời gian xử lý theo phân loại rủi ro và cam kết nội bộ. Ví dụ, lỗ hổng đang bị khai thác trên runner có quyền cao cần được cô lập hoặc thay thế khẩn cấp; bản cập nhật bảo mật thông thường có thể đi qua lịch vá định kỳ. Các mốc thời gian cụ thể cần do tổ chức xác định dựa trên mức phơi nhiễm và yêu cầu vận hành, không áp dụng một con số chung cho mọi môi trường.

Nếu chưa thể vá ngay, ghi nhận rõ thành phần, phiên bản bị ảnh hưởng, runner liên quan, lý do trì hoãn, biện pháp bù trừ, người chấp thuận và thời điểm hết hạn ngoại lệ. Biện pháp bù trừ có thể gồm tạm ngừng nhận job không tin cậy, bỏ quyền truy cập secret, chặn network egress, thay runner bằng image sạch hoặc chuyển job sang pool đã vá. Ngoại lệ không được biến thành trạng thái vĩnh viễn.

## 4. Cập nhật hệ điều hành và image nền

Hệ điều hành cung cấp kernel, thư viện hệ thống, công cụ mạng và nền tảng mà runner agent cùng job dựa vào. Hãy dùng bản phân phối còn được hỗ trợ và theo dõi vòng đời hỗ trợ của phiên bản. Lập kế hoạch thay thế trước ngày kết thúc hỗ trợ; không tiếp tục giữ image cũ chỉ vì một build script chưa tương thích.

Với runner dựa trên image:

- Dùng image nền từ nguồn chính thức hoặc repository nội bộ đã kiểm duyệt.
- Cố định image bằng digest hoặc phiên bản bất biến khi cần khả năng tái lập.
- Cập nhật package index và cài bản vá trong quy trình tạo image có kiểm soát.
- Loại bỏ package, service, compiler hoặc daemon không cần thiết.
- Quét lỗ hổng image trước khi đưa vào pool runner.
- Tạo SBOM hoặc inventory package cho image và lưu cùng phiên bản image.
- Ghi nhận nguồn base image, thay đổi package và người phê duyệt.
- Phát hành image mới thay cho sửa thủ công từng máy đang chạy.

Với máy tự quản lý lâu dài, dùng cơ chế patch management có kiểm soát, theo dõi trạng thái cài đặt và lên lịch reboot khi bản vá yêu cầu. Máy không thể xác nhận trạng thái hoặc đã lệch baseline nên được cách ly khỏi pool nhận job cho đến khi khắc phục.

Container job không loại bỏ nhu cầu vá host. Container thông thường vẫn dùng chung kernel của host; lỗ hổng kernel hoặc container runtime có thể ảnh hưởng nhiều job. Cập nhật base image container cũng không thay thế việc vá hệ điều hành và runtime trên máy runner.

## 5. Cập nhật runtime, compiler và công cụ build

Toolchain ảnh hưởng cả bảo mật lẫn tính đúng đắn của artifact. Một compiler lỗi thời có thể chứa lỗ hổng; một SDK không được hỗ trợ có thể kéo theo thư viện hệ thống cũ; một package manager lỗi thời có thể xử lý metadata hoặc credential không an toàn.

Hãy duy trì manifest phiên bản cho công cụ cần thiết:

| Công cụ | Nội dung cần cố định/ghi nhận | Cách cập nhật |
|---|---|---|
| Runtime ứng dụng | Phiên bản chính, bản vá và kiến trúc | Cập nhật trong image/toolchain manifest; chạy test tương thích |
| Compiler/SDK | Phiên bản compiler, SDK, linker và flags quan trọng | Kiểm thử build, test và khả năng tái lập trước khi promote |
| Git | Phiên bản client, cấu hình credential helper và protocol | Cập nhật bản vá; kiểm tra checkout/submodule và xác thực |
| Package manager | Phiên bản client, nguồn registry, lockfile format | Cập nhật có kiểm soát; kiểm tra lockfile và registry policy |
| Container engine | Engine, build plugin, compose/build extension | Kiểm tra tương thích, quyền socket và image build |
| Scanner/SBOM tool | Phiên bản database, rule set và engine | Kiểm thử chất lượng phát hiện và lưu phiên bản dữ liệu quét |
| Signing client | Phiên bản client, trust root và policy | Xác minh chữ ký, keyless flow và tương thích dịch vụ ký |

Tránh cài `latest` hoặc tải script cài đặt không cố định trong mỗi lần chạy phát hành. Một lệnh tải công cụ mới nhất có thể tạo ra kết quả khác giữa hai lần build mà không có thay đổi trong repository. Thay vào đó, tạo image/toolchain version mới, kiểm thử và promote qua các nhóm runner. Khi cần cập nhật nhanh do lỗ hổng, ghi lại phiên bản mới và tạo build mới có thể truy xuất.

Lockfile của ứng dụng vẫn cần được quản lý trong repository. Cố định toolchain trên runner không thay thế việc khóa dependency ứng dụng; hai lớp này có phạm vi khác nhau. SBOM của artifact nên phản ánh dependency được đóng gói, trong khi inventory runner ghi nhận công cụ và môi trường tạo artifact.

## 6. Cập nhật runner agent, plugin và action

Runner agent là phần mềm điều phối nhận job, thiết lập workspace, truyền log và báo kết quả về control plane. Phiên bản agent lỗi thời có thể có lỗ hổng hoặc không còn tương thích với giao thức nền tảng. Cần theo dõi thông báo bảo mật và vòng đời hỗ trợ của nhà cung cấp CI.

Với runner tự quản lý:

1. Theo dõi phiên bản agent đang chạy và phiên bản tối thiểu được nền tảng hỗ trợ.
2. Lấy gói agent từ nguồn chính thức hoặc repository nội bộ đã xác minh.
3. Xác minh chữ ký/checksum theo hướng dẫn của nhà cung cấp.
4. Đưa runner vào trạng thái drain để không nhận job mới.
5. Chờ job hiện tại hoàn tất hoặc dừng theo quy trình an toàn.
6. Cập nhật agent, service và cấu hình cần thiết.
7. Chạy kiểm tra kết nối, khả năng nhận job thử nghiệm và ghi log.
8. Đưa runner trở lại pool sau khi xác nhận đạt baseline.

Không thay binary agent trong khi job đang chạy nếu nhà cung cấp không hỗ trợ thao tác đó. Cập nhật giữa chừng có thể làm hỏng job, để lại workspace không nhất quán hoặc khiến runner mất kết nối mà không có audit rõ ràng. Với runner tạm thời, thường an toàn hơn khi tạo instance mới từ image đã cập nhật và hủy instance cũ sau khi job hoàn tất.

Plugin, action và extension cũng là mã thực thi. Cố định action bên ngoài theo commit SHA đầy đủ hoặc phiên bản bất biến được kiểm duyệt; theo dõi bản vá của nhà cung cấp; review quyền mà action yêu cầu; cập nhật qua pull request và kiểm thử trước khi dùng trong job có credential. Một action được pin vẫn có thể chứa lỗ hổng; pinning giúp xác định chính xác mã đang chạy, không thay thế việc cập nhật.

Không tắt cơ chế cập nhật agent tự động của nền tảng nếu không có quy trình thay thế đã được kiểm chứng. Nếu tổ chức cần kiểm soát thời điểm cập nhật, cần theo dõi thông báo phiên bản, duy trì thời hạn cập nhật rõ ràng và triển khai bản vá trước khi phiên bản cũ bị ngừng hỗ trợ.

## 7. Xây dựng image runner bất biến và có thể truy xuất

Image bất biến giúp mỗi runner bắt đầu từ một trạng thái đã xác định. Thay đổi phần mềm được thực hiện bằng cách tạo image version mới, không cài thêm gói thủ công vào máy đang chạy rồi để trạng thái đó tồn tại lâu dài.

Một quy trình tạo image có thể gồm:

```mermaid
flowchart TD
    A[Base image từ nguồn tin cậy] --> B[Áp dụng OS security updates]
    B --> C[Cài toolchain theo manifest]
    C --> D[Cập nhật runner agent và plugin]
    D --> E[Quét lỗ hổng và tạo SBOM]
    E --> F[Kiểm thử baseline và job mẫu]
    F --> G{Đạt policy?}
    G -- Không --> H[Khắc phục và build lại]
    H --> B
    G -- Có --> I[Ký và phát hành image version]
    I --> J[Promote vào runner pool]
    J --> K[Theo dõi và thu hồi image cũ]
```

Image manifest nên ghi base image digest, package list, toolchain version, agent version, plugin/action được cài sẵn, cấu hình hardening, SBOM và kết quả kiểm tra. Nếu image được ký, hệ thống triển khai runner cần xác minh chữ ký trước khi sử dụng. Provenance của image nên chỉ ra pipeline tạo image, source revision, workflow và danh tính đã phát hành.

Không đưa secret dài hạn, deploy key, token cá nhân hoặc credential production vào image. Image có thể được sao chép, lưu cache hoặc chia sẻ giữa nhiều runner; credential nhúng trong image sẽ tồn tại ngoài vòng đời job và khó thu hồi. Cấp credential lúc chạy theo job/environment với thời hạn và scope hẹp.

## 8. Triển khai cập nhật theo từng nhóm runner

Không nên cập nhật đồng loạt toàn bộ runner có quyền khác nhau mà chưa kiểm thử. Dùng các nhóm triển khai theo mức rủi ro để phát hiện lỗi tương thích sớm và giới hạn ảnh hưởng.

Một mô hình cập nhật theo vòng:

| Vòng | Phạm vi | Mục tiêu |
|---|---|---|
| Canary | Một số runner không nhạy cảm hoặc job nội bộ | Phát hiện lỗi khởi động, kết nối và tương thích cơ bản |
| Development | Job build/test của nhóm nền tảng | Kiểm tra toolchain, cache, dependency và thời gian chạy |
| Staging | Runner và workflow gần với quy trình phát hành | Xác nhận security gate, artifact, signing và deployment test |
| Production | Runner pool phục vụ phát hành/triển khai | Triển khai có kiểm soát sau khi các vòng trước đạt |

Trong mỗi vòng, theo dõi tỷ lệ job thành công, lỗi khởi động, lỗi checkout, thời gian build, lỗi toolchain, cảnh báo scanner, trạng thái agent và các dấu hiệu bất thường trên host. Nếu xuất hiện lỗi có thể liên quan bản cập nhật, dừng promote sang vòng tiếp theo và xác định nguyên nhân.

Đối với lỗ hổng đang bị khai thác, có thể cần rút ngắn hoặc bỏ qua một số vòng kiểm thử thông thường. Khi đó, ưu tiên thay thế runner dễ bị ảnh hưởng bằng image sạch, tạm ngừng job có rủi ro hoặc giới hạn truy cập, đồng thời thực hiện kiểm tra tối thiểu đủ để bảo đảm runner mới hoạt động an toàn.

## 9. Kiểm tra sau cập nhật

Một bản cập nhật chỉ hoàn tất khi runner vừa ở phiên bản mong muốn vừa đáp ứng yêu cầu vận hành và bảo mật. Kiểm tra sau cập nhật cần bao phủ hệ điều hành, công cụ, agent và cấu hình.

Các bước xác minh:

1. Đối chiếu phiên bản thực tế với manifest được phê duyệt.
2. Xác nhận OS build, package inventory và trạng thái bản vá.
3. Xác minh runner agent đang chạy đúng phiên bản và kết nối đúng control plane.
4. Kiểm tra toolchain, compiler, runtime, Git, package manager và container engine.
5. Quét image/host và xử lý finding mới hoặc finding còn tồn tại.
6. Kiểm tra service account, quyền filesystem, sudo, firewall và network egress.
7. Chạy job kiểm tra không có secret để xác minh checkout, build, test và artifact upload.
8. Với runner chuyên biệt, chạy job thử nghiệm tương ứng như signing hoặc deploy vào môi trường thử nghiệm.
9. Xác nhận log và audit ghi đúng runner ID, image version và job ID.
10. Lưu kết quả kiểm tra cùng image manifest và quyết định promote.

Không chỉ dựa vào một lệnh báo phiên bản. Một runner có thể báo agent mới nhưng vẫn chạy binary cũ trong service, có package tồn dư hoặc cấu hình không đúng. Đối chiếu cả trạng thái tiến trình, package inventory và cấu hình đang có hiệu lực.

## 10. Quản lý tương thích và khả năng tái lập

Cập nhật bảo mật có thể thay đổi hành vi toolchain, hệ điều hành hoặc runtime. Nếu không kiểm soát phiên bản, cùng một commit có thể tạo artifact khác nhau ở hai lần chạy. Điều này gây khó cho điều tra, kiểm chứng provenance và so sánh artifact.

Để giữ khả năng tái lập:

- Dùng manifest phiên bản cho image và toolchain.
- Cố định dependency bằng lockfile và nguồn registry được phê duyệt.
- Ghi nhận compiler, SDK, build flags và phiên bản công cụ quan trọng.
- Dùng image digest hoặc version bất biến cho job phát hành.
- Tránh tải `latest` hoặc cập nhật công cụ ngầm trong mỗi lần chạy.
- Tạo lại artifact sau khi cập nhật toolchain; không tuyên bố artifact cũ được tạo bằng môi trường mới.
- Liên kết digest artifact với runner image, source revision và provenance.

Không nên giữ phiên bản có lỗ hổng chỉ để duy trì byte-for-byte reproducibility. Khi cần cập nhật bảo mật, tạo một toolchain version mới, chạy kiểm thử và phát hành artifact mới. Ghi lại thay đổi môi trường trong provenance để reviewer hiểu vì sao digest thay đổi dù source revision không đổi.

Cache cũng cần được đánh giá sau khi nâng cấp toolchain. Cache compiler output hoặc dependency đã được tạo bởi phiên bản cũ có thể không tương thích hoặc làm sai kết quả. Dùng cache key bao gồm phiên bản toolchain/image và lockfile; vô hiệu hóa hoặc tái tạo cache khi có thay đổi nền tảng quan trọng.

## 11. Cách ly runner cũ và quay lui an toàn

Khi image mới gặp lỗi, phương án quay lui phải được chuẩn bị trước. Với mô hình image bất biến, có thể giữ image version trước đó để phục hồi dịch vụ. Tuy nhiên, không được quay lại một image chứa lỗ hổng đang bị khai thác mà không có biện pháp bù trừ được chấp thuận.

Quy trình quay lui:

1. Dừng promote và drain runner đang có lỗi.
2. Xác định lỗi thuộc image, agent, toolchain, plugin hay cấu hình bên ngoài.
3. Đánh giá liệu phiên bản trước có chứa lỗ hổng bảo mật đã biết hoặc đã bị khai thác không.
4. Nếu phiên bản trước an toàn và còn được hỗ trợ, khôi phục image đã ký và được phê duyệt trước đó.
5. Nếu không an toàn, giữ runner ở trạng thái cách ly và sửa image mới thay vì quay lại.
6. Xác minh phiên bản thực tế, kết nối, quyền và job kiểm tra sau khi khôi phục.
7. Ghi nhận quyết định, người phê duyệt, phạm vi và thời hạn của mọi ngoại lệ.

Không sửa thủ công image cũ để “chạy tạm” mà không tạo version và bằng chứng mới. Nếu cần hotfix, tạo một image version mới có thay đổi tối thiểu, kiểm tra và phát hành theo quy trình khẩn cấp.

## 12. Xử lý runner không còn được hỗ trợ hoặc lệch chuẩn

Runner dùng hệ điều hành hoặc agent đã hết hỗ trợ không còn nhận bản vá đầy đủ. Runner lệch chuẩn có thể do cài package thủ công, cập nhật dở dang hoặc thay đổi cấu hình ngoài quy trình.

Khi phát hiện:

- Ngừng gán job nhạy cảm vào runner đó.
- Drain hoặc cách ly runner khỏi pool nếu không thể xác minh trạng thái.
- Kiểm tra job gần nhất, quyền truy cập và dữ liệu tồn dư.
- Thu hồi credential có thể đã xuất hiện trên máy.
- Tạo runner mới từ image được hỗ trợ và đã kiểm tra.
- Chuyển workload sang runner mới rồi hủy máy cũ theo quy trình.
- Cập nhật inventory và ghi nhận lý do runner bị loại bỏ.

Ưu tiên thay thế máy lệch chuẩn bằng image sạch thay vì cố sửa từng sai khác trên một host đã tồn tại lâu. Việc tái tạo giúp loại bỏ package không rõ nguồn, file tạm và cấu hình không được kiểm soát.

## 13. Tự động hóa cập nhật nhưng giữ quyền kiểm soát

Tự động hóa giúp giảm độ trễ vá và phát hiện runner lỗi thời, nhưng pipeline cập nhật cũng là một pipeline có quyền thay đổi hạ tầng. Nó cần nguồn đầu vào tin cậy, review và audit như mọi quy trình phát hành.

Có thể tự động:

- Thu thập inventory và phát hiện phiên bản hết hỗ trợ.
- Theo dõi advisory từ nhà cung cấp hệ điều hành, runtime, agent và công cụ.
- Tạo pull request cập nhật image manifest hoặc toolchain version.
- Build image thử nghiệm, quét lỗ hổng và tạo SBOM.
- Chạy kiểm thử tương thích trên canary runner.
- Báo cáo runner chưa vá hoặc lệch baseline.

Các hành động cần bảo vệ riêng:

- Promote image vào runner pool phát hành/production.
- Thay đổi trust policy, runner group hoặc network rule.
- Cấp quyền quản trị runner hoặc đăng ký runner mới vào pool đặc quyền.
- Thay đổi công cụ ký, trust root hoặc signing agent.
- Tắt kiểm tra bảo mật hoặc gia hạn ngoại lệ.

Bot cập nhật có thể tạo pull request và báo cáo finding, nhưng không nên tự có quyền bỏ qua review, cấp credential production và triển khai image đặc quyền. Tách vai trò tạo thay đổi, phê duyệt và promote giúp tránh một lỗi trong hệ thống cập nhật có thể tự đưa image không an toàn vào mọi runner.

## 14. Kiểm toán vòng đời cập nhật

Để truy xuất một artifact đã phát hành, nhóm cần biết nó được build trên runner nào và runner đó có trạng thái gì tại thời điểm build. Audit của cập nhật runner nên liên kết được image version với job và artifact.

Thông tin cần lưu:

- Runner ID, pool/group và loại job được phép chạy.
- OS image digest/version, package inventory và SBOM.
- Runner agent version, plugin/action version và toolchain manifest.
- Nguồn image/package và kết quả xác minh chữ ký/checksum.
- Vulnerability scan, policy result và ngoại lệ được chấp thuận.
- Pull request hoặc change record cập nhật, người review và người promote.
- Thời điểm drain, update, reboot, test và đưa runner trở lại pool.
- Job ID, source revision, workflow revision và artifact digest được tạo sau cập nhật.
- Sự cố, rollback, cách ly hoặc thu hồi image cũ.

Log cập nhật nên được lưu ở nơi runner không thể tự sửa hoặc xóa. Không ghi token, private key hoặc secret trong log triển khai image. Với signing service, ghi key ID hoặc danh tính ký ở mức metadata thay vì ghi material của khóa.

## 15. Những lỗi cập nhật thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ cập nhật runner agent | OS, runtime hoặc toolchain vẫn có thể chứa lỗ hổng | Quản lý inventory và vá toàn bộ lớp thực thi |
| Dùng image/hệ điều hành hết hỗ trợ | Không còn nhận bản vá bảo mật | Lập kế hoạch nâng cấp và thay thế trước EOL |
| Cài `latest` trong mỗi lần chạy | Kết quả build thay đổi và khó truy xuất | Dùng manifest phiên bản và image đã kiểm duyệt |
| Sửa thủ công máy runner dài hạn | Trạng thái lệch chuẩn và khó tái tạo | Tạo image mới hoặc quản lý cấu hình có version |
| Cập nhật agent khi job đang chạy | Job lỗi, workspace không nhất quán hoặc mất audit | Drain runner và cập nhật ngoài thời gian thực thi |
| Không xác minh nguồn gói cập nhật | Có thể cài binary bị thay thế | Dùng nguồn tin cậy, xác minh chữ ký/checksum |
| Dùng chung image cho runner PR và production | Job ít tin cậy có thể tiếp cận công cụ/credential không cần thiết | Tách image và pool theo mức tin cậy |
| Chỉ quét image khi tạo lần đầu | Lỗ hổng mới xuất hiện mà image không được đánh giá lại | Quét lại định kỳ và khi có advisory quan trọng |
| Quay lui về image có lỗ hổng đã biết | Runner trở lại trạng thái dễ bị khai thác | Chỉ rollback sang bản còn an toàn; nếu không thì cách ly và hotfix |
| Không gắn runner version với artifact | Khó điều tra nguồn gốc và tác động của thay đổi toolchain | Ghi runner image, toolchain và digest vào provenance |

## 16. Checklist cập nhật hệ điều hành, công cụ và agent

- [ ] Có inventory hệ điều hành, image, runtime, compiler, tool, agent và plugin trên từng runner pool.
- [ ] Mỗi runner pool có chủ sở hữu và mục đích sử dụng rõ ràng.
- [ ] Hệ điều hành và runner agent còn được hỗ trợ; có lịch thay thế trước EOL.
- [ ] Bản cập nhật đến từ nguồn tin cậy và được xác minh chữ ký/checksum khi nhà cung cấp hỗ trợ.
- [ ] Image runner được tạo bất biến, có version/digest, SBOM và provenance.
- [ ] Toolchain được cố định trong manifest; tránh cài phiên bản trôi nổi trong job phát hành.
- [ ] Action/plugin bên ngoài được pin theo commit SHA hoặc phiên bản bất biến đã duyệt.
- [ ] Runner được drain trước khi cập nhật agent hoặc reboot.
- [ ] Cập nhật được triển khai theo canary, development, staging và production phù hợp với rủi ro.
- [ ] Kiểm tra sau cập nhật đối chiếu phiên bản thực tế, lỗ hổng, quyền và kết nối.
- [ ] Cache được phân vùng hoặc tái tạo khi toolchain/image thay đổi.
- [ ] Có kế hoạch rollback an toàn, không quay về image có lỗ hổng chưa xử lý.
- [ ] Runner hết hỗ trợ hoặc lệch chuẩn được cách ly và thay bằng image sạch.
- [ ] Audit liên kết image/agent/toolchain version với job, revision và artifact digest.
- [ ] Ngoại lệ vá có owner, lý do, biện pháp bù trừ và ngày hết hạn.

Cập nhật hệ điều hành, công cụ và runner agent là một phần của chuỗi tin cậy tạo ra artifact. Khi inventory chính xác, nguồn cập nhật được xác minh, image được quản lý theo phiên bản bất biến và thay đổi được triển khai qua các vòng kiểm thử, nhóm vừa giảm cửa sổ tồn tại của lỗ hổng vừa giữ được khả năng tái lập và truy xuất nguồn gốc bản dựng. Runner đã vá và có thể kiểm toán giúp bảo vệ các bước tiếp theo của pipeline, từ kiểm thử và ký đến phát hành và triển khai.
