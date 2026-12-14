# Tách quyền ghi cache của mã đóng góp với luồng công bố

Cache giúp pipeline CI/CD giảm thời gian tải dependency, khởi tạo toolchain và thực hiện build lặp lại. Tuy nhiên, cache là dữ liệu được tạo ở một lần chạy và có thể được lần chạy khác khôi phục. Nếu mã đóng góp từ pull request hoặc fork được phép ghi vào vùng cache mà luồng release tin cậy có thể đọc, một lần chạy không tin cậy có thể chuẩn bị dữ liệu khiến job phát hành sử dụng mã, binary hoặc cấu hình do attacker kiểm soát. Đây là rủi ro cache poisoning.

Cần tách quyền ghi cache theo ranh giới tin cậy. Job xử lý mã chưa review chỉ được ghi vào vùng cache riêng của nó; job build/release tin cậy không được khôi phục dữ liệu do vùng không tin cậy tạo ra. Quyền ghi cache cũng phải độc lập với quyền publish package, ký artifact hoặc deploy. Cache chỉ là cơ chế tối ưu hiệu năng, không phải bằng chứng rằng nội dung đã được kiểm tra, phê duyệt hay tạo ra bởi một builder tin cậy.

Bài học này tập trung vào thiết kế quyền đọc/ghi cache giữa mã đóng góp và luồng công bố, cách tổ chức key và namespace, cách xác minh dữ liệu được khôi phục, cũng như cách kiểm thử để chứng minh cache không trở thành đường vượt qua security gate.

## 1. Phân biệt cache, artifact và dependency

Ba loại dữ liệu này thường bị đặt chung trong một kho lưu trữ nhưng có mục đích và mức tin cậy khác nhau.

| Loại dữ liệu | Mục đích | Ví dụ | Có thể dùng làm bằng chứng phát hành? |
|---|---|---|---|
| Cache | Tăng tốc lần chạy sau | Package download cache, compiler cache, tool cache | Không, trừ khi được xác minh lại theo quy trình độc lập |
| Artifact của lần chạy | Trao đổi kết quả giữa các job hoặc lưu đầu ra build | Binary, package, test report, SBOM | Có thể, nếu gắn với run/commit, digest và provenance được xác minh |
| Dependency từ nguồn chính thức | Thành phần đầu vào được dự án khai báo | Package, module, base image | Chỉ khi nguồn, phiên bản và integrity đáp ứng policy |

Cache thường có thể được tái tạo nếu bị xóa. Artifact phát hành là đầu ra cần truy vết và bảo vệ tính toàn vẹn. Dependency là đầu vào cần xác minh nguồn và nội dung. Không dùng cache như kho artifact chính thức và không coi việc khôi phục cache thành công là bằng chứng rằng nội dung an toàn.

Một cache có thể chứa package đã tải, object build, generated source hoặc binary. Mức rủi ro phụ thuộc nội dung: cache package manager có thể chứa package được cài đặt và chạy script; compiler cache có thể ảnh hưởng kết quả build; cache workspace có thể chứa cả file cấu hình và credential. Cần phân loại cache theo loại dữ liệu và cách dữ liệu được sử dụng.

## 2. Xác định ranh giới tin cậy của các luồng pipeline

Một repository thường có nhiều nguồn chạy pipeline:

- Pull request từ contributor nội bộ.
- Pull request từ fork bên ngoài.
- Push lên branch tính năng.
- Push hoặc merge vào branch được bảo vệ.
- Tag phát hành.
- Workflow chạy theo lịch.
- Workflow phát hành hoặc deploy được khởi chạy thủ công.

Các nguồn này không có cùng mức tin cậy. Mã trong pull request có thể thay đổi build script, package hook, test và workflow. Ngay cả khi token của job chỉ có quyền đọc, mã chạy trong job vẫn có thể ghi cache nếu nền tảng hoặc backend cho phép.

Có thể chia thành ba miền:

| Miền | Nguồn | Quyền cache phù hợp |
|---|---|---|
| Không tin cậy | Fork, pull request chưa review, branch đóng góp | Chỉ ghi namespace riêng; không ghi cache dùng chung với release |
| Đã kiểm soát | Branch nội bộ có review hoặc branch được bảo vệ | Đọc cache đã duyệt; ghi cache của miền tin cậy theo policy |
| Công bố | Job build/release/deploy đã qua gate | Chỉ đọc cache được phép; không phụ thuộc cache do miền không tin cậy ghi |

Phân loại phải dựa trên nguồn sự kiện, repository, ref, trạng thái review và chính sách bảo vệ. Không coi contributor là đáng tin chỉ vì họ có tài khoản trong tổ chức. Một tài khoản nội bộ có thể bị chiếm quyền hoặc branch có thể chứa thay đổi chưa review.

## 3. Cache poisoning xảy ra như thế nào?

Cache poisoning xảy ra khi dữ liệu do một nguồn không đáng tin tạo ra được lưu lại và sau đó được một job tin cậy sử dụng như thể dữ liệu đó hợp lệ.

Một chuỗi tấn công khái quát:

~~~mermaid
flowchart TD
    A["Pull request chứa thay đổi không tin cậy"] --> B["Job CI chạy script hoặc build"]
    B --> C["Job ghi dữ liệu vào cache dùng chung"]
    C --> D["Luồng release khôi phục cache đó"]
    D --> E["Build hoặc publish sử dụng dữ liệu bị thao túng"]
    E --> F["Artifact phát hành bị ảnh hưởng"]
~~~

Các dạng đầu độc thường gặp:

- Ghi binary hoặc object build đã bị sửa vào cache compiler.
- Thay package hoặc archive trong cache dependency.
- Đưa script, plugin hoặc generated source độc hại vào cache.
- Tạo cache key trùng hoặc gần trùng với key của job tin cậy.
- Lợi dụng restore prefix để job tin cậy khôi phục cache không đúng miền.
- Đưa symlink hoặc cấu trúc file bất thường khiến dữ liệu được giải nén vào vị trí ngoài dự kiến.
- Ghi file cấu hình hoặc metadata khiến công cụ chọn nguồn tải hoặc compiler khác.
- Tạo dữ liệu cache không tương thích làm job bỏ qua bước kiểm tra hoặc dùng fallback không an toàn.

Cache poisoning không nhất thiết yêu cầu ghi đè một cache đã tồn tại. Một số hệ thống chỉ cho phép tạo cache mới theo key và giữ cache bất biến sau khi tạo; attacker vẫn có thể thắng cuộc đua tạo key trước, tạo key gần đúng hoặc làm job tin cậy khôi phục nhầm cache qua prefix/fallback. Vì vậy, bất biến theo key không thay thế phân tách namespace và quyền ghi.

## 4. Nguyên tắc cốt lõi: tách quyền ghi khỏi luồng công bố

Job chạy mã đóng góp không được có khả năng ghi vào cache mà job release có thể khôi phục. Đây là ranh giới chính cần thực thi.

Các nguyên tắc:

1. Mỗi miền tin cậy có namespace hoặc backend cache riêng.
2. Job không tin cậy chỉ được ghi vào namespace của chính nó.
3. Job release chỉ đọc cache được tạo bởi miền tin cậy hoặc nguồn đã xác minh.
4. Không dùng chung credential ghi cache giữa contributor và release.
5. Không cấp quyền publish package, ký artifact hoặc deploy chỉ để cho phép job lưu cache.
6. Cache không được quyết định security gate hoặc thay thế bước build cần thiết.
7. Nội dung khôi phục phải được kiểm tra trước khi thực thi hoặc đưa vào artifact.
8. Nếu nền tảng không hỗ trợ ACL đủ chi tiết, dùng backend/pool riêng hoặc tắt thao tác save cache cho job không tin cậy.

Một cách triển khai là dùng hai kho hoặc hai namespace: untrusted-pr và trusted-build. Job PR chỉ có quyền ghi untrusted-pr; job release không đọc namespace này. Job release có thể dùng cache riêng được tạo từ branch được bảo vệ hoặc mirror dependency đã xác minh.

Không dựa vào tên key như trusted- để tạo bảo mật nếu mọi job vẫn có quyền ghi cùng một kho. Ranh giới phải được thực thi bằng quyền của nền tảng, credential, ACL, project/bucket riêng hoặc chính sách runner.

## 5. Thiết kế namespace và cache key

Cache key xác định dữ liệu được lưu và khôi phục. Key tốt giúp tránh va chạm ngoài ý muốn, nhưng key không phải cơ chế xác thực người ghi.

Một key có thể bao gồm:

- Miền tin cậy hoặc loại workflow.
- Repository hoặc project ID.
- Hệ điều hành và kiến trúc.
- Phiên bản compiler, runtime và package manager.
- Hash của lockfile hoặc manifest.
- Cấu hình build có ảnh hưởng đến nội dung cache.
- Phiên bản schema cache khi định dạng lưu trữ thay đổi.

Ví dụ cấu trúc khái niệm:

~~~text
trusted-build/<repo-id>/<os>-<arch>/<toolchain>/<lockfile-hash>
untrusted-pr/<repo-id>/<pr-id>/<os>-<arch>/<toolchain>/<lockfile-hash>
~~~

Không đưa secret, token, tên người dùng nhạy cảm hoặc dữ liệu cá nhân vào key. Key thường xuất hiện trong log và metadata. Dùng ID ổn định thay vì chuỗi do contributor tùy ý cung cấp.

Các nguyên tắc thiết kế:

- Không để key của job không tin cậy trùng với key của release.
- Không dùng restore prefix rộng khiến job tin cậy có thể khôi phục cache của miền khác.
- Đưa trust domain vào key nhưng vẫn kiểm soát ACL ở backend.
- Bao gồm hash lockfile để thay đổi dependency tạo cache key mới.
- Bao gồm toolchain/OS/architecture để tránh dùng dữ liệu không tương thích.
- Version hóa schema cache khi cấu trúc hoặc định dạng thay đổi.
- Tránh dùng branch name do người dùng kiểm soát làm thành phần duy nhất để phân quyền.

Nếu key chứa branch hoặc pull request number, vẫn cần kiểm tra quyền ghi. Attacker có thể tạo branch có tên giống pattern dự kiến hoặc tác động vào logic fallback. Không cho phép input không tin cậy tự chọn namespace hoặc key prefix của cache tin cậy.

## 6. Kiểm soát restore key và fallback

Nhiều cache action hỗ trợ restore key hoặc prefix để tìm cache gần khớp khi key chính xác không tồn tại. Cơ chế này hữu ích cho hiệu năng nhưng có thể mở rộng tập dữ liệu được khôi phục.

Cần rà soát:

- Thứ tự tìm cache chính xác và fallback.
- Prefix nào được phép khớp.
- Cache từ branch hoặc scope nào có thể được đọc.
- Cache được tạo từ pull request/fork có thể được khôi phục ở context nào.
- Hành vi khi nhiều cache cùng khớp.
- Cách hệ thống chọn cache mới nhất hoặc cache đầu tiên.
- Cache cũ có thể còn tồn tại sau khi policy thay đổi hay không.

Với job release, tránh restore prefix có thể khớp namespace của pull request hoặc branch không tin cậy. Nếu cần fallback, chỉ cho phép trong cùng trust domain và cùng loại dữ liệu. Với cache chứa compiler object hoặc binary, nên dùng key chính xác hoặc xác minh nội dung mạnh hơn thay vì fallback rộng.

Không giả định quy tắc truy cập cache giống nhau giữa các nền tảng. Hãy đọc tài liệu hiện hành của CI provider, thử bằng repository/fork thử nghiệm và kiểm tra quyền đọc/ghi thực tế. Một số nền tảng có quy tắc branch scope riêng; một số backend cache tự quản lý chỉ áp dụng ACL ở cấp bucket hoặc project.

## 7. Phân quyền backend cache

Khi dùng object storage hoặc cache service tự quản lý, có thể tách quyền theo namespace hoặc bucket.

| Principal | Quyền phù hợp | Quyền cần tránh |
|---|---|---|
| PR runner không tin cậy | Ghi vào prefix riêng của PR; đọc cache công khai/đã duyệt nếu cần | Ghi prefix trusted, xóa cache toàn cục, publish artifact |
| CI runner trusted | Đọc cache trusted và ghi cache trusted theo project | Ghi cache của project khác nếu không cần |
| Release job | Đọc cache trusted đã được phép | Đọc cache untrusted; ghi cache toàn cục; quản trị backend |
| Cache maintenance service | Xóa cache theo retention và policy | Đọc secret hoặc publish artifact |
| Administrator | Quản trị ACL, quota và audit | Dùng tài khoản admin trong workflow thường ngày |

Nên dùng workload identity hoặc credential ngắn hạn cho backend. Nếu phải dùng access key tĩnh, scope nó vào prefix/bucket cần thiết và xoay vòng theo chính sách. Không đặt credential quản trị cache trong job PR.

Tách quyền đọc và ghi khi backend hỗ trợ. Một job release có thể chỉ cần đọc cache; nó không cần quyền xóa hoặc sửa cache. Một job PR có thể cần ghi cache riêng nhưng không cần quyền liệt kê toàn bộ bucket hoặc truy cập metadata của project khác.

Nếu backend chỉ hỗ trợ quyền ở cấp toàn bucket, hãy tách bucket hoặc project theo trust domain. Nếu không thể tạo ranh giới đủ hẹp, không dùng cache chung giữa mã đóng góp và luồng công bố.

## 8. Chọn loại dữ liệu được phép cache

Không phải dữ liệu nào cũng nên được cache. Hãy lập allowlist đường dẫn và loại dữ liệu.

| Dữ liệu | Khuyến nghị | Lý do |
|---|---|---|
| Package download cache | Có thể cache với lockfile, registry và integrity verification | Có thể tái tạo và xác minh từ nguồn |
| Compiler cache | Chỉ dùng trong trust domain phù hợp; kiểm tra key và toolchain | Cache có thể ảnh hưởng nội dung binary |
| Tool download cache | Chỉ dùng khi checksum/signature được xác minh | Binary được thực thi trong runner |
| Build output/binary | Ưu tiên artifact riêng có digest/provenance | Không nên dùng cache như nguồn phát hành |
| Workspace đầy đủ | Tránh cache | Có thể chứa file thừa, secret hoặc dữ liệu không tin cậy |
| Credential/config secret | Tuyệt đối không cache | Làm secret tồn tại lâu và lan sang job khác |
| Test report/log | Lưu như artifact có retention phù hợp nếu cần | Không phải cache đầu vào của build |
| Generated source | Chỉ cache nếu có thể tái tạo và kiểm tra nguồn | Có thể ảnh hưởng mã được compile |
| Container layer cache | Dùng namespace theo trust domain và builder; không chứa secret | Layer có thể ảnh hưởng build hoặc làm lộ dữ liệu |

Cache chỉ nên chứa dữ liệu có thể tái tạo hoặc có thể xác minh. Không cache file .env, private key, token, cloud credential, Docker auth config, kubeconfig, signing material hoặc bất kỳ file nào chứa secret.

Dùng allowlist path thay vì cache toàn bộ workspace. Nếu công cụ lưu cache trong thư mục mặc định, hãy xác minh thư mục đó không chứa token hoặc config nhạy cảm trước khi upload.

## 9. Không chia sẻ cache ghi được giữa job không tin cậy và job phát hành

Một mô hình an toàn là cho phép đọc một số cache dùng chung đã được kiểm soát nhưng tách hoàn toàn quyền ghi.

Ví dụ:

- Job PR có thể đọc cache dependency đã được tạo và xác minh từ trusted branch.
- Job PR chỉ ghi cache trong namespace riêng của PR.
- Job merge/trusted build có thể đọc cache trusted và ghi cache trusted sau khi branch protection và gate đạt.
- Job release chỉ đọc cache trusted theo key chính xác hoặc fallback trong cùng miền.
- Job release tạo artifact mới, xác minh digest/provenance và publish bằng credential riêng.

Cần xác minh nền tảng có cho phép job PR đọc cache của base/default branch hay không, và có cho phép ghi ngược lại hay không. Không suy luận quyền ghi từ quyền đọc. Với backend tự quản lý, ACL nên thể hiện rõ hai hướng này.

Nếu dùng cache dependency chung để giảm thời gian cài đặt, dữ liệu package vẫn cần được kiểm tra integrity và nguồn registry. Cache đọc được từ trusted branch không có nghĩa package bên trong được miễn scan hoặc xác minh.

## 10. Tách cache khỏi quyền publish và deploy

Cache storage và artifact registry có mục đích khác nhau. Một job có quyền ghi cache không nên tự động nhận quyền publish package, tạo release, ký binary hoặc deploy.

Tách credential theo job:

- Job kiểm tra PR: token đọc source; quyền ghi cache riêng của PR nếu cần.
- Job build trusted: quyền đọc dependency, ghi cache trusted và tạo artifact candidate.
- Job security gate: đọc source/artifact và ghi kết quả scan.
- Job publish: đọc artifact candidate theo digest, ghi package vào đúng repository.
- Job ký: gọi signing service theo policy và định danh artifact.
- Job deploy: đọc artifact đã publish, nhận role riêng theo environment.

Không tái sử dụng một token có quyền rộng cho cả cache, registry và cloud. Khi một action hoặc script bị xâm nhập, scope nhỏ giúp giới hạn tác động. Credential publish chỉ được cấp sau khi artifact và security gate đạt yêu cầu.

Cache không nên được dùng làm kênh truyền binary giữa job build và publish. Dùng artifact store có định danh run, digest bất biến và quyền truy cập rõ ràng. Job publish cần xác minh artifact đến từ workflow/run được phép, đúng commit và đúng digest.

## 11. Xác minh nội dung cache sau khi khôi phục

Ngay cả cache trong miền trusted cũng có thể lỗi, cũ, hỏng hoặc bị thay đổi do sai cấu hình. Cần xác minh trước khi thực thi hoặc đưa dữ liệu vào artifact.

Các kiểm tra có thể gồm:

- Xác minh checksum/integrity của package theo lockfile hoặc metadata registry.
- Kiểm tra digest của image và tool binary.
- Xác minh chữ ký hoặc provenance nếu thành phần hỗ trợ.
- Kiểm tra version và platform của compiler/toolchain.
- Kiểm tra cấu trúc archive và path trước khi giải nén.
- Từ chối symlink hoặc đường dẫn thoát khỏi thư mục cache theo policy.
- Kiểm tra file permission và owner sau restore.
- Xác minh dữ liệu cache tương ứng với lockfile, config và key hiện tại.
- Rebuild hoặc tải lại khi integrity không đạt.

Không chạy script chỉ vì nó nằm trong cache có key phù hợp. Cache key chứng minh sự khớp của nhãn tìm kiếm, không chứng minh ai tạo dữ liệu hoặc nội dung chưa bị sửa. Với dữ liệu có ảnh hưởng đến binary, cần integrity verification hoặc build lại từ nguồn tin cậy.

Nếu kiểm tra thất bại, xóa hoặc cô lập cache bị nghi ngờ, ghi audit và tải lại từ nguồn chính thức. Không tự động bỏ qua lỗi integrity để tiếp tục release.

## 12. Tránh cache poisoning qua cache key collision và race

Cache key có thể bị dự đoán hoặc tái sử dụng. Một số backend coi cache bất biến sau khi tạo; điều này giảm khả năng ghi đè nhưng vẫn tạo rủi ro nếu attacker có thể tạo key trước hoặc job trusted khôi phục nhầm cache.

Biện pháp:

- Không cho untrusted job ghi vào namespace trusted.
- Không dùng key do contributor kiểm soát trực tiếp.
- Dùng ID repository/project và trust domain trong key.
- Tránh restore prefix có thể khớp nhiều miền.
- Dùng quyền ghi tách biệt ở backend.
- Hạn chế concurrency khi nhiều job cùng lưu một key.
- Chỉ lưu cache sau khi job hoàn thành các bước kiểm tra phù hợp.
- Ghi lại cache key, creator/run ID, commit và trust context.
- Xóa cache nếu phát hiện key collision hoặc nội dung bất thường.

Không dùng timestamp hoặc random suffix làm cơ chế phân quyền. Chúng có thể giảm collision nhưng không ngăn job không tin cậy ghi vào vùng mà job trusted đọc. Ranh giới authorization phải được áp dụng riêng.

## 13. Cache poisoning qua dependency và build scripts

Dependency cache thường chứa package archive, metadata, source hoặc file đã giải nén. Khi package manager restore cache, nó có thể tin rằng dữ liệu đã được tải trước đó và giảm bước kiểm tra hoặc tải lại.

Cần bảo đảm:

- Package manager vẫn xác minh integrity theo lockfile/registry.
- Cache không chứa package được thay thế mà không bị phát hiện.
- Install scripts không chạy với secret hoặc quyền publish.
- Cache key bao gồm lockfile và phiên bản package manager.
- Job untrusted không thể ghi cache được dùng bởi release.
- Registry proxy kiểm soát namespace và nguồn tải.
- Cache bị xóa hoặc tái tạo khi có sự cố supply chain.

Build tool cache có rủi ro tương tự. Compiler daemon hoặc plugin cache có thể ảnh hưởng kết quả build. Không dùng cache từ job không tin cậy cho bản dựng release, kể cả khi cache chỉ chứa object file hoặc output trung gian. Nếu cần tái sử dụng compiler cache, dùng trust domain riêng và kiểm tra tính tương thích, tính toàn vẹn.

## 14. Cache container layer và build system

Container layer cache có thể tăng tốc build, nhưng layer được tái sử dụng có thể chứa output hoặc trạng thái từ một lần chạy khác.

Kiểm soát:

- Tách cache builder theo project và trust domain.
- Không cho pull request ghi cache được release sử dụng.
- Không cache secret mount hoặc file credential.
- Pin base image theo digest và xác minh nguồn.
- Đảm bảo cache key gắn với Dockerfile/build definition, base image, platform và tham số liên quan.
- Xác minh layer và output trước khi publish image.
- Xóa cache sau khi nghi ngờ builder hoặc dependency bị xâm nhập.
- Không dùng cache từ builder không tin cậy cho release production.

BuildKit và các builder hiện đại có cơ chế cache và secret mount riêng. Cần kiểm tra tài liệu của phiên bản đang dùng để hiểu cache export/import, scope và quyền. Secret mount có thể không được lưu vào layer theo thiết kế, nhưng command trong bước build vẫn có thể sao chép secret ra output hoặc cache; cần kiểm tra hành vi thực tế.

## 15. Cache và runner dùng chung

Runner dùng chung làm tăng rủi ro vì cache cục bộ, workspace và daemon có thể tồn tại giữa các job. Nếu job không tin cậy có thể sửa thư mục cache trên host hoặc daemon dùng chung, job trusted chạy sau có thể sử dụng dữ liệu đã bị thay đổi.

Các biện pháp:

- Dùng runner ephemeral cho job không tin cậy.
- Cô lập user, filesystem, container runtime và cache directory.
- Không mount thư mục cache host có quyền ghi cho nhiều trust domain.
- Tách Docker/build daemon hoặc dùng builder riêng theo miền.
- Dọn workspace, temporary directory và cache cục bộ theo policy.
- Không cho job truy cập socket quản trị host hoặc daemon nếu không cần.
- Kiểm tra owner, permission và integrity trước khi tái sử dụng cache local.
- Nếu không thể cô lập cache cục bộ, không dùng runner đó cho cả PR không tin cậy và release.

Xóa workspace không nhất thiết xóa cache global hoặc daemon state. Cần lập inventory các vị trí lưu trữ trên runner: package manager cache, compiler cache, Docker layer cache, tool cache, temporary directory và volume. Mỗi vị trí cần owner và quy tắc cleanup.

## 16. Retention, eviction và thu hồi cache

Cache cũ có thể chứa dependency lỗi thời, phiên bản bị thu hồi hoặc dữ liệu từ cấu hình đã thay đổi. Retention và eviction giúp giảm dữ liệu tồn đọng nhưng không thay thế thu hồi theo sự cố.

Chính sách cần xác định:

- TTL tối đa cho từng loại cache.
- Dung lượng quota theo repository, team và trust domain.
- Điều kiện eviction khi vượt quota.
- Cách xóa cache theo key, namespace hoặc toàn bộ project.
- Quyền ai được xóa cache.
- Xử lý cache khi repository chuyển quyền sở hữu hoặc bị archive.
- Quy trình purge khi dependency, runner hoặc cache backend bị xâm nhập.
- Audit về creator, lần sử dụng, lần xóa và lý do.

Không cho job contributor quyền xóa cache trusted của nhóm khác. Quyền maintenance nên tách khỏi quyền ghi cache thường ngày. Khi cần purge diện rộng, thực hiện bằng danh tính quản trị có audit và xác định rõ phạm vi để tránh làm gián đoạn mọi pipeline.

Cache bị nghi đầu độc cần được vô hiệu hóa ngay trong phạm vi liên quan. Việc chờ TTL hết hạn có thể khiến release tiếp tục khôi phục dữ liệu nguy hiểm.

## 17. Thiết kế luồng build và publish an toàn

Một luồng tham chiếu:

~~~mermaid
flowchart TD
    A["Pull request / fork"] --> B["Untrusted CI"]
    B --> C["Chỉ ghi cache namespace PR"]
    B --> D["Test và scan không có secret phát hành"]
    E["Merge vào branch được bảo vệ"] --> F["Trusted build"]
    F --> G["Chỉ đọc cache trusted"]
    F --> H["Tạo artifact candidate"]
    H --> I["Kiểm tra digest, SBOM và provenance"]
    I --> J{"Security gate đạt?"}
    J -->|Không| K["Dừng và ghi audit"]
    J -->|Có| L["Publish job với credential riêng"]
    L --> M["Artifact registry"]
    M --> N["Deploy job theo environment policy"]
~~~

Trong mô hình này, cache PR không có đường đọc vào luồng release. Trusted build có thể dùng cache trusted để tối ưu, nhưng artifact candidate được tạo và kiểm tra riêng. Publish job nhận artifact theo digest và credential chỉ dùng cho registry. Deploy job xác minh artifact và dùng identity riêng theo môi trường.

Nếu nền tảng không hỗ trợ cache namespace hoặc ACL đủ chi tiết, có thể tắt save cache trong job PR, dùng cache backend riêng cho fork, hoặc dùng runner pool riêng. Đừng cố mô phỏng phân quyền bằng tên key khi backend không thực thi quyền tương ứng.

## 18. Ví dụ cấu hình GitHub Actions theo trust domain

Ví dụ khái niệm cho job pull request chỉ dùng cache riêng:

~~~yaml
name: Pull request checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: vendor/checkout@FULL_REVIEWED_COMMIT_SHA
      - name: Restore PR-scoped cache
        uses: vendor/cache-restore@FULL_REVIEWED_CACHE_ACTION_SHA
        with:
          path: ~/.cache/tool
          key: pr-PR_ID-OS-LOCKFILE_HASH
      - name: Test
        run: ./scripts/test.sh
      - name: Save PR-scoped cache
        uses: vendor/cache-save@FULL_REVIEWED_CACHE_ACTION_SHA
        with:
          path: ~/.cache/tool
          key: pr-PR_ID-OS-LOCKFILE_HASH
~~~

Ví dụ chỉ minh họa việc dùng key có phạm vi pull request. Trong triển khai thực tế, cần xác minh quy tắc cache scope của nền tảng, quyền token, khả năng truy cập cache từ base/default branch và hành vi với fork. Key có tiền tố PR không tự tạo ACL; job release phải không có đường restore cache do PR tạo ra.

Job release nên dùng cache riêng từ miền trusted hoặc bỏ cache nếu không thể bảo đảm nguồn gốc. Pin action theo commit SHA đầy đủ, khóa lockfile và xác minh integrity package. Các chuỗi FULL_REVIEWED_* là placeholder cần thay bằng commit SHA đã kiểm tra, không dùng như cấu hình trực tiếp.

## 19. Kiểm thử quyền cache và các đường bị từ chối

Không chỉ kiểm tra job trusted khôi phục cache thành công. Cần chứng minh contributor không thể ghi hoặc thay đổi cache mà release sử dụng.

Ma trận kiểm thử gợi ý:

| Trường hợp | Kết quả mong muốn |
|---|---|
| Fork PR cố ghi cache trusted | Bị từ chối ở backend hoặc job không có credential/quyền |
| PR ghi cache namespace riêng | Được phép trong quota và scope của PR |
| Release restore cache trusted | Chỉ khôi phục cache từ miền trusted |
| Release thử restore prefix PR | Không tìm thấy hoặc bị policy từ chối |
| Hai job tạo cùng key | Không làm thay đổi nguồn cache tin cậy hoặc gây nhầm trust domain |
| Cache chứa file giả mạo | Integrity check thất bại và cache bị loại |
| Cache có symlink/path bất thường | Restore bị từ chối hoặc giải nén trong sandbox an toàn |
| Lockfile thay đổi | Key mới được tạo hoặc dependency được xác minh lại |
| Job PR bị hủy | Không để lại process hoặc cache upload ngoài phạm vi |
| Cache backend credential bị thu hồi | Job không thể tiếp tục ghi bằng credential cũ |
| Cache trusted hết hạn | Pipeline tải lại từ nguồn được phép |
| Cache bị đánh dấu độc hại | Không còn được restore; các run liên quan được điều tra |

Dùng marker file hoặc nội dung thử nghiệm vô hại để kiểm tra nguồn cache và quyền đọc/ghi. Không dùng payload độc hại thật. Ghi lại run ID, principal, namespace, key và kết quả allow/deny.

## 20. Audit và truy vết cache

Khi artifact release có vấn đề, cần biết cache nào đã được khôi phục và ai đã ghi nó. Audit nên ghi:

- Repository/project và trust domain.
- Event type, actor, workflow run ID và commit SHA.
- Cache backend, namespace, key và restore key đã khớp.
- Principal thực hiện read/write/delete.
- Creator run ID và thời điểm tạo cache.
- Toolchain, OS/architecture và lockfile hash liên quan.
- Kết quả integrity verification.
- Cache miss, fallback, eviction và purge event.
- Artifact digest và provenance của lần build sử dụng cache.
- Quyết định security gate và người phê duyệt ngoại lệ nếu có.

Không ghi secret hoặc dữ liệu nhạy cảm nằm trong cache. Log cache cần được bảo vệ khỏi job có quyền ghi cache; nếu chính job có thể xóa audit của nó, bằng chứng không đáng tin cậy. Gửi audit đến hệ thống lưu trữ có quyền độc lập và retention phù hợp.

Nên có khả năng trả lời: artifact này đã được build từ commit nào; cache nào đã được khôi phục; cache do run nào tạo; run đó thuộc trust domain nào; nội dung đã được xác minh ra sao; và publish job đã dùng credential nào.

## 21. Những sai lầm thường gặp

- **Dùng chung cache cho mọi branch:** mã chưa review có thể ảnh hưởng dữ liệu của release.
- **Tin tiền tố key:** key khác tên nhưng backend vẫn cho phép ghi vào cùng vùng.
- **Restore prefix quá rộng:** job trusted có thể khôi phục cache từ miền không tin cậy.
- **Coi cache bất biến là an toàn:** attacker có thể tạo cache trước hoặc lợi dụng key collision.
- **Cache toàn bộ workspace:** kéo theo secret, file tạm và output không tin cậy.
- **Dùng cache làm artifact phát hành:** mất liên kết rõ ràng giữa run, digest và provenance.
- **Cấp cùng credential cho cache và registry:** một job bị xâm nhập có thể ghi package hoặc phát hành.
- **Không xác minh package sau restore:** dữ liệu bị thay đổi vẫn được thực thi.
- **Chia sẻ Docker daemon/cache host:** job PR có thể ảnh hưởng build tin cậy.
- **Không purge cache khi có sự cố:** dữ liệu nghi độc hại tiếp tục được sử dụng.
- **Không kiểm thử đường bị từ chối:** chỉ biết luồng hợp lệ chạy, không biết ranh giới có hiệu lực hay không.

## 22. Tiêu chí hoàn thành một vòng phân tách quyền cache

Một pipeline có thể được xem là tách quyền cache đúng khi:

1. Các trust domain của PR/fork, trusted build và release được xác định.
2. Cache namespace hoặc backend được tách theo trust domain.
3. Job không tin cậy không có quyền ghi cache mà release có thể đọc.
4. Job release chỉ đọc cache trusted hoặc dữ liệu được xác minh.
5. Restore prefix và fallback không vượt qua ranh giới tin cậy.
6. Cache key gắn với repository, trust domain, toolchain và dependency/config cần thiết.
7. Chỉ cache loại dữ liệu có thể tái tạo hoặc kiểm tra integrity; không cache secret.
8. Cache không được dùng thay artifact phát hành hoặc bằng chứng provenance.
9. Quyền ghi cache tách biệt với quyền publish, ký và deploy.
10. Cache backend có ACL, quota, retention và audit phù hợp.
11. Runner, builder và cache local được cô lập giữa workload không tin cậy và release.
12. Có kiểm thử chứng minh thao tác ghi/restore ngoài phạm vi bị từ chối.
13. Có quy trình purge và điều tra cache bị nghi đầu độc.
14. Artifact phát hành được liên kết với run, commit, digest và provenance đã xác minh.

Nếu nền tảng không hỗ trợ phân tách quyền cần thiết, hãy dùng backend hoặc runner pool riêng, hoặc tắt lưu cache cho job không tin cậy. Không đánh dấu kiểm soát đạt chỉ vì cache key có tên khác nhau.

## 23. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế cache và ranh giới tin cậy trong CI/CD:

- **GitHub Actions documentation – Dependency caching:** phạm vi truy cập cache, key, restore key và hành vi theo branch.
- **GitHub Actions documentation – Secure use reference:** bảo vệ workflow, token, action và dữ liệu không tin cậy.
- **GitLab CI/CD caching documentation:** cache key, policy pull/push và phạm vi cache theo runner/job.
- **Docker Build documentation – Cache backends:** cấu hình import/export cache và kiểm soát builder.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro pipeline, cache và quyền runner.
- **SLSA:** provenance và mức bảo đảm của quy trình build.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành bảo vệ quy trình build và phát hành.

Hành vi cache cụ thể phụ thuộc CI provider, backend, runner và cấu hình key/fallback. Hãy kiểm tra tài liệu phiên bản đang dùng, xác minh ACL thực tế và thử cả trường hợp được phép lẫn bị từ chối. Mục tiêu là bảo đảm dữ liệu do mã đóng góp tạo ra không thể đi vào luồng công bố nếu chưa được xác minh độc lập.
