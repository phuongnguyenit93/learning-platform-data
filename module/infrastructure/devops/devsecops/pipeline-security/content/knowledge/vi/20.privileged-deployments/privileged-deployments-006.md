# Tránh dựng hoặc chạy mã chưa tin cậy trong job có quyền sản xuất

Job triển khai production thường cần quyền rất nhạy cảm: nhận workload identity từ cloud, truy cập cluster, cập nhật dịch vụ, ghi registry, thay đổi cấu hình hoặc điều khiển hạ tầng. Nếu job đó đồng thời checkout, cài dependency, chạy test, thực thi build script hoặc chạy mã do contributor cung cấp, mọi lệnh trong source đều có thể kế thừa quyền của job. Một thay đổi độc hại trong pull request, package hook, build plugin hoặc script có thể đọc credential, sử dụng token OIDC, truy cập network nội bộ hoặc thay đổi tài nguyên production.

Nguyên tắc bảo vệ là tách việc xử lý mã khỏi quyền sản xuất. Mã chưa được tin cậy có thể được kiểm tra trong job cô lập với quyền tối thiểu, nhưng không được chạy trong job có credential production hoặc trên runner có khả năng truy cập hệ thống production. Job triển khai chỉ nhận artifact bất biến đã được tạo và xác minh, sau đó thực hiện một tập thao tác triển khai được kiểm soát bằng công cụ đã phê duyệt.

Bài học này tập trung vào ranh giới giữa build/test và deploy, cách phân loại nguồn mã, cách cấp credential, cô lập runner, xác minh artifact và thiết kế job production không thực thi script từ repository. Mục tiêu là ngăn mã chưa tin cậy kế thừa quyền triển khai hoặc trở thành đường thực thi lệnh trong môi trường production.

## 1. Vì sao job production không được chạy mã chưa tin cậy?

Trong CI/CD, mọi lệnh được thực thi trong job có thể sử dụng những quyền mà job hoặc runner đang có. Các nguồn lệnh không chỉ là script được gọi trực tiếp mà còn có thể đến từ:

- Build script, Makefile, shell script và task runner.
- Package manager lifecycle hook hoặc install script.
- Compiler plugin, build plugin và code generator.
- Test, test fixture và helper script.
- Container build definition và entrypoint.
- Git hook hoặc tool được tải về trong quá trình build.
- Action, plugin hoặc reusable workflow.
- File cấu hình khiến công cụ gọi executable hoặc URL khác.
- Dependency bị thay thế hoặc bị xâm nhập.

Nếu một job có production token, cloud role, signing permission hoặc quyền truy cập cluster, mã chạy trong job có thể tìm cách sử dụng các quyền đó. Việc chỉ đặt secret ở một step không đảm bảo an toàn nếu các tiến trình con, action khác hoặc shell cùng job có thể truy cập environment, filesystem hoặc process context.

Job production phải được xem như một vùng đặc quyền riêng. Chỉ những thao tác cần thiết để triển khai artifact đã xác minh mới được phép chạy trong vùng này.

## 2. Phân loại nguồn mã theo mức độ tin cậy

Không phải mọi commit trong cùng repository đều có cùng mức tin cậy. Cần phân loại theo nguồn sự kiện, trạng thái review và khả năng kiểm soát workflow.

| Nguồn | Mức tin cậy mặc định | Quyền phù hợp |
|---|---|---|
| Fork pull request | Không tin cậy | Checkout, test và scan với quyền đọc tối thiểu; không có secret production |
| Pull request từ contributor nội bộ | Chưa tin cậy cho đến khi review/merge | Chạy kiểm tra cô lập; không có quyền deploy |
| Branch tính năng | Chưa tin cậy | Build/test không có credential production |
| Branch được bảo vệ sau review | Có thể được dùng cho trusted build theo policy | Build candidate; quyền chỉ giới hạn theo nhu cầu |
| Tag release được bảo vệ | Nguồn phát hành được kiểm soát | Tạo release candidate hoặc kích hoạt release workflow đã xác minh |
| Workflow deploy được phê duyệt | Principal triển khai có thẩm quyền | Chỉ nhận artifact digest và thao tác triển khai cho phép |

Tài khoản nội bộ không tự động làm mã trở nên đáng tin. Tài khoản có thể bị chiếm quyền; reviewer có thể bỏ sót thay đổi; workflow hoặc dependency có thể bị sửa. Ranh giới tin cậy cần dựa trên branch protection, review, workflow identity, provenance và policy, không chỉ dựa vào tên người đóng góp.

## 3. Xác định mọi đường thực thi mã trong build

Một job được gọi là deploy có thể vô tình thực thi mã repository qua nhiều đường. Khi review workflow, cần tìm cả lệnh trực tiếp và hành vi gián tiếp.

Ví dụ:

- Checkout source rồi gọi deploy script.
- Chạy package install hoặc package restore có lifecycle hook.
- Chạy test trước deploy trong cùng job có credential.
- Dùng action đọc file cấu hình rồi thực thi nội dung.
- Build container trong job deploy.
- Chạy Terraform wrapper hoặc Helm plugin từ repository.
- Thực thi script được tải từ URL động.
- Gọi Makefile target mà target phụ thuộc source.
- Đọc file config do pull request thay đổi để chọn command.
- Dùng artifact chứa executable rồi chạy trực tiếp mà chưa xác minh nguồn.

Việc kiểm soát cần dựa trên hành vi thực tế. Một bước có tên prepare hoặc validate vẫn có thể chạy arbitrary code. Hãy xác định mọi process được tạo, dữ liệu đầu vào, quyền của process và khả năng truy cập credential/network.

## 4. Tách ba miền: kiểm tra không tin cậy, build tin cậy và deploy đặc quyền

Một kiến trúc tham chiếu chia pipeline thành ba miền:

| Miền | Công việc | Credential và quyền |
|---|---|---|
| Untrusted validation | Lint, test, scan pull request và fork | Không có secret production; token đọc tối thiểu; runner cô lập |
| Trusted build | Build từ commit đã review trên branch được bảo vệ | Quyền đọc dependency; ghi artifact candidate; không có quyền deploy production |
| Privileged deployment | Xác minh artifact và triển khai tới environment | Workload identity riêng, ngắn hạn và chỉ có quyền deploy cần thiết |

Các miền có thể dùng workflow hoặc runner pool khác nhau. Điều quan trọng là không để một job xử lý mã không tin cậy đồng thời có credential production. Không dùng chung workspace, host cache, daemon hoặc credential giữa các miền nếu chưa có ranh giới cô lập thực sự.

Luồng dữ liệu giữa miền phải đi qua artifact store có quyền truy cập và digest rõ ràng. Không chuyển executable bằng cache dùng chung hoặc thư mục host có quyền ghi từ job untrusted.

## 5. Pull request và fork: chỉ chạy kiểm tra không có quyền sản xuất

Pull request có thể thay đổi source, workflow, build script và dependency. Vì vậy, pipeline xử lý pull request phải được thiết kế như môi trường chạy mã không tin cậy.

Nguyên tắc:

- Không cấp production secret hoặc signing key.
- Không cấp OIDC role có quyền truy cập production.
- Chỉ cấp token với permission cần thiết, thường là đọc source.
- Không dùng self-hosted runner có network hoặc filesystem truy cập production.
- Không dùng cache có quyền ghi hoặc restore chéo với release.
- Không upload artifact vào namespace mà deploy job tin cậy tự động đọc.
- Giới hạn network egress tới nguồn dependency được phép nếu khả thi.
- Không để output của pull request tự quyết định policy hoặc approval.
- Không cho phép pull request sửa workflow gate mà chính nó đang được đánh giá.

Kết quả test của pull request có thể hữu ích cho reviewer nhưng không tự trở thành artifact được phép triển khai. Trusted build sau merge cần tạo artifact mới hoặc xác minh lại artifact theo policy có provenance rõ ràng.

## 6. Cẩn trọng với workflow có quyền cao được kích hoạt bởi pull request

Một số nền tảng có trigger cho phép workflow chạy trong ngữ cảnh repository gốc hoặc nhận quyền cao hơn khi có sự kiện từ pull request. Nếu workflow đó checkout hoặc thực thi mã của pull request, mã không tin cậy có thể chạy với quyền của repository gốc.

Các rủi ro thường gặp:

- Workflow privileged lấy source từ ref của pull request.
- Action chạy script từ branch do contributor kiểm soát.
- Comment hoặc label event được dùng làm input mà không xác minh actor.
- Workflow tải artifact từ run không tin cậy rồi thực thi.
- Token có quyền ghi hoặc OIDC permission được cấp cho job xử lý nội dung do PR kiểm soát.
- Workflow dùng pull_request_target hoặc trigger tương đương rồi checkout head của PR và chạy code.

Cần review trigger, token permissions, checkout ref, artifact source và mọi lệnh thực thi. Nếu cần đọc diff hoặc metadata pull request trong workflow privileged, chỉ xử lý dữ liệu như dữ liệu, không checkout và chạy code từ PR. Dùng workflow untrusted riêng cho test/build và chỉ chuyển metadata/artifact qua ranh giới được xác minh.

## 7. Không checkout source trong job deploy nếu không cần

Job deploy thường không cần toàn bộ source repository. Nếu cần manifest hoặc cấu hình triển khai, hãy cung cấp chúng dưới dạng đầu vào đã review và được quản lý riêng, hoặc dùng deployment bundle bất biến có provenance.

Tránh các mẫu:

- Checkout branch rồi chạy script deploy trong repository.
- Chạy package install trong job có deploy credential.
- Dùng Makefile hoặc task runner của source để điều khiển production.
- Chạy plugin do repository khai báo trong job có cloud role.
- Tải script triển khai từ URL không pin version/digest.

Nếu cần checkout để đọc metadata, hãy tránh thực thi file từ checkout và giới hạn quyền filesystem. Tốt hơn là job deploy nhận artifact digest cùng metadata đã xác minh từ trusted control plane. Công cụ deploy nên được đóng gói, pin version/digest và vận hành độc lập với source đang được triển khai.

## 8. Không cấp production secret cho build, test và dependency installation

Build thường chạy nhiều thành phần có thể thực thi mã: package hooks, compiler plugin, test helper và script. Các bước này không nên nhận production secret.

Thực hành tốt:

- Không đặt production token ở workflow/global scope.
- Cấp credential chỉ cho job/step cần và chỉ khi cần.
- Dùng token ngắn hạn với scope hẹp.
- Dùng workload identity thay key tĩnh nếu nền tảng hỗ trợ.
- Tách credential đọc dependency khỏi credential publish.
- Tách signing identity khỏi build process.
- Không cấp cluster admin hoặc cloud administrator cho build.
- Không đưa credential vào build args, image layer, cache hoặc artifact.
- Không cho job untrusted truy cập secret manager production.
- Thu hồi credential sau job hoặc theo TTL ngắn.

Nếu build cần tải dependency private, cấp token chỉ đọc cho đúng registry và trong thời gian ngắn. Không dùng token có quyền publish hoặc quản trị registry. Không truyền credential qua command-line argument nếu có thể lộ trong process listing hoặc log.

## 9. Tách OIDC role và quyền cloud theo job

OIDC federation giảm nhu cầu lưu cloud key tĩnh nhưng không tự động bảo đảm an toàn. Nếu job untrusted có thể yêu cầu token với claim được role production chấp nhận, nó vẫn có thể nhận quyền production.

Cần ràng buộc trust policy theo:

- Issuer chính xác.
- Audience của cloud provider.
- Organization/tenant và repository ID.
- Workflow identity hoặc reusable workflow đã phê duyệt.
- Branch/tag được bảo vệ.
- Environment production và approval context.
- Subject claim và các claim bổ sung do issuer xác thực.

Chỉ job deploy được cấp quyền yêu cầu OIDC token nếu thực sự cần. Build/test job không nên có permission lấy token production. Role deploy chỉ nên có quyền cập nhật đúng service, namespace, account hoặc resource group cần thiết.

Không dùng một role cho cả build, publish, signing và deploy. Tách principal giúp thu hẹp tác động khi một job hoặc action bị xâm nhập và làm audit rõ ràng hơn.

## 10. Cô lập runner và tránh tái sử dụng host giữa trust domain

Runner là ranh giới bảo mật quan trọng. Một job untrusted có thể để lại file, process, credential, container, daemon state hoặc cache cục bộ mà job tiếp theo sử dụng.

Biện pháp:

- Dùng ephemeral runner cho workload không tin cậy.
- Tách runner pool untrusted, trusted build và production deployment.
- Không dùng chung host hoặc user account giữa các miền.
- Không mount Docker socket hoặc host path nhạy cảm cho job untrusted.
- Không cho runner untrusted truy cập network production.
- Dọn workspace, temporary files và process sau mỗi job.
- Tái tạo runner từ image đã xác minh thay vì chỉ xóa thư mục làm việc.
- Không lưu credential lâu dài trên runner.
- Giới hạn metadata service và cloud identity endpoint.
- Theo dõi runner image, agent version và quyền của service account.

Nếu bắt buộc dùng runner tự quản lý, phải chứng minh isolation ở cấp host, network, filesystem, process và identity. Xóa workspace không đủ nếu cache global, daemon hoặc volume còn dùng chung.

## 11. Không dùng cache và workspace làm cầu nối đặc quyền

Cache giúp tăng tốc nhưng có thể tạo đường truyền dữ liệu giữa job không tin cậy và job đặc quyền. Job untrusted có thể ghi cache hoặc file vào vùng mà job deploy đọc sau đó.

Kiểm soát:

- Tách cache namespace và backend theo trust domain.
- Job deploy không restore cache do PR/fork tạo.
- Không chia sẻ workspace hoặc host volume có quyền ghi giữa job.
- Không dùng cache làm nơi lưu artifact phát hành.
- Không cache secret, credential config hoặc file chứa token.
- Kiểm tra integrity và nguồn gốc cache trước khi sử dụng.
- Dùng artifact store riêng với digest và provenance để chuyển build output.
- Không thực thi file trong cache chỉ vì key khớp.

Job deploy nên không cần cache build. Nếu cần tải deployment tool, dùng image hoặc binary đã pin digest và xác minh độc lập.

## 12. Artifact phải được xác minh trước khi đi vào job đặc quyền

Tách job không đủ nếu artifact do untrusted job tạo có thể được deploy trực tiếp. Artifact là cầu nối giữa build và deploy nên phải có định danh và bằng chứng.

Trước khi deploy, xác minh:

- Artifact digest khớp với metadata được xác thực.
- Artifact được tạo bởi trusted workflow/builder.
- Repository và commit nằm trong phạm vi cho phép.
- Workflow revision và build type được phê duyệt.
- Provenance subject khớp digest.
- Signature được tạo bởi signer identity được phép.
- SBOM, vulnerability scan và license gate đạt theo policy.
- Artifact chưa bị thu hồi hoặc đánh dấu độc hại.
- Artifact thuộc release/run đang được phê duyệt.
- Deployment sử dụng đúng digest đã xác minh.

Không dùng tag di động làm định danh cuối cùng. Nếu deploy theo tên/version, hãy resolve thành digest, xác minh digest và pin digest đó trong deployment record.

## 13. Build một lần, promote artifact bất biến

Một mô hình an toàn là build artifact một lần từ commit đã được kiểm soát, sau đó promote cùng digest qua staging và production. Không rebuild lại bằng source hoặc dependency khác trong job deploy.

Lợi ích:

- Giữ liên kết giữa source, builder, provenance và artifact.
- Tránh khác biệt output giữa các môi trường.
- Giảm lượng mã phải thực thi trong job đặc quyền.
- Cho phép security gate kiểm tra artifact cụ thể trước khi promote.
- Hỗ trợ rollback bằng digest đã biết.

Nếu cần cấu hình khác nhau theo môi trường, truyền configuration qua cơ chế triển khai được kiểm soát và không nhúng secret vào artifact. Cấu hình cũng cần review, version và audit. Không dùng build-time script trong production job để biến đổi binary hoặc image sau khi đã xác minh.

## 14. Thiết kế job deploy chỉ nhận dữ liệu đã xác minh

Job deploy nên có nhiệm vụ hẹp:

1. Nhận artifact digest và release metadata từ trusted workflow/control plane.
2. Xác minh signature, provenance và policy.
3. Kiểm tra approval của environment.
4. Lấy deployment tool đã pin và xác minh.
5. Nhận workload identity ngắn hạn với quyền tối thiểu.
6. Triển khai chính artifact digest đã xác minh.
7. Ghi deployment result và audit.
8. Thu hồi hoặc để credential hết hạn sau thao tác.

Job không nên chạy package install, build, test, code generation hoặc script tùy ý từ source. Các thao tác kiểm tra cần thiết trước deploy nên dùng tool độc lập, input schema rõ và không thực thi nội dung từ artifact.

Nếu cần cấu hình deployment, chỉ chấp nhận các trường được schema cho phép. Không cho artifact tự chỉ định cloud account, cluster, namespace hoặc role tùy ý. Destination phải đến từ policy/environment configuration được bảo vệ.

## 15. Giới hạn quyền của deployment identity

Quyền production cần được giới hạn theo resource, action và thời gian.

| Năng lực | Quyền nên cấp |
|---|---|
| Cập nhật service | Chỉ service/namespace được giao |
| Đọc registry | Chỉ repository chứa artifact cần triển khai |
| Cập nhật workload | Chỉ resource type và operation cần thiết |
| Đọc secret runtime | Chỉ secret reference cần thiết nếu thực sự cần |
| Cloud API | Chỉ action và resource cụ thể |
| OIDC token | Chỉ audience và role dành cho deploy |
| Approval | Do người/nhóm có thẩm quyền thực hiện ngoài job |

Không cấp cluster-admin, owner hoặc administrator chỉ để đơn giản hóa workflow. Nếu công cụ deploy yêu cầu quyền rộng, tìm cách tách controller hoặc service account có policy hẹp hơn. Credential phải ngắn hạn, được audit và có thể thu hồi.

## 16. Tách signing, publishing và deployment

Build, ký, publish và deploy là các hành động khác nhau với mức đặc quyền khác nhau.

- Build job tạo artifact candidate nhưng không có quyền production.
- Security gate kiểm tra artifact, scan và provenance.
- Signing job ký digest đã xác minh bằng signing service.
- Publish job ghi artifact vào registry đúng namespace.
- Deploy job đọc artifact theo digest và triển khai qua identity riêng.

Không dùng một token cho tất cả bước. Nếu build job bị xâm nhập, attacker không nên có thể ký hoặc deploy. Nếu publish job bị xâm nhập, quyền của nó không nên cho phép thay đổi production. Nếu deploy job có sự cố, signing key và registry administration vẫn được bảo vệ độc lập.

Mỗi bước cần ghi principal, run ID, artifact digest và kết quả để audit có thể truy ngược toàn bộ chuỗi.

## 17. Bảo vệ deployment configuration và policy

Một deployment job có thể không chạy source nhưng vẫn bị điều khiển qua cấu hình. Các file manifest, Helm values, Terraform plan, workflow input hoặc environment variable có thể thay đổi destination và quyền.

Kiểm soát:

- Lưu deployment policy ở repository hoặc control plane được bảo vệ.
- Review thay đổi manifest và policy bằng approver độc lập.
- Validate schema và allowlist destination/resource.
- Pin action, plugin, chart và deployment tool.
- Không tải chart/plugin từ URL động.
- Không cho artifact tự cung cấp command hoặc shell fragment.
- Không dùng input từ pull request để chọn production environment.
- Tách cấu hình dev/staging/prod và giới hạn quyền sửa.
- Ghi digest của deployment bundle và policy version.
- Kiểm tra drift và thay đổi ngoài pipeline.

Nếu dùng Terraform, plan phải gắn với đúng source, provider version và state context; apply chỉ chạy plan đã review trong environment được bảo vệ. Nếu dùng Helm hoặc manifest, chỉ áp dụng bundle đã kiểm tra, không chạy script hook không tin cậy trong job có quyền rộng.

## 18. Kiểm soát approval và môi trường production

Production environment cần có ranh giới approval riêng. Việc workflow chạy trên branch được bảo vệ không tự động thay thế phê duyệt production nếu policy yêu cầu.

Cần xác minh:

- Environment protection rule và required reviewer.
- Branch/tag được phép deploy.
- Người phê duyệt không phải job hoặc actor không có quyền.
- Approval gắn với artifact digest và release cụ thể.
- Approval hết hiệu lực khi artifact digest thay đổi.
- Emergency deployment có quy trình riêng và audit.
- Deployment window hoặc change record nếu tổ chức yêu cầu.
- Không có đường bypass qua workflow khác hoặc API trực tiếp.

Approval cần gắn với chính artifact sẽ được triển khai. Nếu artifact được rebuild hoặc thay digest sau khi duyệt, yêu cầu đánh giá lại.

## 19. Ví dụ workflow tách build và deploy

Ví dụ khái niệm dưới đây cho thấy build và deploy là hai job có quyền khác nhau. Cần điều chỉnh cú pháp và policy theo nền tảng CI đang dùng.

~~~yaml
name: Trusted release

on:
  push:
    branches:
      - protected-release

permissions:
  contents: read

jobs:
  build:
    runs-on: isolated-trusted-builder
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed source
        uses: vendor/checkout@FULL_REVIEWED_COMMIT_SHA
      - name: Build candidate without production credentials
        run: ./scripts/build.sh
      - name: Scan and publish candidate
        run: ./scripts/create-candidate.sh

  deploy:
    needs: build
    runs-on: isolated-deploy-runner
    environment: production
    permissions:
      id-token: write
    steps:
      - name: Verify immutable artifact and provenance
        uses: vendor/verify-artifact@FULL_REVIEWED_COMMIT_SHA
      - name: Deploy approved digest
        uses: vendor/deploy-by-digest@FULL_REVIEWED_COMMIT_SHA
~~~

Ví dụ là khung minh họa. Trong triển khai thực tế, build job phải upload artifact vào store có quyền rõ và ghi digest/provenance; deploy job phải lấy đúng artifact theo digest, xác minh nguồn và không checkout rồi chạy script từ source. Action phải được pin vào commit SHA đã review. OIDC trust policy phải chỉ cấp role production cho workflow/job deploy được phê duyệt. Build job không được có production secret hoặc quyền lấy role này.

Nếu pipeline hỗ trợ job-level permission, cấp riêng cho từng job. Nếu không, tách workflow/repository hoặc dùng cơ chế credential broker để đạt cùng ranh giới.

## 20. Cẩn trọng với artifact từ workflow không tin cậy

Một pattern nguy hiểm là workflow đặc quyền chạy sau khi workflow pull request hoàn tất rồi tải artifact từ run đó. Artifact có thể chứa executable, script, archive path hoặc nội dung được thiết kế để khai thác consumer.

Trước khi sử dụng artifact:

- Xác minh run ID và repository nguồn.
- Xác minh event type và commit SHA.
- Xác minh artifact digest và provenance.
- Không chạy file bên trong artifact.
- Kiểm tra archive path, symlink và resource limits.
- Parse dữ liệu theo schema thay vì thực thi.
- Chỉ promote artifact được tạo bởi trusted builder theo policy.
- Không để workflow privileged lấy artifact theo tên chung hoặc run mới nhất.

Artifact từ PR có thể dùng cho preview hoặc test trong môi trường cô lập, nhưng không được tự động chuyển thành production release. Một workflow privileged chỉ tải artifact không có nghĩa là an toàn; cách nó giải nén, parse, render hoặc thực thi dữ liệu vẫn cần kiểm soát.

## 21. Kiểm tra workflow và action bên thứ ba

Action/plugin có thể chạy mã trong cùng job và sử dụng token hoặc environment được cấp cho job. Do đó, job deploy cần tối thiểu hóa thành phần bên thứ ba.

Thực hành tốt:

- Pin action theo commit SHA đầy đủ.
- Review source và release của action.
- Chỉ dùng action cần thiết cho deployment.
- Hạn chế permission trước khi gọi action.
- Không truyền secret vào action không cần.
- Kiểm tra action có upload log, environment hoặc workspace không.
- Ưu tiên tool deploy được quản lý và build reproducible.
- Theo dõi advisory và thay đổi version.
- Không tải action hoặc script theo tag di động trong job production.

Một action được pin vẫn có thể có lỗ hổng hoặc dependency bị xâm nhập. Pinning giúp cố định nội dung để review và truy vết; nó không thay thế kiểm tra nguồn, quyền và cập nhật bảo mật.

## 22. Ngăn rò rỉ qua log, process và filesystem

Ngay cả khi job deploy không checkout source, credential vẫn có thể bị lộ qua command, log hoặc file tạm.

Kiểm soát:

- Không bật shell tracing khi có credential.
- Không truyền secret trong command-line argument.
- Không dump environment hoặc process metadata nhạy cảm.
- Dùng file descriptor/secret mount an toàn khi công cụ hỗ trợ.
- Xóa file tạm theo policy và dùng filesystem ephemeral.
- Hạn chế log command chứa token hoặc header.
- Bật redaction và kiểm thử masking bằng dữ liệu giả.
- Không lưu kubeconfig hoặc cloud credential trong workspace/artifact.
- Không cho step khác trong cùng job đọc file credential ngoài nhu cầu.
- Tắt debug hoặc diagnostic không cần thiết.

Masking log chỉ là biện pháp giảm lộ; nó không ngăn process có quyền đọc secret hoặc exfiltrate qua network. Quyền và ranh giới thực thi vẫn là kiểm soát chính.

## 23. Xử lý emergency deployment mà không mở rộng quyền build

Có thể có tình huống cần triển khai khẩn cấp. Không nên giải quyết bằng cách cho job build hoặc pull request nhận quyền production.

Quy trình khẩn cấp cần:

- Xác định artifact đã có digest và nguồn gốc có thể xác minh.
- Dùng release workflow riêng với identity deploy được kiểm soát.
- Yêu cầu approval khẩn cấp từ người có thẩm quyền.
- Giới hạn resource, action và thời gian credential.
- Ghi lý do, incident/change reference và người phê duyệt.
- Không chạy source script hoặc build lại trong job production.
- Nếu phải build artifact mới, build trong trusted builder tách biệt rồi chuyển qua gate xác minh.
- Thực hiện post-deployment review và kiểm tra audit.
- Thu hồi ngoại lệ hoặc quyền tạm sau khi hoàn tất.

Nếu artifact không thể xác minh nguồn gốc hoặc có dấu hiệu bị xâm nhập, emergency process không nên biến nó thành artifact đáng tin chỉ vì thời gian gấp. Cần chọn biện pháp khôi phục an toàn theo incident procedure.

## 24. Kiểm thử ranh giới đặc quyền

Cần kiểm thử cả hành vi được phép và bị từ chối để chứng minh job untrusted không thể nhận quyền production.

| Trường hợp | Kết quả mong muốn |
|---|---|
| Fork PR chạy test | Không có production secret hoặc OIDC production role |
| PR sửa build script | Script chỉ chạy trong runner untrusted cô lập |
| PR sửa workflow permission | Gate policy không bị PR tự vô hiệu hóa |
| Package install hook trong build | Không có credential production để đọc |
| Job untrusted thử truy cập metadata/cloud endpoint | Bị chặn bởi identity/network policy |
| Untrusted job ghi cache | Không thể ghi namespace trusted |
| Deploy job tải artifact theo digest | Chỉ nhận artifact có provenance hợp lệ |
| Artifact từ PR được chuyển vào deploy | Bị từ chối theo builder/source policy |
| Artifact bị thay sau approval | Digest mismatch; cần approval/gate lại |
| Deploy job cố checkout source và chạy script | Policy/linter hoặc review gate phát hiện |
| OIDC token từ workflow test | Trust policy production từ chối |
| Runner untrusted cố truy cập cluster | Network và IAM từ chối |
| Deployment action ngoài allowlist | Gate từ chối |
| Credential hết hạn sau deploy | Không thể dùng lại cho thao tác tiếp theo |

Dùng canary credential không có quyền production và endpoint thử nghiệm. Không thử bằng cách đưa production secret vào pull request. Ghi lại principal, workflow run, permission, network result và artifact digest.

## 25. Những sai lầm thường gặp

- **Build và deploy trong cùng job:** mã build kế thừa quyền production.
- **Checkout PR trong workflow privileged:** contributor có thể điều khiển lệnh chạy với token mạnh.
- **Cấp secret toàn workflow:** nhiều step không cần vẫn có thể đọc credential.
- **Tin người đóng góp nội bộ:** tài khoản nội bộ không bảo đảm code an toàn.
- **Dùng self-hosted runner chung:** state hoặc credential có thể tồn tại giữa trust domain.
- **Dùng cache làm artifact handoff:** dữ liệu do untrusted job ghi có thể đi vào release.
- **Deploy theo tag di động:** artifact có thể thay đổi sau khi gate kiểm tra.
- **Chạy script trong artifact:** dữ liệu được chuyển thành mã thực thi trong job đặc quyền.
- **Dùng một cloud role cho mọi job:** build/test có thể kế thừa quyền deploy.
- **Cho action bên thứ ba quyền rộng:** action có thể sử dụng token và secret của job.
- **Chỉ dựa vào approval:** approval không chứng minh artifact đúng digest hoặc đúng nguồn.
- **Coi job deploy không checkout là đủ:** plugin, artifact parser hoặc command input vẫn có thể thực thi mã.
- **Không kiểm thử negative path:** ranh giới chỉ được giả định mà chưa chứng minh.

## 26. Tiêu chí hoàn thành một vòng tách mã chưa tin cậy khỏi triển khai production

Một pipeline có thể được xem là tách quyền đúng khi:

1. Nguồn untrusted, trusted build và privileged deploy được phân loại rõ.
2. Pull request/fork chạy trong job không có production secret hoặc role.
3. Mọi build script, test, package hook và plugin chạy ngoài job production.
4. Job deploy không checkout hoặc thực thi mã tùy ý từ repository.
5. Runner, workspace, cache, daemon và network được cô lập theo trust domain.
6. OIDC/cloud role production chỉ được cấp cho deploy workflow/job đã phê duyệt.
7. Build, signing, publishing và deployment có identity/permission riêng.
8. Artifact được chuyển qua store có quyền rõ, digest và provenance.
9. Deploy xác minh signer, source, workflow, scan result và artifact digest.
10. Deployment dùng chính digest đã xác minh và được phê duyệt.
11. Deployment configuration được validate và quản lý độc lập.
12. Approval gắn với artifact/release cụ thể và bị vô hiệu khi digest thay đổi.
13. Log, process và filesystem không làm lộ credential.
14. Có quy trình emergency không mở rộng quyền cho untrusted build.
15. Kiểm thử âm chứng minh PR, artifact và identity ngoài phạm vi bị từ chối.
16. Audit liên kết source commit, builder, artifact digest, deploy identity và environment.

Nếu nền tảng không hỗ trợ phân tách job/identity/runner đủ mạnh, hãy tách workflow hoặc runner pool, dùng broker riêng hoặc chuyển thao tác deploy sang control plane có policy. Không coi một nhãn job hoặc một điều kiện branch đơn lẻ là ranh giới đặc quyền.

## 27. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế ranh giới giữa build không tin cậy và triển khai đặc quyền:

- **OWASP CI/CD Security Cheat Sheet:** rủi ro workflow, runner, token và deployment pipeline.
- **GitHub Actions Security Hardening:** token permissions, untrusted input, self-hosted runner và workflow trigger.
- **GitHub Actions documentation — Events that trigger workflows:** hành vi trigger và ngữ cảnh thực thi, bao gồm sự kiện pull request.
- **GitLab CI/CD security guidance:** protected environments, runners, variables và deployment permissions.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ build, release và quy trình phát triển.
- **SLSA:** provenance, builder identity và mức bảo đảm build.
- **in-toto Attestation Framework:** liên kết artifact với bằng chứng và bước supply chain.
- **NIST SP 800-207, Zero Trust Architecture:** xác minh danh tính và cấp quyền theo ngữ cảnh.
- **CIS Controls:** quản lý quyền truy cập, audit và bảo vệ môi trường vận hành.

Tên trigger, permission và hành vi token phụ thuộc nền tảng CI/CD và phiên bản. Hãy xác minh tài liệu hiện hành, kiểm tra workflow thực tế và thử cả trường hợp bị từ chối. Mục tiêu là bảo đảm mã chưa tin cậy không thể chạy trong ngữ cảnh có quyền sản xuất, còn job deploy chỉ thực hiện thao tác tối thiểu trên artifact đã được xác minh và phê duyệt.
