# Đưa image vào quy trình tích hợp và phân phối liên tục

## Cấp credential registry cho pipeline với quyền và thời hạn phù hợp

Pipeline CI/CD cần xác thực với container registry để thực hiện các thao tác như pull image nền, push image vừa build, đọc metadata hoặc triển khai image tới môi trường đích. Credential dùng cho pipeline phải có đúng quyền đối với repository cần thiết, chỉ tồn tại trong thời gian cần dùng và được cấp riêng theo workload hoặc môi trường. Một tài khoản quản trị registry dùng chung cho mọi pipeline tạo ra phạm vi ảnh hưởng quá rộng, khó truy vết và khó thu hồi khi một runner hoặc job bị xâm nhập.

Nguyên tắc thiết kế là **least privilege, short lifetime, scoped identity**: mỗi pipeline có danh tính riêng; quyền chỉ gồm pull hoặc push trên đúng repository; token có thời hạn ngắn phù hợp với thời lượng job; và việc cấp/thu hồi được quản lý bởi hệ thống secret hoặc workload identity. Khi registry hỗ trợ OIDC federation hoặc token exchange, ưu tiên danh tính workload ngắn hạn thay cho password tĩnh. Nếu buộc phải dùng token lưu trữ, hãy giới hạn scope, đặt ngày hết hạn, luân chuyển định kỳ và bảo vệ cả nơi lưu lẫn đường truyền của token.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Credential registry là một phần của đường đi image: pipeline cần quyền push để phát hành artifact, còn môi trường chạy thường chỉ cần quyền pull. Tách hai danh tính này giúp giới hạn rủi ro nếu build job, deploy job hoặc runtime credential bị lộ.

### 1. Xác định pipeline cần quyền gì

Trước khi tạo credential, liệt kê thao tác registry mà từng giai đoạn thực sự cần:

| Giai đoạn | Thao tác registry | Quyền tối thiểu thường cần |
|---|---|---|
| Build image từ base image private | Pull image nền | Read/Pull trên repository chứa base image |
| Build và push image ứng dụng | Push manifest và layer; thường cần đọc metadata/tag liên quan | Write/Push trên repository đích; thêm Read/Pull nếu registry yêu cầu cho thao tác cụ thể |
| Scan image | Pull image hoặc đọc manifest/layer | Read/Pull trên repository được scan |
| Deploy lên máy chủ/cluster | Pull image đã phát hành | Read/Pull trên repository và tag/digest được triển khai |
| Promote image giữa repository | Pull nguồn và push đích | Read ở repository nguồn, Write ở repository đích |
| Xóa tag hoặc artifact | Delete | Chỉ cấp nếu quy trình thực sự cần; thường tách thành quyền quản trị riêng |

Không mặc định một pipeline cần quyền Delete, Manage, Owner hoặc Admin chỉ vì nó có nhiệm vụ build. Đối với registry hỗ trợ scope theo repository, hãy cấp quyền trên đúng namespace/repository thay vì toàn bộ tổ chức.

Một pipeline có thể có nhiều credential theo từng giai đoạn. Ví dụ, job build cần push vào repository staging; job deploy chỉ cần pull digest đã được phê duyệt. Việc dùng chung một token push cho cả build runner, production host và công cụ quan sát làm tăng phạm vi ảnh hưởng khi token bị lộ.

### 2. Phân biệt các loại credential

Registry và nền tảng CI có thể hỗ trợ nhiều cách xác thực:

| Loại | Đặc điểm | Khi phù hợp |
|---|---|---|
| User password | Mật khẩu tài khoản người dùng | Tránh dùng cho automation dài hạn; khó giới hạn theo workload |
| Personal access token (PAT) | Token gắn với người dùng, có scope và thời hạn tùy nhà cung cấp | Chỉ dùng khi registry không có service identity tốt hơn; cần owner và quy trình thu hồi |
| Deploy token / robot account | Danh tính máy, thường có quyền theo repository hoặc project | Phù hợp cho pipeline và runtime pull nếu nhà cung cấp hỗ trợ |
| Registry access token | Token chuyên dụng cho pull/push, có scope và TTL | Phù hợp khi có thể tạo token ngắn hạn theo từng job |
| OIDC workload identity | Pipeline lấy token danh tính từ CI rồi đổi lấy quyền registry qua federation | Ưu tiên khi CI và registry hỗ trợ trust/federation |
| Cloud IAM role/service account | Quyền truy cập registry thông qua identity của workload hoặc runner | Phù hợp với registry tích hợp hệ thống IAM của cloud |

Tên gọi và khả năng scope khác nhau giữa Docker Hub, GitHub Container Registry, GitLab Container Registry, Amazon ECR, Azure Container Registry, Google Artifact Registry và các registry private khác. Không suy ra rằng token có cùng tên ở hai nhà cung cấp có cùng semantics. Hãy đọc quyền thực tế, audience, scope, TTL và cách revoke của registry đang dùng.

### 3. Dùng danh tính máy thay cho tài khoản cá nhân

Một credential cho pipeline nên thuộc về workload, project hoặc service account thay vì tài khoản cá nhân của developer. Danh tính máy giúp:

- Gắn quyền với một pipeline hoặc mục đích triển khai rõ ràng.
- Thu hồi credential mà không ảnh hưởng tài khoản đăng nhập của nhân viên.
- Theo dõi log registry theo principal cụ thể.
- Tách môi trường development, staging và production.
- Xác định owner chịu trách nhiệm khi credential hết hạn hoặc cần thay đổi.

Nếu registry chỉ cung cấp PAT gắn với người dùng, nên tạo token riêng cho automation với scope tối thiểu và owner được chỉ định. Tránh dùng PAT cá nhân có quyền rộng rồi đưa vào nhiều repository CI.

Một mô hình tách danh tính:

| Identity | Quyền | Nơi sử dụng |
|---|---|---|
| ci-build-orders | Pull base image, push repository orders | Build pipeline của ứng dụng orders |
| ci-scan-orders | Pull repository orders | Image scanning job |
| deploy-staging-orders | Pull repository orders | Runtime staging |
| deploy-production-orders | Pull repository orders | Runtime production |

Tên trên chỉ minh họa. Có thể gộp identity khi nền tảng không hỗ trợ tách nhỏ, nhưng phải hiểu rõ phạm vi quyền và lý do gộp.

### 4. Ưu tiên OIDC federation và token ngắn hạn

Với OIDC federation, pipeline không cần lưu một registry password dài hạn. CI cung cấp identity token có claim mô tả workload, chẳng hạn repository/project, branch, environment, workflow hoặc job. Registry hoặc identity provider xác minh token theo trust policy rồi cấp access token ngắn hạn có scope phù hợp.

Luồng tổng quát:

~~~text
CI job
  |
  | 1. Yêu cầu OIDC identity token
  v
CI OIDC issuer
  |
  | 2. Token chứa issuer, subject, audience và claims
  v
Registry / Cloud identity provider
  |
  | 3. Kiểm tra trust policy và ánh xạ principal
  v
Short-lived registry credential
  |
  | 4. Pull hoặc push đúng repository trong TTL
  v
Container registry
~~~

Trust policy nên giới hạn:

- Issuer chính xác của CI platform.
- Audience dành cho registry hoặc identity exchange.
- Subject chỉ tới repository/project/workflow được phép.
- Branch, tag hoặc protected environment nếu chính sách hỗ trợ.
- Event type và actor/workflow phù hợp.
- Repository/namespace và quyền pull/push được cấp sau khi federation thành công.

Không chấp nhận mọi subject từ cùng một issuer nếu chỉ một project cần push. Nếu trust policy chỉ kiểm tra issuer mà không giới hạn subject/audience, một workload khác có thể tìm cách sử dụng trust relationship ngoài dự kiến.

OIDC identity token và registry access token có thể là hai token khác nhau. Identity token chứng minh danh tính workload với identity provider; access token do registry hoặc hệ thống IAM phát hành mới cấp quyền thao tác registry. Cần kiểm tra TTL của cả hai và không ghi token vào log.

### 5. Chọn thời hạn credential theo thời lượng job

Token nên đủ thời gian để hoàn thành các thao tác cần thiết, nhưng không dài hơn nhu cầu vận hành:

- Job pull base image và build ngắn có thể dùng token chỉ sống trong thời gian job.
- Job push image lớn cần TTL có headroom cho upload layer, retry và publish manifest.
- Job promote nhiều artifact có thể cần token được làm mới giữa các batch.
- Runtime pull credential có thể cần cơ chế refresh tự động hoặc credential provider thay vì một token rất dài hạn.

Không đặt TTL quá ngắn khiến job thường xuyên thất bại giữa chừng. Cũng không đặt TTL hàng tháng hoặc hàng năm chỉ để tránh xử lý refresh. Hãy dựa trên phân bố thời lượng job, thời gian upload ở kích thước image lớn nhất và thời gian retry dự kiến.

Ví dụ, nếu job build thường hoàn thành trong 8 phút nhưng upload image lớn có thể mất 20 phút khi registry chậm, TTL cần đủ cho thời gian thực tế và một khoảng dự phòng có kiểm soát. Đây là ví dụ định hướng; giá trị cụ thể phụ thuộc tốc độ runner, kích thước layer, registry và cơ chế retry.

Nếu credential sắp hết hạn:

1. Dừng bắt đầu tác vụ push mới nếu không thể bảo đảm TTL.
2. Xin token mới qua federation hoặc secret provider.
3. Xác thực lại trước thao tác tiếp theo.
4. Không ghi token cũ/mới ra log để chẩn đoán.
5. Nếu job không thể refresh, kết thúc an toàn và retry job theo policy thay vì dùng credential hết hạn.

### 6. Lưu credential trong secret store của CI

Nếu cần token tĩnh hoặc deploy token, lưu nó trong secret store được nền tảng CI bảo vệ. Mỗi secret nên có:

- Tên rõ mục đích, ví dụ REGISTRY_PUSH_TOKEN.
- Phạm vi project/environment cụ thể.
- Owner hoặc team chịu trách nhiệm.
- Ngày tạo, ngày hết hạn và lịch rotate.
- Scope repository và quyền được cấp.
- Quy trình revoke khi lộ hoặc không còn sử dụng.

Không lưu token trong:

- Source code, Dockerfile, file Compose hoặc repository variable được commit.
- File .env đưa vào Git.
- Build argument hoặc ENV của Dockerfile.
- Image layer, label hoặc command line.
- Artifact pipeline không được kiểm soát.
- Log, test report, cache hoặc terminal transcript công khai.

Biến CI được đánh dấu masked/protected có thể giảm nguy cơ vô tình hiển thị, nhưng không biến mọi cách sử dụng secret thành an toàn. Script có thể in giá trị đã giải mã, chia nhỏ token để vượt masking, gửi token qua network hoặc lưu vào file artifact. Secret masking là lớp bảo vệ bổ sung, không phải ranh giới tin cậy duy nhất.

### 7. Truyền password bằng stdin thay vì command-line argument

Khi dùng Docker CLI, truyền token qua stdin:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

Không dùng dạng truyền password trực tiếp bằng option command line, vì argument có thể bị lộ qua process listing, shell history, log hoặc công cụ giám sát. Option password-stdin tránh đưa token vào command-line argument của Docker CLI. Tuy nhiên, pipeline vẫn phải bảo vệ environment/secret store, stdin, process memory và Docker credential configuration.

Nếu dùng token ngắn hạn qua OIDC, lấy token ngay trước khi login và không lưu nó thành file lâu dài. Xóa biến tạm hoặc kết thúc job để giảm thời gian credential còn hiện diện trong runner process environment; việc unset không bảo đảm xóa mọi bản sao khỏi memory/log đã phát sinh.

### 8. Bảo vệ Docker config và credential helper

Sau khi đăng nhập, Docker CLI thường lưu thông tin xác thực trong Docker config directory. Nếu không cấu hình credential helper/store, file config có thể chứa trường auth được encode Base64; Base64 không phải mã hóa và không bảo vệ token khỏi người đọc được file.

Có thể dùng Docker credential helper hoặc credential store của hệ điều hành khi môi trường hỗ trợ. Với CI runner dùng một lần, có thể tạo thư mục config riêng cho job:

~~~bash
export DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$DOCKER_CONFIG"

printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin

docker build -t registry.example.com/team/orders:"$IMAGE_TAG" .
docker push registry.example.com/team/orders:"$IMAGE_TAG"

docker logout registry.example.com
rm -rf "$DOCKER_CONFIG"
~~~

Ví dụ trên giả định runner Linux, có quyền tạo thư mục tạm và token được cung cấp an toàn. Nếu job bị hủy đột ngột, bước logout/cleanup có thể không chạy; runner dùng một lần và cơ chế cleanup của nền tảng giúp giới hạn rủi ro. Không dùng thư mục Docker config chung giữa job hoặc giữa project có mức tin cậy khác nhau.

Trên Windows runner, cách tạo thư mục tạm và đặt ACL cần dùng PowerShell tương ứng. Không sao chép nguyên lệnh shell Linux sang runner Windows.

### 9. Tách credential pull và push

Một pipeline build thường cần pull base image và push image kết quả. Có thể dùng cùng credential nếu registry chỉ hỗ trợ một scope phù hợp, nhưng nếu có thể hãy tách:

- **Pull-only identity:** đọc base image hoặc artifact được phép.
- **Push identity:** ghi image vào repository build đích.
- **Runtime pull identity:** đọc image khi deploy hoặc khởi động workload.

Tách quyền giúp giảm hậu quả nếu credential runtime bị lộ: kẻ tấn công không thể ghi image giả mạo vào repository. Ngược lại, nếu build token bị lộ, phạm vi ghi cũng bị giới hạn ở repository được phép.

Ví dụ phân quyền:

| Repository | Build job | Scan job | Production runtime |
|---|---|---|---|
| base/java-runtime | Pull | Không cần hoặc Pull nếu scan base | Không cần trực tiếp |
| team/orders | Push và Pull nếu cần | Pull | Pull |
| team/payments | Không có quyền | Không có quyền | Không có quyền |

Nếu pipeline cần promote image từ staging sang production repository, cấp read cho nguồn và write cho đích; không cấp write trên mọi repository.

### 10. Phân quyền theo repository, project và môi trường

Một credential tốt nên được giới hạn theo nhiều chiều nếu registry hỗ trợ:

1. **Repository:** chỉ thao tác trên image repository cần thiết.
2. **Action:** pull, push, delete, manage được tách biệt.
3. **Project/group:** chỉ project CI được ủy quyền.
4. **Environment:** staging và production có identity khác nhau.
5. **Branch/tag:** chỉ protected branch hoặc release workflow được push tag phát hành.
6. **Audience/subject:** OIDC token chỉ được chấp nhận từ workload cụ thể.

Ví dụ, job từ pull request bên ngoài có thể chạy unit test và build image cục bộ nhưng không được nhận push credential. Job release từ protected branch hoặc protected environment mới được phép lấy token push. Điều này đặc biệt quan trọng với pipeline chạy code do contributor bên ngoài cung cấp.

Không chỉ dựa vào tên branch trong script để bảo vệ secret. Cần dùng cơ chế protected variable/environment, approval gate hoặc trust policy phía registry/identity provider để người sửa pipeline không thể tự bỏ điều kiện.

### 11. Không đưa credential vào image hoặc build layer

Credential registry dùng để đăng nhập registry trong pipeline, không phải dữ liệu ứng dụng cần nằm trong image. Không truyền token qua Dockerfile ARG hoặc ENV:

~~~dockerfile
# Không dùng cho credential
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
~~~

ARG có thể xuất hiện trong metadata/build history hoặc cache theo cách phụ thuộc builder; ENV được lưu trong image configuration và có thể được đọc khi inspect. Nếu build cần truy cập private package hoặc private source, dùng BuildKit secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=package_token \
    TOKEN="$(cat /run/secrets/package_token)" && \
    /usr/local/bin/fetch-private-dependency --token "$TOKEN"
~~~

Truyền secret khi build:

~~~bash
docker buildx build \
  --secret id=package_token,env=PACKAGE_TOKEN \
  -t registry.example.com/team/app:build .
~~~

Secret mount chỉ có hiệu lực trong instruction RUN tương ứng và không tự động được commit vào layer như file thường. Tuy vậy, script trong RUN vẫn có thể làm lộ token nếu echo, ghi vào artifact, đưa vào URL/log hoặc lưu vào filesystem khác. Build secret giảm nguy cơ lưu credential trong image; nó không làm code build trở nên đáng tin cậy.

Credential dùng để push image nên được cấp cho bước đăng nhập/push sau khi build hoàn tất, không cần đưa vào Docker build context.

### 12. Pipeline có pull request từ fork hoặc mã không tin cậy

Một rủi ro phổ biến là job nhận secret rồi chạy script do contributor kiểm soát. Nếu pull request từ fork có thể sửa workflow, Dockerfile hoặc script build, token push có thể bị gửi ra ngoài.

Nguyên tắc:

- Không cấp push credential cho pipeline chạy mã từ fork hoặc nguồn không tin cậy.
- Tách workflow kiểm tra pull request khỏi workflow release.
- Chỉ lấy credential trong job cần thao tác registry, càng muộn càng tốt.
- Dùng protected branch, protected environment và approval gate.
- Với OIDC, ràng buộc subject/audience/branch/environment ở phía trust policy.
- Hạn chế quyền runner và network egress của job không tin cậy.
- Không tái sử dụng workspace hoặc Docker config của job tin cậy cho job không tin cậy.

Việc chỉ đánh dấu secret là masked/protected trong CI có thể chưa đủ nếu workflow có thể được chạy trên branch hoặc event không đúng điều kiện. Cần xác minh semantics cụ thể của nền tảng CI.

### 13. Ví dụ pipeline tổng quát dùng secret và Docker login

Một job build/push có thể triển khai theo thứ tự:

~~~yaml
steps:
  - name: Build image
    run: docker build -t registry.example.com/team/orders:$IMAGE_TAG .

  - name: Login to registry
    env:
      REGISTRY_USER: CI_SECRET_REGISTRY_USER
      REGISTRY_TOKEN: CI_SECRET_REGISTRY_PUSH_TOKEN
    run: |
      printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
        --username "$REGISTRY_USER" \
        --password-stdin

  - name: Push image
    run: docker push registry.example.com/team/orders:$IMAGE_TAG
~~~

Đây là ví dụ YAML minh họa luồng, không phải file workflow hoàn chỉnh cho một CI provider cụ thể. Tên CI_SECRET_REGISTRY_USER và CI_SECRET_REGISTRY_PUSH_TOKEN là placeholder cho secret binding của nền tảng. Cú pháp expression, cách khai báo secret, quyền OIDC và shell phụ thuộc nền tảng. Trong pipeline thực tế, đặt login trước thao tác pull private base image nếu cần; hoặc login trước push nếu image đã build xong.

Nên dùng tag duy nhất theo commit/build và ghi lại digest trả về từ registry. Không dùng tag mutable như latest làm định danh duy nhất cho release. Credential chỉ cho phép ghi repository; chính sách tag immutability và signing/attestation là các lớp kiểm soát bổ sung.

### 14. Ví dụ lấy credential qua OIDC trước khi push

Luồng lệnh giả định của một hệ thống hỗ trợ OIDC:

~~~bash
# CI platform cung cấp identity token qua cơ chế riêng của runner.
# Lệnh exchange dưới đây là placeholder, thay bằng API/CLI của registry.
OIDC_TOKEN="$(ci-oidc-token --audience registry.example.com)"
REGISTRY_TOKEN="$(registry-exchange-token \
  --identity-token "$OIDC_TOKEN" \
  --repository team/orders \
  --scope push,pull)"

printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username ci-build-orders \
  --password-stdin

docker push registry.example.com/team/orders:"$IMAGE_TAG"
~~~

Các lệnh ci-oidc-token và registry-exchange-token là tên minh họa, không phải CLI chuẩn dùng chung. Cần thay bằng tích hợp được nhà cung cấp CI/registry hỗ trợ. Không lưu OIDC_TOKEN hoặc REGISTRY_TOKEN vào artifact; tránh bật shell tracing trong đoạn này.

Nếu exchange token được cấp quyền push,pull cho cả registry, hãy kiểm tra scope có thực sự bị giới hạn vào repository team/orders hay không. Tên scope trong ví dụ là minh họa; mỗi registry có cú pháp và cách ánh xạ permission khác nhau.

### 15. Thời hạn, refresh và xử lý job chạy lâu

Token ngắn hạn giảm cửa sổ sử dụng nếu bị lộ, nhưng pipeline phải xử lý việc hết hạn giữa job:

- Ước lượng thời lượng build, scan và push theo image lớn nhất.
- Tạo token gần thời điểm cần dùng, tránh cấp quá sớm rồi để chờ.
- Kiểm tra expiry trước thao tác dài nếu API cung cấp thông tin.
- Nếu registry hỗ trợ refresh hoặc token exchange, lấy token mới trước khi token hiện tại hết hạn.
- Nếu không thể refresh, chia job thành các giai đoạn có ranh giới rõ và xác thực lại khi cần.
- Khi token hết hạn, không retry vô hạn với cùng credential; dừng và lấy credential mới hoặc báo lỗi rõ ràng.

TTL phải cân bằng giữa bảo mật và độ tin cậy. Token ngắn hơn thời gian upload lớn nhất sẽ làm job thất bại lặp lại; token quá dài làm tăng thời gian kẻ tấn công có thể sử dụng nếu bị đánh cắp. Đo thời gian thật của pipeline và dùng TTL phù hợp với giới hạn do nhà cung cấp cho phép.

### 16. Rotation và thu hồi credential

Credential tĩnh cần có vòng đời quản lý:

1. Tạo credential mới với cùng scope tối thiểu.
2. Cập nhật secret store của CI/runtime.
3. Chạy thử pull/push trên repository kiểm thử hoặc job an toàn.
4. Chuyển workload sang credential mới.
5. Xác nhận không còn job hoặc runtime phụ thuộc credential cũ.
6. Revoke credential cũ.
7. Ghi nhận thời điểm rotate, owner và kết quả kiểm tra.

Không revoke token cũ trước khi đã xác nhận credential mới hoạt động nếu việc đó làm gián đoạn release hoặc runtime pull. Với credential bị nghi lộ, ưu tiên revoke ngay theo incident procedure, sau đó cấp lại và kiểm tra các image/tag bị ảnh hưởng.

Rotation định kỳ không thay thế thu hồi theo sự kiện. Cần revoke ngay khi nhân sự/runner không còn được phép truy cập, repository đổi owner, pipeline bị xóa, secret xuất hiện trong log hoặc token có dấu hiệu bị sử dụng bất thường.

### 17. Audit và theo dõi việc sử dụng credential

Registry audit log nên cho phép xác định:

- Principal hoặc robot account đã xác thực.
- Repository/tag/digest được truy cập.
- Hành động pull, push, delete hoặc permission change.
- Thời điểm, source IP hoặc runner identity nếu có.
- Kết quả thành công/thất bại.
- Token/credential ID hoặc key ID không nhạy cảm để phục vụ revoke.

Không ghi raw token vào audit log. Nếu registry chỉ log username chung cho nhiều pipeline, khó xác định nguồn phát sinh hành động; hãy tách principal theo project/workload khi có thể.

Theo dõi bất thường như push từ runner lạ, push vào repository production từ branch không được phép, pull từ vùng không mong đợi hoặc hoạt động ngoài giờ release. Audit log cần được lưu theo chính sách bảo mật và có quyền truy cập giới hạn.

### 18. Credential pull cho runtime và cluster

Credential push của CI không nên được cài trên production host chỉ để runtime pull image. Runtime thường chỉ cần pull:

- Dùng read-only deploy token hoặc robot account theo repository.
- Với Kubernetes, lưu credential trong imagePullSecret hoặc dùng credential provider/identity integration của nền tảng.
- Hạn chế secret theo namespace/service account nếu cơ chế hỗ trợ.
- Không chia sẻ một pull secret toàn quyền giữa mọi workload nếu có thể tách.
- Ưu tiên credential provider tự làm mới token khi registry/cloud hỗ trợ.
- Đảm bảo secret được mã hóa khi lưu trong control plane/secret store và giới hạn quyền đọc.

Một image pull secret trong Kubernetes không tự biến token thành an toàn nếu mọi user có quyền đọc Secret trong namespace. RBAC, encryption at rest, node access và quyền service account đều là phần của ranh giới bảo vệ.

### 19. Không để credential lọt vào log hoặc cache

Các thao tác cần kiểm soát:

- Không bật set -x hoặc debug trace khi secret đang hiện diện.
- Không dùng echo token để kiểm tra secret store.
- Không truyền token trong URL vì URL dễ xuất hiện trong log proxy và error report.
- Không ghi Docker config, credential file hoặc shell environment vào artifact.
- Không cache thư mục chứa Docker config giữa job khác trust level.
- Không lưu core dump hoặc debug bundle có thể chứa token nếu không có kiểm soát.
- Dùng masking của CI như một lớp phụ và kiểm tra log sau lần chạy thử.
- Xóa file tạm và logout khi job hoàn tất; dùng runner ephemeral để giới hạn dữ liệu còn lại.

Nếu cần debug authentication, log hostname registry, username/service identity không nhạy cảm, scope dự kiến, HTTP status hoặc error code đã redaction. Không log Authorization header, token response hoặc request body chứa credential.

### 20. Mô hình phân quyền tham khảo

~~~text
                 +-------------------------+
                 | CI build identity       |
                 | pull base, push build   |
                 +------------+------------+
                              |
                              v
                    Registry: staging repo
                              |
                    scan / sign / approve
                              |
                              v
                 +-------------------------+
                 | Release/promote identity|
                 | read source, write dest |
                 +------------+------------+
                              |
                              v
                    Registry: release repo
                              |
                    deploy by digest
                              |
                              v
                 +-------------------------+
                 | Runtime pull identity   |
                 | read-only on release    |
                 +-------------------------+
~~~

CI build identity không cần quyền xóa release image. Runtime pull identity không cần push. Release identity có thể là job riêng được bảo vệ bằng approval và chỉ hoạt động khi image scan/signature policy đạt.

### 21. Checklist cấp credential registry cho pipeline

- [ ] Xác định repository và thao tác cần thiết ở từng job.
- [ ] Tách pull, push, delete và admin permission.
- [ ] Dùng service identity/robot account thay tài khoản cá nhân khi có thể.
- [ ] Ưu tiên OIDC federation hoặc workload identity để lấy token ngắn hạn.
- [ ] Ràng buộc issuer, audience, subject, project, branch và environment.
- [ ] Nếu dùng token tĩnh, đặt scope repository tối thiểu và ngày hết hạn.
- [ ] Lưu token trong CI secret store hoặc secret manager, không commit vào repository.
- [ ] Không truyền token qua command-line argument; dùng stdin hoặc cơ chế provider.
- [ ] Bảo vệ Docker config và dùng credential helper/DOCKER_CONFIG riêng cho job.
- [ ] Không đưa registry credential vào Dockerfile ARG/ENV, build context hoặc image layer.
- [ ] Không cấp push secret cho job chạy mã không tin cậy/fork.
- [ ] Thiết kế TTL đủ cho thời gian pull/push và có cách refresh cho job dài.
- [ ] Có owner, lịch rotation và quy trình revoke khẩn cấp.
- [ ] Dùng principal riêng cho build, scan, release và runtime khi phù hợp.
- [ ] Audit pull/push/delete theo principal và repository.
- [ ] Không log raw token, Authorization header hoặc Docker config.
- [ ] Pin image bằng digest và ghi lại artifact được pipeline phát hành.

Credential registry là quyền truy cập vào artifact mà pipeline tạo và phân phối. Cấp đúng danh tính, đúng repository, đúng hành động và đúng thời hạn giúp pipeline pull/push ổn định mà không trao quyền quản trị không cần thiết. Ưu tiên OIDC/workload identity và token ngắn hạn; nếu phải dùng token tĩnh, lưu trong secret store, truyền qua stdin hoặc credential provider, tách quyền push khỏi runtime pull, rotate/revoke có kiểm soát và audit theo principal. Credential chỉ nên tồn tại trong phạm vi job hoặc workload cần nó, không trở thành một phần của source, image, build layer hay log.
