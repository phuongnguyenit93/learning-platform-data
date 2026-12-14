# Không dùng máy sản xuất như môi trường dựng cho mã chưa tin cậy

Trong module **DEVSECOPS_PIPELINE_SECURITY**, máy sản xuất là nơi phục vụ người dùng và xử lý dữ liệu thật. Môi trường dựng (build environment) là nơi checkout mã, cài dependency, chạy script, biên dịch, kiểm thử và tạo artifact. Hai môi trường có mục đích và mức độ tin cậy khác nhau. Không dùng máy sản xuất, node đang chạy workload production hoặc máy có quyền truy cập dữ liệu production làm runner để build/test mã chưa tin cậy.

Mã trong pull request, fork, branch thử nghiệm và dependency được tải về có thể thực thi lệnh tùy ý trong quá trình build. Nếu lệnh đó chạy trên máy production hoặc runner có thể truy cập production, nó có thể đọc dữ liệu, lấy credential, can thiệp dịch vụ đang chạy, thay đổi artifact hoặc làm gián đoạn hệ thống. Ngay cả mã từ repository nội bộ cũng cần được kiểm tra trong môi trường build riêng vì tài khoản có thể bị chiếm quyền, dependency có thể bị đầu độc và script có thể chứa lỗi nguy hiểm.

Nguyên tắc thiết kế là **build ở vùng cách ly, xác minh artifact ở ranh giới phát hành, rồi triển khai artifact đã xác minh vào production**. Máy production chỉ nhận đầu ra được định danh và phê duyệt theo quy trình triển khai; nó không trở thành nơi chạy mã nguồn, script cài đặt hoặc test do pipeline đưa vào.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao máy production và môi trường build phải được tách biệt.
- Nhận diện rủi ro khi runner chạy trên host, node, cluster hoặc mạng có quyền production.
- Phân vùng runner theo mức độ tin cậy của mã và quyền của job.
- Thiết kế môi trường build cách ly, ưu tiên runner dùng một lần và giảm quyền truy cập mạng, secret, filesystem.
- Chuyển artifact giữa build và deploy bằng digest, provenance và security gate.
- Thiết kế quy trình triển khai trong đó production chỉ nhận artifact đã xác minh, không build lại từ source chưa tin cậy.
- Kiểm tra và phản ứng khi runner hoặc máy production bị dùng sai mục đích.

## 1. Phân biệt môi trường build và môi trường production

Môi trường build thực thi nhiều loại mã có nguồn gốc và mức độ tin cậy khác nhau: mã ứng dụng, test, script build, plugin, action, package lifecycle script, compiler extension và công cụ phân tích. Một số thành phần được tải trong lúc chạy pipeline. Khi thực thi, chúng có thể đọc những gì runner nhìn thấy và sử dụng quyền mà job được cấp.

Máy production có trách nhiệm chạy phiên bản phần mềm đã được phát hành và phục vụ lưu lượng thật. Nó thường có quyền truy cập tới dữ liệu người dùng, database, message broker, dịch vụ nội bộ, secret runtime, control plane hoặc hệ thống thanh toán. Đặt build tool và mã chưa tin cậy lên cùng máy làm tăng số thành phần có thể tác động trực tiếp đến môi trường đang chạy.

| Thuộc tính | Môi trường build/test | Môi trường production |
|---|---|---|
| Mục đích | Biên dịch, kiểm thử, quét, đóng gói và tạo bằng chứng | Chạy phần mềm đã được phát hành và xử lý hoạt động thật |
| Mã được thực thi | Có thể bao gồm mã PR, test, script và dependency chưa được chấp nhận | Chỉ chạy artifact đã qua quy trình phát hành và triển khai |
| Dữ liệu | Source, fixture và dữ liệu tổng hợp/ẩn danh | Dữ liệu production, dữ liệu người dùng và trạng thái dịch vụ thật |
| Credential | Token đọc source, registry read hoặc quyền build giới hạn | Secret runtime và quyền truy cập tài nguyên production |
| Mạng | Chỉ tới SCM, dependency proxy, registry build và dịch vụ kiểm tra cần thiết | Chỉ tới các dịch vụ runtime và control plane cần thiết |
| Vòng đời | Nên ngắn hạn, tái tạo được và hủy sau job | Được quản lý liên tục, có giám sát và quy trình thay đổi chặt chẽ |
| Mức độ tin cậy đầu vào | Phụ thuộc event, ref, review và nguồn dependency | Phụ thuộc release gate, chữ ký, digest và phê duyệt deploy |

Không nên dùng khái niệm “mã nội bộ” để mặc định một thay đổi an toàn. Một pull request từ đồng nghiệp vẫn có thể chạy test hoặc dependency có hành vi tùy ý. Mức tin cậy phải được xác định theo revision, review, workflow và chính sách thực tế.

## 2. Rủi ro khi build trên máy production

Nếu pipeline checkout source và chạy build trên host đang phục vụ production, mã build có thể truy cập các tài nguyên của host hoặc workload lân cận. Rủi ro không giới hạn ở việc test bị lỗi; nó có thể dẫn đến xâm nhập, rò rỉ dữ liệu và thay đổi trạng thái hệ thống.

Các đường tấn công thường gặp:

1. **Đọc secret runtime:** tiến trình build tìm biến môi trường, file cấu hình, credential helper, service account token hoặc secret được mount cho ứng dụng production.
2. **Truy cập dữ liệu thật:** script hoặc test đọc file, socket, database hoặc API nội bộ mà host có quyền truy cập.
3. **Can thiệp workload:** tiến trình build chiếm CPU/bộ nhớ, giết process, sửa file, thay cấu hình, chiếm cổng hoặc làm đầy đĩa.
4. **Tấn công ngang:** mã độc sử dụng quyền mạng của host để truy cập node, control plane, registry hoặc dịch vụ nội bộ khác.
5. **Lưu mã độc tồn tại lâu:** runner, workspace, cache, Docker layer hoặc thư mục tạm giữ lại trạng thái để ảnh hưởng lần chạy hoặc dịch vụ tiếp theo.
6. **Lạm dụng quyền triển khai:** token hoặc socket có quyền production trên máy bị dùng để thay đổi workload, secret hoặc hạ tầng.
7. **Đầu độc đầu ra:** build script sửa binary hoặc manifest, sau đó pipeline phát hành đầu ra sai như thể nó được tạo trong quy trình bình thường.

Ngay cả khi build chạy trong container trên máy production, ranh giới có thể vẫn yếu nếu container dùng chung kernel, mount host path, Docker socket, network namespace hoặc service account có quyền rộng. Container giúp đóng gói và giới hạn một số tài nguyên, nhưng không tự động biến host production thành môi trường an toàn để thực thi mã chưa tin cậy.

## 3. Các kiểu triển khai runner cần phân biệt

Runner có thể chạy trên nhiều mô hình hạ tầng. Cần đánh giá vị trí thực thi, quyền của host và khả năng cách ly, thay vì chỉ nhìn tên runner hoặc nhãn trong cấu hình CI.

| Mô hình | Đặc điểm | Đánh giá khi xử lý mã chưa tin cậy |
|---|---|---|
| Runner dùng chung lâu dài | Một máy phục vụ nhiều job và có thể giữ workspace/cache | Rủi ro cao nếu các job khác mức tin cậy dùng chung; tránh dùng cho PR/fork. |
| Self-hosted runner trên máy production | Agent CI chạy trực tiếp trên host đang phục vụ workload | Không dùng làm môi trường build/test cho mã chưa tin cậy. |
| Container runner trên host production | Job chạy trong container nhưng dùng chung kernel hoặc mount tài nguyên host | Không đủ cách ly nếu host có dữ liệu/credential production hoặc container có quyền đặc biệt. |
| Runner trên VM chuyên dụng | VM riêng cho job hoặc nhóm job, có thể tái tạo và hủy | Phù hợp hơn khi image, network, identity và vòng đời được kiểm soát. |
| Runner ephemeral | Mỗi job hoặc lần chạy nhận môi trường mới, hủy sau khi hoàn tất | Giảm rủi ro tồn dư; vẫn cần giới hạn quyền và cách ly khỏi production. |
| Runner trong node pool riêng | Pool được tách khỏi node production và có policy riêng | Có thể phù hợp nếu quyền Kubernetes, network, storage và node isolation được cấu hình đúng. |
| Deployment agent/gateway chuyên dụng | Nhận yêu cầu triển khai artifact đã xác minh và gọi hệ thống đích | Có thể có quyền production giới hạn; không được nhận và thực thi source/test tùy ý. |

Nhãn `self-hosted`, `linux`, `production` hoặc `trusted` chỉ phục vụ định tuyến theo nền tảng. Chúng không tự chứng minh runner được cách ly. Cần kiểm tra nơi agent chạy, người có quyền quản trị máy, filesystem mount, network route, cloud identity, runner group và cách làm sạch sau job.

## 4. Phân vùng runner theo mức độ tin cậy

Không phải mọi job trong pipeline đều có cùng mức độ tin cậy. Một runner chạy pull request từ fork cần được xem là vùng có thể thực thi mã do bên ngoài kiểm soát. Runner build release từ commit đã được chấp nhận có thể nhận quyền khác, nhưng vẫn cần bảo vệ trước dependency và toolchain bị xâm nhập. Runner deploy production có thể cần đường truy cập tới môi trường đích, song không nên chạy script build/test từ source.

Một mô hình phân vùng tham khảo:

| Vùng runner | Loại công việc | Quyền nên có | Điều bị cấm theo mặc định |
|---|---|---|---|
| Untrusted validation | PR/fork, test và lint mã chưa duyệt | Đọc source của repository liên quan; truy cập dependency proxy; ghi report tạm | Secret production, quyền ghi source, publish, deploy, mạng nội bộ production. |
| Trusted build | Build từ revision đã qua điều kiện chấp nhận | Đọc source/dependency; ghi artifact vào kho build theo phạm vi | Quyền quản trị production, secret runtime, deploy trực tiếp. |
| Release/publish | Xác minh, ký hoặc publish artifact | Đọc artifact/provenance; quyền ký hoặc publish giới hạn theo package | Build mã PR tùy ý, quyền ghi source không cần thiết, deploy toàn môi trường. |
| Deployment | Triển khai digest đã xác minh | Quyền deploy đúng service/environment; credential ngắn hạn | Checkout PR, cài dependency, chạy test/build script do source cung cấp. |
| Production runtime | Chạy ứng dụng đã triển khai | Secret và network cần cho runtime | Runner CI thực thi mã nguồn, build tool hoặc job validation chưa tin cậy. |

Tách runner pool phải đi cùng tách danh tính và credential. Nếu hai pool dùng chung token, secret store permission hoặc network route rộng, ranh giới vật lý chưa đủ để giới hạn tác động.

### Không tái sử dụng runner giữa job không tin cậy và job có đặc quyền

Một job PR có thể ghi file, sửa cấu hình tool, tạo process nền hoặc làm bẩn cache. Nếu job publish/deploy sau đó chạy trên cùng runner, nó có thể thừa hưởng trạng thái độc hại. Vì vậy:

- Dùng runner dùng một lần cho workload không tin cậy và job có đặc quyền.
- Không chạy job từ fork trên runner pool được phép truy cập production.
- Không dùng chung workspace, home directory, Docker daemon hoặc cache có thể ghi giữa các trust tier.
- Nếu buộc phải dùng pool lâu dài, tái tạo image, làm sạch có kiểm chứng và kiểm tra trạng thái trước khi nhận job tiếp theo.
- Ưu tiên tách cả host/node pool cho các mức tin cậy khác nhau.

## 5. Cách ly môi trường build

Môi trường build cần được thiết kế như một sandbox có giới hạn. Mục tiêu là nếu mã hoặc dependency bị xâm nhập, tiến trình đó không thể tác động tới host khác, dữ liệu production hoặc credential không thuộc nhiệm vụ.

Các lớp cách ly nên xem xét:

### Máy ảo và host

- Ưu tiên VM chuyên dụng hoặc môi trường thực thi ephemeral cho mã chưa tin cậy.
- Dùng image nền tối thiểu, được vá và tái tạo từ cấu hình đã quản lý.
- Không cài runner agent lên host production hoặc node đang chạy workload thật.
- Không mount thư mục chứa dữ liệu production, home directory của quản trị viên hoặc socket điều khiển host vào job.
- Hạn chế quyền root/Administrator; chạy job bằng tài khoản không đặc quyền.
- Hủy VM hoặc tái tạo từ image sạch sau job có mức độ tin cậy thấp.

### Container và sandbox

- Không chạy container đặc quyền nếu không có nhu cầu đã được phê duyệt.
- Không mount Docker socket hoặc container runtime socket vào job không tin cậy.
- Không dùng `hostPath` để truy cập filesystem node; tránh host PID/network namespace.
- Chạy bằng user không phải root, giới hạn capabilities, seccomp/AppArmor/SELinux hoặc cơ chế tương đương.
- Đặt giới hạn CPU, bộ nhớ, process, disk và thời gian chạy.
- Với mã có rủi ro cao, ưu tiên ranh giới VM/microVM hoặc sandbox mạnh; container đơn thuần chia sẻ kernel với host.

### Kubernetes runner

- Dùng namespace và node pool riêng cho runner; không đặt runner untrusted trên node production.
- Tắt service account token tự động mount nếu job không cần Kubernetes API.
- Nếu cần API, dùng service account riêng, RBAC theo namespace và quyền tối thiểu.
- Không cấp cluster-admin, quyền tạo privileged pod hoặc quyền đọc secret toàn cluster cho job build.
- Áp dụng NetworkPolicy và policy admission; không cho pod runner truy cập tùy ý vào service production.
- Dùng ephemeral pod/VM và dọn workspace, volume, image pull secret sau job.

Không có một cấu hình sandbox phù hợp cho mọi nền tảng. Hãy đánh giá kernel, hypervisor, runtime, quyền host và khả năng thoát khỏi sandbox theo mô hình đe dọa của workload.

## 6. Giới hạn mạng và quyền truy cập production

Runner build thường cần tải source và dependency, nhưng không có lý do mặc định để truy cập database production, Kubernetes API production hoặc mạng quản trị. Mạng là một ranh giới quan trọng: ngay cả khi secret không được cấp trực tiếp, runner có thể lợi dụng endpoint nội bộ hoặc metadata service để lấy credential.

Áp dụng các nguyên tắc:

- Đặt runner build trong subnet hoặc network segment riêng, không route trực tiếp tới production data plane.
- Chỉ allowlist các endpoint cần thiết như SCM, dependency proxy, registry build và dịch vụ kiểm tra.
- Dùng egress proxy hoặc firewall policy để ghi nhận và giới hạn kết nối ra ngoài.
- Chặn hoặc kiểm soát truy cập metadata service của cloud từ job không tin cậy.
- Không cho runner build truy cập database, object storage hoặc secret endpoint production.
- Tách network của staging và production; không dùng một route chung cho mọi runner.
- Theo dõi kết nối bất thường, DNS mới, địa chỉ đích lạ và lưu lượng tăng đột biến.

Nếu build cần truy cập một dịch vụ nội bộ, hãy tạo endpoint/proxy riêng với dữ liệu và quyền tối thiểu, thay vì mở toàn bộ mạng production. Với dependency riêng tư, dùng registry proxy và token chỉ đọc package cần thiết.

## 7. Không đưa secret production vào môi trường build

Một job build không nên nhận credential runtime chỉ vì nó đang chuẩn bị phần mềm cho production. Mã build, script cài đặt và dependency có thể đọc mọi secret được đưa vào môi trường tiến trình.

Phân tách credential theo nhiệm vụ:

| Công việc | Credential phù hợp | Credential không nên có |
|---|---|---|
| PR validation | Token đọc source, dependency công khai hoặc registry read giới hạn | Secret production, deploy key, khóa ký, cloud admin. |
| Build release | Token đọc dependency, quyền ghi artifact build vào namespace riêng nếu cần | Secret runtime, quyền deploy production. |
| Scan/report | Token gửi kết quả scan có scope hẹp hoặc không cần token | Token publish, private key ký, database credential. |
| Signing | Workload identity yêu cầu dịch vụ ký cho digest đã xác minh | Khóa riêng thô trong workspace nếu có thể dùng remote signing. |
| Deploy | OIDC hoặc credential ngắn hạn theo environment | PAT ghi source, token publish không cần thiết, secret build. |

Job deploy có thể cần credential production, nhưng chỉ sau khi artifact được xác minh và điều kiện phê duyệt đã đạt. Credential đó không được chuyển ngược về job build hoặc lưu trong image/artifact.

## 8. Tạo artifact bên ngoài production và xác minh trước triển khai

Build phải tạo đầu ra trong môi trường riêng, sau đó chuyển artifact qua registry hoặc kho lưu trữ có kiểm soát. Production nhận artifact theo digest bất biến; không checkout source hoặc tự chạy quy trình build trên máy đang phục vụ.

Một luồng phát hành đáng tin cậy thường gồm:

1. Xác định repository, commit SHA và workflow đã được chấp nhận.
2. Build trong runner cách ly, dùng dependency/toolchain có nguồn rõ ràng và phiên bản được kiểm soát.
3. Tạo artifact và tính digest; lưu trong registry/kho build có quyền ghi giới hạn.
4. Tạo SBOM, chữ ký và provenance/attestation gắn với digest.
5. Chạy security gate trên đúng artifact và bằng chứng tương ứng.
6. Kiểm tra chữ ký, danh tính builder, source commit, workflow và policy trước khi promote.
7. Job deploy nhận digest đã xác minh, dùng credential riêng và approval của environment.
8. Ghi audit về artifact, digest, actor, environment, kết quả triển khai và khả năng rollback.

Không dùng tên tag có thể thay đổi làm định danh duy nhất. Một tag như `latest` hoặc `stable` có thể trỏ sang nội dung khác sau khi gate chạy. Hãy dùng digest và xác minh lại tại thời điểm deploy.

### Vì sao không build lại trên production

Build lại ở production tạo ra một đầu ra mới trong môi trường có quyền và dữ liệu nhạy cảm. Đầu ra mới có thể khác với artifact đã qua kiểm thử do dependency thay đổi, toolchain khác, biến môi trường khác hoặc mã bị sửa. Việc build trên máy production cũng đưa script và dependency vào host có quyền cao.

Thay vào đó, promote cùng một artifact đã được kiểm tra qua các môi trường. Nếu cần cấu hình khác nhau, hãy quản lý cấu hình triển khai riêng và xác minh nó theo policy; không sửa binary tại production.

## 9. Tách deployment agent khỏi build runner

Deployment agent hoặc gateway có thể cần quyền truy cập vào production để cập nhật workload. Đây là một thành phần có đặc quyền và cần được bảo vệ riêng. Nó không nên trở thành runner tổng quát có thể checkout source, chạy test hoặc cài dependency tùy ý.

Thiết kế deployment agent an toàn:

- Nhận yêu cầu triển khai có cấu trúc, không nhận shell command tùy ý từ job.
- Chỉ chấp nhận repository, service, environment và artifact digest nằm trong allowlist.
- Xác minh chữ ký/provenance và security gate độc lập trước khi thực hiện.
- Dùng danh tính riêng, credential ngắn hạn và quyền trên đúng service/environment.
- Chỉ chạy công cụ deploy đã được quản lý, không thực thi script từ artifact.
- Tách quyền staging và production; production cần approval theo policy.
- Ghi log request ID, actor, approver, digest, target và kết quả.
- Giới hạn network ingress/egress; không cung cấp quyền truy cập chung vào production host.
- Cập nhật agent qua image/package đã ký và quy trình thay đổi có review.

Nếu hệ thống dùng agent cài trên production host, cần bảo đảm agent chỉ nhận lệnh triển khai được kiểm soát và không chạy arbitrary build/test job. Tốt hơn, dùng control plane hoặc deployment controller có API hẹp để điều phối thay đổi mà không biến host ứng dụng thành runner.

## 10. Ví dụ kiến trúc pipeline an toàn

Sơ đồ dưới đây mô tả các vùng thực thi và luồng artifact. Mã chưa tin cậy được kiểm tra ở runner cách ly; build release tạo artifact ngoài production; deploy chỉ đưa digest đã xác minh vào môi trường đích.

```mermaid
flowchart TD
    SRC["Repository / pull request"] --> UNTRUSTED["Runner cách ly cho PR/fork"]
    UNTRUSTED --> CHECKS["Test, lint, scan; không secret production"]
    SRC --> REVIEW["Review và branch protection"]
    REVIEW --> BUILD["Runner build ephemeral, không truy cập production"]
    CHECKS --> REVIEW
    BUILD --> ART["Artifact registry theo digest"]
    ART --> PROV["SBOM, chữ ký, provenance và security gate"]
    PROV --> APPROVAL["Environment approval / policy"]
    APPROVAL --> DEPLOY["Deployment agent có quyền hẹp"]
    DEPLOY --> PROD["Production runtime"]
    UNTRUSTED -.-> AUDIT["Audit log độc lập"]
    BUILD -.-> AUDIT
    PROV -.-> AUDIT
    DEPLOY -.-> AUDIT
```

Điểm cần giữ vững là không có đường trực tiếp từ mã PR tới máy production. Dữ liệu đi qua ranh giới phải được kiểm tra: commit, artifact digest, chữ ký, provenance, approval và target. Job deploy không nhận source script để chạy; nó nhận một định danh artifact đã được xác minh.

### Ví dụ cấu hình minh họa

Ví dụ sau mô tả cách tách job theo trust tier trong GitHub Actions. Các runner label là tên pool giả định; chỉ sử dụng khi đã cấu hình runner group, network, image và chính sách cách ly tương ứng. Action cần được pin bằng SHA đầy đủ.

```yaml
permissions: {}

jobs:
  validate_pr:
    runs-on: [self-hosted, ephemeral-untrusted]
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./scripts/test.sh

  build_release:
    if: ${{ github.ref == 'refs/heads/main' }}
    runs-on: [self-hosted, ephemeral-release-build]
    permissions:
      contents: read
    steps:
      - name: Build verified revision
        run: ./trusted-tools/build-release
      - name: Create artifact metadata
        run: ./trusted-tools/create-sbom-and-provenance

  deploy_production:
    needs: [build_release, security_gate]
    environment: production
    runs-on: [self-hosted, dedicated-deploy]
    permissions:
      id-token: write
    steps:
      - name: Verify and deploy immutable digest
        run: ./trusted-tools/verify-and-deploy-by-digest
```

Đây là cấu trúc minh họa, không phải workflow có thể chạy nguyên trạng: `security_gate`, truyền artifact/digest và các công cụ tin cậy cần được định nghĩa theo nền tảng. Điều kiện `github.ref` không thay thế branch protection, workflow approval hoặc xác minh commit. Nhãn runner chỉ định tuyến; cần bảo đảm runner untrusted, release build và deploy thực sự dùng môi trường, identity, network và storage tách biệt. Job deploy phải lấy digest đã xác minh từ registry, không lấy script deploy từ source PR.

## 11. Những cấu hình cần cấm hoặc kiểm soát nghiêm ngặt

Các cấu hình sau làm mờ ranh giới giữa build và production:

- Gắn self-hosted runner lên host đang chạy ứng dụng production.
- Cho runner PR/fork chạy trên node pool có quyền truy cập production database hoặc control plane.
- Dùng Docker socket của host hoặc container privileged cho job chưa tin cậy.
- Mount `/`, thư mục home, credential directory, Kubernetes service account token hoặc host path vào build container.
- Cho runner build dùng cùng IAM role với ứng dụng production.
- Chia sẻ workspace, cache hoặc Docker daemon giữa job PR và job deploy.
- Cho phép build script tự chọn deployment target hoặc gọi production API.
- Cấp secret production vào workflow chỉ để “phòng khi cần”.
- Checkout source hoặc cài dependency trên production host trong quá trình deploy.
- Chạy lại build trên máy production thay vì triển khai artifact đã được xác minh.
- Dùng tag artifact mutable mà không xác minh digest tại deploy.

Nếu một hệ thống legacy chưa thể tách ngay, cần ghi nhận ngoại lệ với owner, thời hạn và kế hoạch chuyển đổi. Các biện pháp giảm thiểu tạm thời có thể gồm tách runner user, VM riêng, network deny-by-default, không cấp secret production, giới hạn filesystem và chỉ chạy mã đã được phê duyệt. Đây là biện pháp chuyển tiếp; không xem nó là lý do để tiếp tục thực thi mã chưa tin cậy trên host production.

## 12. Kiểm tra runner và production host

Đánh giá định kỳ cần xác minh cả cấu hình lẫn trạng thái thực tế.

### Kiểm tra runner

- Xác định runner nằm trên host, VM, container, Kubernetes pod hay node pool nào.
- Kiểm tra host có chạy workload production hoặc có mount/route tới dữ liệu production không.
- Kiểm kê runner identity, token, secret, service account, IAM role và quyền truy cập registry.
- Xác minh runner ephemeral có thực sự bị hủy sau job; không chỉ reset workspace.
- Kiểm tra Docker/container socket, privileged mode, host namespace, volume và capability.
- Kiểm tra network egress/ingress, DNS, metadata endpoint và đường tới control plane.
- Xác minh runner image được vá, pin phiên bản và tái tạo từ nguồn có kiểm soát.
- Kiểm tra cache, workspace, temp file, process nền và log còn lại sau job.
- Đảm bảo runner untrusted không thể được chọn cho job publish/deploy có đặc quyền.

### Kiểm tra production host và cluster

- Không có CI runner agent hoặc build worker tổng quát trên host production nếu nó có thể nhận mã chưa tin cậy.
- Không có compiler, package manager, source checkout hoặc build script được pipeline sử dụng trực tiếp trên host runtime trừ khi có yêu cầu vận hành đặc biệt được phê duyệt.
- Không có credential CI trong environment, filesystem hoặc metadata của ứng dụng production.
- Chỉ có deployment controller/agent được phê duyệt với quyền hẹp, nếu mô hình triển khai yêu cầu agent tại chỗ.
- Không có route từ runner build tới management interface hoặc dữ liệu production ngoài nhu cầu đã duyệt.
- Audit mọi lần truy cập, thay đổi image, deployment và thao tác quản trị.

## 13. Giám sát và phát hiện sử dụng sai mục đích

Hệ thống giám sát nên phát hiện khi runner hoặc host production được dùng cho công việc không phù hợp.

Các tín hiệu cần theo dõi:

- Runner production nhận job có bước checkout source, cài dependency, build hoặc test.
- Runner untrusted yêu cầu secret, OIDC role hoặc network route production.
- Job chạy trên runner group không nằm trong policy của repository/workflow.
- Runner có Docker socket, privileged container hoặc host mount mới được thêm.
- Process lạ, outbound connection bất thường hoặc truy cập metadata service từ runner.
- Workspace/cache tồn tại qua các job có mức độ tin cậy khác nhau.
- Production host có process compiler/package manager hoặc checkout repository không thuộc quy trình vận hành.
- Deployment request không có artifact digest, provenance hoặc approval hợp lệ.
- Agent production nhận lệnh shell tùy ý thay vì thao tác deploy có cấu trúc.

Log cần liên kết runner ID, host/VM identity, job ID, repository, commit SHA, workflow, actor, network destination và quyền credential. Gửi audit ra hệ thống độc lập để kẻ tấn công không thể xóa dấu vết bằng cách kiểm soát runner.

## 14. Xử lý khi phát hiện build trên máy production

Nếu phát hiện mã chưa tin cậy hoặc build job chạy trên máy production, hãy xử lý như một sự cố ranh giới tin cậy bị phá vỡ.

1. **Ngăn job tiếp tục:** dừng nhận job mới trên runner/host liên quan; dừng job đang chạy nếu có thể thực hiện an toàn.
2. **Cô lập:** hạn chế network và credential của runner; không làm gián đoạn workload production ngoài mức cần thiết khi chưa đánh giá tác động.
3. **Bảo toàn bằng chứng:** lưu job/run ID, process, log, image, runner config, network event và thời điểm thực thi.
4. **Đánh giá credential:** xác định token, secret, service account và metadata endpoint mà job có thể truy cập; thu hồi hoặc xoay vòng credential nghi bị lộ.
5. **Đánh giá host:** kiểm tra process, persistence, file thay đổi, container, cache, runner agent và hoạt động truy cập dữ liệu.
6. **Đánh giá artifact:** xác minh digest, provenance và chữ ký của artifact tạo ra trong thời gian rủi ro; không promote nếu không chứng minh được nguồn gốc.
7. **Khôi phục:** tái tạo runner từ image sạch, chuyển build sang pool cách ly và xác minh deployment bằng artifact đáng tin cậy.
8. **Rà soát phạm vi:** tìm các repository/workflow khác dùng cùng runner, credential, cache hoặc network segment.
9. **Ngăn tái diễn:** sửa runner group, IAM, firewall, secret scope, admission policy và quy trình review; diễn tập lại kịch bản.

Không chỉ xóa workspace rồi tiếp tục dùng host. Nếu runner có thể đã bị xâm nhập, trạng thái hệ thống cần được đánh giá và tái tạo từ nguồn tin cậy; nếu production host bị ảnh hưởng, xử lý theo quy trình incident response của môi trường đó.

## 15. Checklist tách biệt build và production

- [ ] Không có runner build/test cho mã chưa tin cậy trên host hoặc node đang chạy workload production.
- [ ] PR/fork chạy trên runner cách ly, không có secret production và không có route tới production.
- [ ] Runner được phân vùng theo trust tier: untrusted validation, trusted build, release/publish và deploy.
- [ ] Runner có quyền tối thiểu, image được quản lý và vòng đời ephemeral hoặc cleanup có kiểm chứng.
- [ ] Container không chạy privileged, không mount Docker socket/host path và không dùng host namespace khi không cần.
- [ ] Kubernetes runner dùng namespace/node pool riêng, service account hạn chế và NetworkPolicy phù hợp.
- [ ] Build network chỉ truy cập SCM, dependency proxy, registry và dịch vụ cần thiết; metadata/production endpoint được bảo vệ.
- [ ] Job build không nhận secret runtime, credential deploy hoặc quyền quản trị production.
- [ ] Artifact được tạo ngoài production, gắn digest, SBOM, chữ ký và provenance.
- [ ] Security gate xác minh artifact và bằng chứng trước khi promote/deploy.
- [ ] Deployment agent nhận digest đã xác minh và chỉ có quyền trên service/environment được giao.
- [ ] Production không checkout source, cài dependency hoặc chạy build/test script từ pipeline.
- [ ] Audit liên kết runner, host, job, commit, artifact digest, approval và deployment.
- [ ] Có quy trình xử lý khi runner/host bị dùng sai và diễn tập kiểm tra ranh giới.

Nếu một mục chưa đạt, ghi rõ host/runner, loại job, quyền và đường mạng liên quan, dữ liệu/credential có thể bị truy cập, owner và kế hoạch khắc phục. Ưu tiên loại bỏ các đường cho phép mã PR hoặc dependency chưa tin cậy chạy trên máy có quyền production.

## Kết luận

Máy production phải phục vụ workload đã được phát hành; môi trường build phải thực thi mã trong vùng cách ly với quyền và mạng giới hạn. Không đặt runner build cho mã chưa tin cậy trên host hoặc node production, không dựa vào container đơn thuần để bảo vệ host có dữ liệu thật và không cấp credential production cho job build. Hãy tạo artifact trong runner riêng, xác minh digest, chữ ký, provenance và security gate, rồi dùng deployment agent có quyền hẹp để đưa đúng artifact vào environment đích. Sự phân tách này giảm khả năng một pull request, dependency hoặc runner bị xâm nhập biến thành quyền kiểm soát hệ thống production.
