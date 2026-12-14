# Giới hạn quyền được kế thừa khi gọi pipeline hoặc dịch vụ khác

## Vì sao quyền kế thừa có thể mở rộng phạm vi ảnh hưởng

Một pipeline CI/CD hiếm khi hoạt động độc lập. Workflow có thể gọi reusable workflow, kích hoạt pipeline ở repository khác, gửi yêu cầu đến registry, gọi dịch vụ quét bảo mật, lấy thông tin từ secret manager hoặc yêu cầu cloud cấp quyền triển khai. Mỗi lần gọi là một lần chuyển giao dữ liệu và quyền giữa các thành phần.

Rủi ro xuất hiện khi thành phần được gọi tự động nhận toàn bộ quyền của thành phần gọi. Một job chỉ cần biên dịch mã có thể vô tình nhận token ghi package; reusable workflow dùng chung có thể nhận secret production dù chỉ cần đọc repository; pipeline downstream có thể được kích hoạt bằng credential có quyền rộng hơn nhu cầu của nó. Khi nhiều lần gọi nối tiếp nhau, quyền ban đầu có thể lan qua nhiều repository, runner, dịch vụ và môi trường.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xem mỗi lời gọi pipeline hoặc dịch vụ là một ranh giới ủy quyền. Thành phần gọi (caller) phải chỉ định mục đích và quyền được phép chuyển giao. Thành phần được gọi (callee) phải xác minh danh tính caller, giới hạn quyền theo nhiệm vụ và không mặc định rằng mọi thông tin hoặc credential đi kèm đều đáng tin. Mục tiêu là ngăn quyền lan truyền ngoài ý muốn, giảm blast radius và giữ được bằng chứng về ai đã yêu cầu hành động nào.

Sau bài học này, người đọc có thể:

- Phân biệt danh tính người dùng, danh tính workload, danh tính ứng dụng và quyền truy cập tài nguyên.
- Nhận diện ambient authority, quyền kế thừa và lỗi confused deputy trong chuỗi pipeline.
- Thiết kế ranh giới caller/callee với hợp đồng đầu vào, quyền tối đa và danh tính riêng.
- Giới hạn token, secret, role và scope khi gọi reusable workflow, downstream pipeline hoặc dịch vụ khác.
- Sử dụng credential ngắn hạn và OIDC federation với ràng buộc issuer, audience, subject và môi trường.
- Phân biệt truyền quyền người dùng với quyền của workload.
- Kiểm toán đường đi của quyền qua các pipeline và xử lý khi credential bị lộ.

## 1. Danh tính và quyền là hai khái niệm khác nhau

Danh tính trả lời câu hỏi **ai hoặc thành phần nào đang thực hiện hành động**. Quyền trả lời câu hỏi **danh tính đó được phép làm gì trên tài nguyên nào**. Một pipeline có thể chạy dưới danh tính GitHub App, service account, managed identity, cloud role hoặc tài khoản build. Mỗi danh tính cần có quyền riêng theo nhiệm vụ.

| Loại danh tính | Ví dụ | Quyền thường cần |
|---|---|---|
| Người dùng | Developer, reviewer, release manager, operator | Mở pull request, phê duyệt, khởi chạy release theo vai trò |
| Danh tính workload | Job build, workflow deploy, runner agent | Đọc mã, ghi artifact, triển khai đúng môi trường |
| Danh tính ứng dụng | GitHub App, GitLab integration, CI service principal | Tạo check, đọc repository hoặc gọi API được cấp |
| Danh tính dịch vụ | Registry client, secret manager client, scanner service | Truy cập đúng API và tài nguyên được ủy quyền |
| Danh tính tài nguyên | Cloud role, Kubernetes service account, database role | Quyền thực thi trên tài nguyên đích |

Không nên suy luận rằng người khởi tạo một pipeline phải tự động truyền toàn bộ quyền của mình cho mọi job. Cũng không nên suy luận rằng một job có thể dùng mọi quyền của runner hoặc service account chỉ vì credential đang tồn tại trong môi trường.

Một số khái niệm cần phân biệt:

- **Principal:** danh tính được hệ thống xác thực và gắn quyền.
- **Permission:** thao tác được phép, chẳng hạn đọc repository, ghi package hoặc cập nhật deployment.
- **Scope:** phạm vi tài nguyên hoặc thao tác mà token/credential có thể truy cập.
- **Audience:** dịch vụ đích được phép chấp nhận token.
- **Claim:** thuộc tính về danh tính hoặc ngữ cảnh, ví dụ repository, branch, workflow, environment hoặc tenant.
- **Credential:** bằng chứng dùng để chứng minh danh tính, ví dụ token, certificate, key hoặc signed assertion.
- **Delegation:** việc một principal cho phép principal khác thực hiện một tập hành động trong phạm vi xác định.
- **Impersonation:** một thành phần hoạt động như một danh tính khác; cần được kiểm soát rõ vì có thể làm mất dấu chủ thể thực sự.

Một token hợp lệ chưa chắc có quyền phù hợp. Một danh tính hợp lệ cũng không tự động được phép thực hiện mọi hành động mà dịch vụ đích hỗ trợ. Quyết định phải dựa trên principal, audience, scope, claims, thời hạn và policy của tài nguyên.

## 2. Quyền được kế thừa xuất hiện ở đâu?

Quyền có thể lan truyền qua nhiều cơ chế. Một số được nền tảng hỗ trợ có chủ đích; một số phát sinh do cấu hình tiện lợi hoặc môi trường dùng chung.

| Cơ chế | Cách quyền được chuyển | Rủi ro |
|---|---|---|
| Truyền token trực tiếp | Caller gửi bearer token cho callee | Callee có thể dùng mọi quyền trong token, kể cả quyền không cần |
| Kế thừa secret | Workflow hoặc pipeline con nhận toàn bộ secret của caller/project | Secret không liên quan bị lộ cho mã hoặc job không tin cậy |
| Reusable workflow | Workflow được gọi chạy trong ngữ cảnh quyền do caller cấp | Một workflow dùng chung có thể nhận quyền quá rộng hoặc bị thay đổi để lạm dụng |
| Downstream pipeline | Pipeline A kích hoạt pipeline B bằng trigger token hoặc service identity | Quyền của token/người tạo trigger có thể rộng hơn phạm vi pipeline B |
| Runner dùng chung | Job kế tiếp có thể truy cập credential, workspace hoặc agent state của job trước | Quyền tồn dư vượt qua ranh giới job |
| Cloud role assumption | Job đổi danh tính CI thành role cloud | Trust policy rộng cho phép branch/repository/workflow không mong đợi nhận role |
| Service connection | Pipeline dùng kết nối được cấu hình ở project/tổ chức | Nhiều pipeline có thể sử dụng cùng một service principal có quyền rộng |
| Environment variables/context | Token hoặc credential tự động xuất hiện trong môi trường job | Mã chạy trong job có thể đọc credential dù nhiệm vụ không cần |
| Workflow output/artifact | Dữ liệu hoặc tham số từ workflow khác được tiêu thụ | Dữ liệu bị giả mạo hoặc không được xác minh nguồn gốc |

Một hệ thống có thể không có tính năng tên là “inherit permissions” nhưng vẫn có quyền kế thừa thông qua token được truyền, credential gắn trên runner, service connection được chia sẻ hoặc role mặc định của tài khoản build. Vì vậy, hãy theo dõi quyền thực tế mà tiến trình có thể sử dụng, không chỉ đọc cấu hình hiển thị ở cấp workflow.

## 3. Ambient authority và lỗi confused deputy

### Ambient authority

Ambient authority là quyền sẵn có trong môi trường mà thành phần có thể sử dụng dù nhiệm vụ hiện tại không yêu cầu. Ví dụ:

- Runner có biến môi trường chứa token ghi repository.
- Container build được mount socket điều khiển container host.
- Job test chạy dưới service account có quyền đọc secret production.
- Agent CI giữ credential cloud trong profile dùng chung.
- Workflow con có thể đọc toàn bộ secret của repository vì caller truyền kế thừa.
- Pipeline downstream có thể dùng service connection cấp ở cấp project mà không cần được chỉ định trong lời gọi.

Ambient authority khiến code path tưởng như vô hại có thể thực hiện hành động có đặc quyền. Một dependency cài đặt, script test hoặc plugin build bị xâm nhập có thể đọc credential từ môi trường và dùng quyền đó.

Cách giảm ambient authority:

- Chỉ đưa credential vào job cần dùng và chỉ trong bước cần thiết.
- Dùng runner tạm thời; hủy workspace, process và credential sau job.
- Không gắn service account có quyền rộng vào mọi runner.
- Tách job build, ký artifact và deploy thành các danh tính riêng.
- Không mount socket, file credential hoặc thư mục nhạy cảm khi job không cần.
- Giới hạn network egress để mã trong job không thể tùy ý gửi credential ra ngoài.
- Kiểm tra quyền thực tế từ bên trong job bằng danh tính và API mà nó có thể truy cập.

### Confused deputy

Confused deputy xảy ra khi một thành phần có quyền cao thực hiện hành động thay cho caller mà không xác minh caller có quyền yêu cầu hành động đó. Ví dụ, một workflow deploy có quyền production nhận input từ pipeline của pull request và triển khai ref do contributor cung cấp. Workflow deploy là deputy có quyền cao; caller lợi dụng nó để thực hiện hành động vượt quyền của mình.

Một tình huống khác là dịch vụ build có token ghi registry. Một pipeline không tin cậy có thể gọi dịch vụ build và yêu cầu publish package tùy ý. Nếu dịch vụ chỉ kiểm tra request có hợp lệ về cấu trúc mà không kiểm tra repository, branch, approval và release policy, nó trở thành confused deputy.

Để tránh lỗi này, callee cần tự đánh giá quyền của caller và điều kiện nghiệp vụ. Không nên coi việc caller đã xác thực là đủ để chấp thuận mọi hành động. Callee cần biết ai yêu cầu, yêu cầu cho tài nguyên nào, bằng chứng nào chứng minh mục đích và quyền tối đa của caller là gì.

## 4. Mô hình luồng ủy quyền giữa các pipeline

Hãy vẽ quyền đi cùng dữ liệu qua từng lần gọi. Ví dụ:

```mermaid
flowchart LR
    A[Developer / Pull request] --> B[CI pipeline A]
    B --> C[Reusable workflow B]
    C --> D[Artifact registry]
    B --> E[Scanner service]
    B --> F[Release pipeline C]
    F --> G[OIDC identity provider]
    G --> H[Cloud deploy role]
    H --> I[Production environment]
    J[Policy and approval] --> F
    K[Audit records] --> B
    K --> C
    K --> E
    K --> F
    K --> H
```

Với mỗi mũi tên, hãy ghi:

1. Principal ở phía gọi và principal ở phía nhận.
2. Credential hoặc token được dùng; ai phát hành và ai xác minh.
3. Audience, scope, claims và thời hạn.
4. Dữ liệu được truyền: ref, commit SHA, artifact digest, tham số hoặc report.
5. Quyền tối đa caller có thể ủy quyền.
6. Điều kiện callee phải tự xác minh trước hành động.
7. Log nào liên kết được lời gọi với hành động thực tế.

Một sơ đồ chỉ có các job mà không có danh tính và quyền sẽ bỏ qua phần quan trọng nhất của mô hình đe dọa. Một pipeline gọi dịch vụ khác là một quan hệ ủy quyền, không chỉ là một bước kỹ thuật.

## 5. Nguyên tắc giới hạn quyền khi gọi thành phần khác

Có thể áp dụng các nguyên tắc sau cho reusable workflow, downstream pipeline, service API và cloud role.

### Quyền giảm dần theo chuỗi

Quyền của callee không được rộng hơn quyền tối đa caller được phép ủy quyền. Khi chuỗi gọi kéo dài, mỗi bước chỉ giữ quyền cần cho nhiệm vụ tiếp theo. Nếu caller có quyền đọc repository và ghi artifact staging, nó không nên tạo được callee có quyền deploy production chỉ bằng cách truyền một tham số.

### Không truyền credential nếu chỉ cần dữ liệu

Nếu callee chỉ cần biết commit SHA hoặc artifact digest, hãy truyền giá trị đó như dữ liệu đã kiểm tra. Không truyền token của caller để callee tự tìm dữ liệu nếu có thể cấp một quyền đọc giới hạn riêng. Credential và dữ liệu có mục đích khác nhau; tránh dùng token như một cách vận chuyển tiện lợi.

### Ràng buộc audience và tài nguyên đích

Token nên được cấp cho đúng dịch vụ đích. Một token dùng cho registry không nên được chấp nhận bởi deployment API. Nếu một hệ thống hỗ trợ audience riêng, đặt audience cụ thể và xác minh tại callee. Scope nên giới hạn repository, project, package, environment hoặc resource cần truy cập.

### Credential ngắn hạn và có thể thu hồi

Ưu tiên token có thời hạn ngắn, được cấp ngay trước hành động và hết hiệu lực sau đó. Tránh PAT hoặc service token dùng lâu dài, chia sẻ giữa nhiều workflow hoặc lưu trên runner. Có quy trình thu hồi, xoay vòng và theo dõi việc sử dụng.

### Danh tính riêng theo nhiệm vụ

Build, scan, sign, publish và deploy thường cần quyền khác nhau. Dùng workload identity riêng để giảm blast radius. Không dùng một service account chung cho tất cả job chỉ để đơn giản hóa cấu hình.

### Giới hạn số bước ủy quyền

Mỗi hop làm tăng độ phức tạp của việc xác minh. Giữ chuỗi gọi ngắn và có chủ sở hữu; tránh pipeline A gọi B, B gọi C, C gọi D rồi tất cả cùng dùng một token ban đầu. Nếu cần nhiều bước, hãy xác thực lại tại từng ranh giới và ghi liên kết run ID.

### Callee tự xác minh

Không phụ thuộc hoàn toàn vào policy của caller. Callee cần kiểm tra repository, workflow identity, ref, commit SHA, artifact digest, environment và approval trước hành động nhạy cảm. Đây là cách bảo vệ khi caller bị cấu hình sai hoặc bị xâm nhập.

## 6. Phân biệt quyền của người dùng với quyền của workload

Một pipeline có thể được khởi tạo bởi người dùng, nhưng các job thường chạy dưới danh tính máy. Cần quyết định rõ hành động downstream đang sử dụng quyền của người gọi hay quyền của workload.

| Mô hình | Danh tính được dùng tại dịch vụ đích | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| User delegation / on-behalf-of | Dịch vụ thực hiện trong phạm vi quyền người dùng đã ủy quyền | Hành động phải phản ánh quyền và trách nhiệm của người dùng | Token người dùng bị lộ; scope vượt mục đích; mất liên kết audit |
| Workload identity | Dịch vụ nhận diện job hoặc service account | Tác vụ tự động như build, scan, publish hoặc deploy | Trust policy rộng; workload không đáng tin được cấp role |
| Service account dùng chung | Nhiều job cùng dùng một principal | Chỉ trong phạm vi nhỏ, có kiểm soát chặt | Khó truy nguồn hành động và blast radius lớn |
| Token exchange | Caller đổi token hiện tại lấy token mới giới hạn cho audience/scope đích | Chuỗi dịch vụ cần chuyển quyền có kiểm soát | Cấu hình issuer/audience/subject sai hoặc cho phép đổi token quá rộng |

Không nên đưa access token phiên đăng nhập của developer vào pipeline để tiện truy cập dịch vụ. Token đó có thể chứa quyền người dùng, sống lâu hơn job và có thể truy cập dữ liệu cá nhân hoặc tài nguyên ngoài mục đích build. Nếu hành động cần gắn với người phê duyệt, ghi actor và approval vào audit record, rồi dùng workload identity riêng để thực hiện hành động được phê duyệt.

## 7. Reusable workflow: quyền của caller và callee

Reusable workflow giúp chuẩn hóa build, scan hoặc deploy giữa nhiều repository. Tuy nhiên, workflow được gọi có thể chạy với token và secret được caller chuyển cho nó. Hãy xem lời gọi reusable workflow là một API có hợp đồng quyền.

Với GitHub Actions:

- Caller xác định quyền của GITHUB_TOKEN cho job gọi reusable workflow.
- Reusable workflow không thể nâng quyền GITHUB_TOKEN vượt quá quyền caller đã cấp; trong chuỗi reusable workflow, quyền có thể được giữ nguyên hoặc giảm xuống.
- Secrets có thể được truyền rõ ràng theo từng tên đã khai báo trong workflow được gọi.
- Cú pháp kế thừa toàn bộ secret như secrets: inherit tiện lợi nhưng có thể đưa secret không liên quan vào workflow con; chỉ dùng khi phạm vi tin cậy và nhu cầu đã được đánh giá.
- Workflow được gọi nên được pin theo commit SHA hoặc revision bất biến khi có thể, vì thay đổi workflow dùng chung có thể ảnh hưởng nhiều repository.
- Workflow con vẫn cần kiểm tra input, ref, artifact và môi trường; không mặc định caller đã kiểm tra mọi điều kiện.

Ví dụ caller chỉ cấp quyền đọc cho workflow kiểm thử:

```yaml
jobs:
  test:
    uses: company/ci-library/.github/workflows/test.yml@<PINNED_COMMIT_SHA>
    permissions:
      contents: read
```

Nếu workflow con cần ghi package, hãy tạo job phát hành riêng sau khi qua gate và chỉ cấp quyền ghi cần thiết cho job đó. Không cấp packages: write cho toàn bộ pipeline nếu phần lớn job chỉ cần đọc mã và chạy test.

Ví dụ truyền secret có chọn lọc:

```yaml
jobs:
  publish:
    uses: company/ci-library/.github/workflows/publish.yml@<PINNED_COMMIT_SHA>
    permissions:
      contents: read
      packages: write
    secrets:
      registry-token: explicitly-mapped-staging-credential
```

Workflow được gọi phải khai báo secret registry-token trong phần workflow_call.secrets. Giá trị explicitly-mapped-staging-credential là placeholder biểu thị một secret được caller ánh xạ rõ ràng, không phải giá trị credential thực tế. Ví dụ này chỉ phù hợp khi caller đã được phép phát hành vào registry staging và callee không chuyển token sang job không cần thiết. Đối với production, nên dùng environment protection và credential ngắn hạn thay vì token ghi lâu dài.

### Những điểm cần review trong reusable workflow

- Workflow có thể được gọi từ repository hoặc branch nào?
- Caller có thể truyền ref, environment, registry hoặc URL tùy ý không?
- Quyền GITHUB_TOKEN được giới hạn ở cấp job chưa?
- Secret nào được truyền; secret nào không cần?
- Workflow có dùng secret trong bước chạy mã do pull request kiểm soát không?
- Action, tool và reusable workflow phụ thuộc có được pin không?
- Callee có thể gọi workflow hoặc dịch vụ khác với quyền cao hơn không?
- Kết quả và artifact có gắn với caller repository, commit SHA và run ID không?

## 8. Downstream pipeline và pipeline đa repository

Pipeline downstream cho phép một repository kích hoạt pipeline khác, ví dụ pipeline ứng dụng gọi pipeline triển khai hoặc pipeline nền tảng gọi pipeline kiểm tra nhiều dịch vụ. Rủi ro chính là caller có thể truyền token, biến, ref hoặc quyền của mình sang pipeline nhận.

Một hợp đồng gọi downstream cần định nghĩa:

- Caller repository/project và workflow identity được phép gọi.
- Callee project/repository và pipeline entrypoint được phép chạy.
- Loại trigger và hành động được phép.
- Commit SHA hoặc artifact digest đầu vào.
- Input schema, giá trị hợp lệ và giới hạn kích thước.
- Danh tính callee dùng để truy cập tài nguyên.
- Credential nào được tạo mới ở phía callee; credential nào tuyệt đối không được truyền.
- Quy tắc approval, environment và policy trước deploy.
- Cách liên kết run ID của caller với run ID của callee.

Không truyền toàn bộ biến môi trường của pipeline cha cho pipeline con. Biến có thể chứa token, secret, endpoint nội bộ hoặc thông tin môi trường. Chỉ truyền danh sách input được cho phép; các secret cần thiết được lấy từ secret manager bằng danh tính riêng của callee.

### GitLab CI/CD

Trong GitLab, CI_JOB_TOKEN là token tạm thời được tạo cho job và có thể dùng để truy cập một số tài nguyên GitLab theo phạm vi được hỗ trợ. Quyền truy cập giữa project có thể được giới hạn bằng job token allowlist và các quyền được cấu hình. Hãy rà soát allowlist, quyền của user tạo pipeline và endpoint mà token có thể gọi.

Trigger token, pipeline trigger và multi-project pipeline có semantics khác nhau về danh tính và quyền. Không nên giả định rằng mọi downstream pipeline đều chạy với cùng quyền hoặc cùng danh tính của caller. Cần xác định token loại nào được sử dụng, quyền của chủ sở hữu token, project nhận, biến được forward và cách downstream job được xác thực. Không lưu trigger token dài hạn trong biến có thể đọc bởi pipeline không tin cậy.

### Azure DevOps

Trong Azure DevOps, job access token được cấp cho job theo phạm vi authorization scope được cấu hình ở tổ chức/project. Service connection có thể cho phép pipeline truy cập cloud hoặc dịch vụ bên ngoài. Cần giới hạn job authorization scope theo project khi phù hợp, giới hạn pipeline nào được phép dùng service connection và tách service principal theo môi trường.

Một pipeline downstream không nên mặc định nhận quyền của mọi pipeline trong project. Kiểm tra build service identity, permission của pipeline resource, service connection authorization và quyền trên repository/artifact. Với deployment production, dùng environment approval/check và identity có scope riêng.

### Jenkins

Trong Jenkins, credentials có thể được cấu hình ở cấp folder hoặc toàn controller. Job downstream có thể chạy trong cùng controller và truy cập credential nếu quyền folder/job cho phép. Dùng folder-scoped credentials, credential binding chỉ trong bước cần thiết và phân quyền job-to-job. Không để job pull request hoặc job từ branch không tin cậy truy cập credential của folder phát hành. Tách agent và workspace theo mức tin cậy.

Các ví dụ nền tảng này minh họa một nguyên tắc chung: token ngắn hạn không đồng nghĩa quyền hẹp. Cần xem scope, allowlist, owner, project boundary và cách quyền được kế thừa thực tế.

## 9. Gọi dịch vụ khác: OAuth, token exchange và workload identity

Khi pipeline gọi registry, scanner, secret manager hoặc cloud API, nên ưu tiên danh tính workload thay vì token người dùng. Một workload identity có thể được xác thực bằng OIDC hoặc cơ chế federation, sau đó đổi lấy token ngắn hạn tại dịch vụ đích.

### OAuth client credentials

Client credentials phù hợp khi một workload gọi API với quyền của chính ứng dụng/workload. Client identity được cấp một tập scope nhất định. Secret hoặc private key của client cần được bảo vệ; nếu có thể, dùng certificate hoặc workload federation để giảm credential dài hạn.

### Delegated token và on-behalf-of

Delegated token đại diện cho người dùng và chỉ phù hợp khi dịch vụ đích cần thực thi trong phạm vi quyền người dùng. Pipeline CI/CD thường không cần mang phiên đăng nhập của developer. Nếu cần chứng minh ai phê duyệt, lưu actor ID và approval event, còn job deploy sử dụng workload identity riêng.

### Token exchange

Token exchange cho phép một hệ thống đổi token đầu vào lấy token mới với audience và scope khác. Đây là cơ chế hữu ích để giới hạn token cho dịch vụ đích, nhưng cần xác minh:

- Issuer của token đầu vào có nằm trong danh sách tin cậy?
- Audience của token đầu vào có dành cho token exchange service?
- Subject có đúng repository, workflow hoặc workload không?
- Token mới chỉ có scope và audience cần thiết?
- Token mới có thời hạn ngắn và không thể đổi tiếp thành quyền rộng hơn?
- Dịch vụ đích có xác minh issuer, audience, expiry và claims của token mới?

Không chuyển tiếp token gốc qua nhiều dịch vụ nếu có thể đổi sang token riêng cho từng audience. Một bearer token bị lấy có thể bị sử dụng bởi bất kỳ bên nào giữ được nó trong thời hạn hiệu lực.

## 10. OIDC federation và giới hạn quyền cloud

OIDC federation cho phép CI cung cấp một signed identity token để cloud provider xác minh workload mà không cần lưu access key dài hạn trong repository. Tuy nhiên, token OIDC chỉ an toàn khi trust policy giới hạn chặt danh tính được phép đổi thành role.

Trong GitHub Actions, job cần quyền id-token để yêu cầu OIDC token. Quyền này nên chỉ cấp cho job cần federation. Cloud trust policy nên ràng buộc issuer, audience và subject hoặc các claim tương đương với repository, ref, workflow và environment.

Ví dụ trust policy ở mức khái niệm:

```yaml
federation:
  issuer: approved_ci_issuer
  audience: cloud_security_token_service
  subject_constraints:
    repository: company/service-api
    workflow: release-deploy
    ref: refs/heads/main
    environment: production
  role:
    permissions:
      - deploy_to_named_service
      - read_deployment_state
    expires_in: short_lived
```

Đây là mô hình minh họa, không phải cú pháp policy của một cloud provider cụ thể. Cú pháp claim và cách ghép subject khác nhau theo nền tảng. Phải dùng tài liệu của provider để xác định claim thực tế, tránh đoán rằng một claim luôn có cùng tên hoặc cấu trúc.

### Các lỗi trust policy thường gặp

- Chấp nhận mọi repository trong tổ chức dù chỉ một repository cần role.
- Cho phép mọi branch hoặc mọi workflow nhận quyền production.
- Chỉ kiểm tra repository nhưng không ràng buộc workflow hoặc ref.
- Dùng audience chung cho nhiều dịch vụ khiến token bị tái sử dụng ngoài mục đích.
- Chấp nhận subject wildcard quá rộng.
- Cho phép job pull request từ fork nhận cùng role với job release.
- Cấp role có quyền quản trị cloud dù deployment chỉ cần cập nhật một ứng dụng.
- Cho phép token có thời hạn dài hoặc dùng lại qua nhiều pipeline run.

### Tách role theo môi trường

Tạo role riêng cho staging và production. Role staging có thể cho phép deploy bản thử nghiệm vào namespace staging; role production chỉ được cấp sau approval, từ workflow đã review, branch/tag được bảo vệ và artifact digest đã qua gate. Không dùng một role có thể triển khai mọi môi trường chỉ vì tiện cấu hình.

## 11. Secret inheritance và cách truyền credential an toàn

Secret inheritance thường hấp dẫn vì giảm số dòng cấu hình, nhưng nó làm mờ ranh giới quyền. Khi workflow con nhận tất cả secret, người review khó biết secret nào thực sự cần và job nào có thể đọc chúng.

Hãy áp dụng các nguyên tắc:

- Mặc định không kế thừa toàn bộ secret.
- Truyền secret theo tên cụ thể và chỉ cho workflow cần.
- Tách secret theo môi trường, repository và nhiệm vụ.
- Không đưa secret vào input thường hoặc output artifact.
- Không truyền secret từ pipeline cha sang pipeline con chỉ để callee gọi tiếp dịch vụ khác; để callee lấy credential riêng bằng workload identity.
- Không cấp secret cho job thực thi mã từ fork hoặc branch không tin cậy.
- Dùng masking như biện pháp giảm rò rỉ vô tình, không coi đó là bảo vệ khỏi mã độc.
- Thu hồi/rotate secret khi job, workflow hoặc callee bị nghi xâm nhập.

Nếu dịch vụ đích hỗ trợ OIDC hoặc token exchange, ưu tiên cấp token theo workload thay vì truyền shared secret. Nếu phải dùng secret, giới hạn scope, thời hạn, số lần dùng và tài nguyên được truy cập.

## 12. Ví dụ thiết kế caller/callee an toàn

Mô hình dưới đây minh họa cách caller truyền dữ liệu cần thiết, callee xác minh quyền và lấy danh tính riêng:

```mermaid
sequenceDiagram
    participant C as Caller pipeline
    participant P as Policy dispatcher
    participant W as Reusable workflow
    participant I as Identity provider
    participant S as Service or cloud API
    C->>P: Request + repo + SHA + artifact digest
    P->>P: Verify caller, ref, policy and approval
    P->>W: Invoke with allowlisted inputs
    W->>W: Validate inputs and required permissions
    W->>I: Request workload identity token
    I->>I: Validate issuer, audience, subject and claims
    I-->>W: Short-lived token for one audience
    W->>S: Call API with scoped token
    S->>S: Authorize principal, scope and resource
    S-->>W: Result
    W-->>C: Result + run ID + evidence reference
```

Caller không gửi bearer token production của mình. Policy dispatcher kiểm tra caller và mục đích; workflow được gọi nhận input có allowlist; identity provider cấp token mới cho đúng audience; dịch vụ đích xác minh token và quyền tài nguyên. Kết quả trả về gồm run ID và bằng chứng, không gồm credential.

### Hợp đồng gọi nên quy định

| Thành phần | Quy định |
|---|---|
| Caller | Repository, workflow identity, branch/ref và quyền được phép gọi |
| Input | Danh sách trường, kiểu, độ dài, giá trị hợp lệ và nguồn |
| Artifact | Digest bất biến, provenance và nơi lưu trữ được phép |
| Approval | Nhóm phê duyệt, environment, thời hạn và điều kiện |
| Callee identity | Workload identity riêng, audience và scope |
| Quyền tối đa | Tập hành động và tài nguyên mà callee có thể tác động |
| Output | Run ID, kết quả, artifact/report reference và audit correlation ID |
| Retry | Idempotency key, xử lý duplicate và trạng thái cuối |
| Audit | Caller, callee, token issuer, resource, action, thời điểm và policy version |

## 13. Kiểm soát quyền khi callee gọi tiếp dịch vụ khác

Một workflow được gọi có thể tiếp tục gọi scanner, registry hoặc deploy service. Đây là lúc quyền dễ lan rộng qua nhiều hop.

Mỗi lần gọi tiếp cần:

1. Xác định dịch vụ đích và audience.
2. Xác thực workload identity của callee.
3. Cấp scope tối thiểu cho đúng tài nguyên.
4. Không chuyển tiếp token của caller nếu dịch vụ đích không phải audience của token.
5. Ghi lại quan hệ parent run ID và child run ID.
6. Xác minh kết quả trả về và gắn với artifact digest hoặc resource ID.
7. Hủy hoặc để token hết hạn sau hành động.

Không để workflow A có token cloud rồi truyền token đó cho workflow B, B lại truyền cho dịch vụ C. Nếu C cần quyền riêng, hãy cấp credential riêng cho B hoặc C thông qua federation. Mỗi hop cần có danh tính riêng và quyền có thể giải thích.

Một ngoại lệ có thể là token exchange được thiết kế để ủy quyền có kiểm soát. Trong trường hợp đó, token exchange service phải giới hạn subject, audience, scope, thời hạn và số lần đổi; dịch vụ nhận phải xác minh token mới. Không coi việc đổi token là cách nâng quyền tùy ý.

## 14. Audit trail cho chuỗi ủy quyền

Khi có sự cố, cần biết quyền đã đi từ đâu đến đâu. Một log chỉ ghi “pipeline succeeded” không đủ để xác định danh tính và quyền đã được sử dụng.

Audit record nên liên kết:

caller repository/project → caller workflow/run ID → caller identity → callee repository/workflow/run ID → credential issuer → subject/audience/scope → target resource → action → approval → artifact digest → outcome

Không ghi access token, refresh token, private key hoặc secret vào log. Có thể ghi token ID, issuer, audience, subject, expiry và fingerprint không nhạy cảm nếu hệ thống hỗ trợ. Ghi nhận quyền đã được cấp, thời điểm cấp, mục đích và việc thu hồi.

Theo dõi các dấu hiệu:

- Workflow mới được cấp quyền gọi pipeline hoặc service connection.
- Caller repository hoặc branch không nằm trong allowlist.
- Token có audience, scope hoặc expiry khác baseline.
- Một workload sử dụng role production ngoài lịch hoặc không có approval.
- Downstream run không có parent run ID hoặc trigger record.
- Một service account được nhiều pipeline không liên quan sử dụng.
- Secret inheritance hoặc service connection scope bị mở rộng.
- Token bị dùng từ runner hoặc địa chỉ mạng bất thường.
- Callee gọi tiếp một dịch vụ không nằm trong dependency map.
- Một pipeline có thể deploy dù artifact digest không gắn với lần build đã kiểm tra.

## 15. Ứng phó khi quyền bị kế thừa hoặc ủy quyền sai

Khi phát hiện pipeline con hoặc dịch vụ nhận quyền vượt nhu cầu:

1. **Ngăn hành động tiếp diễn:** tạm dừng workflow/caller hoặc thu hồi quyền gọi downstream có rủi ro.
2. **Xác định danh tính:** tìm caller, callee, service account, App, role, token issuer và các runner đã sử dụng credential.
3. **Xác định phạm vi quyền:** kiểm tra scope, audience, repository, environment, service connection và thời hạn của credential.
4. **Thu hồi credential:** revoke token, disable service connection hoặc xoay vòng secret/key bị ảnh hưởng.
5. **Truy vết hành động:** liên kết parent/child run ID, API audit log, artifact digest và deployment event để xác định tài nguyên đã bị truy cập hoặc thay đổi.
6. **Đánh giá blast radius:** tìm mọi workflow hoặc repository dùng chung principal/secret/runner.
7. **Khôi phục:** tạo danh tính riêng, thu hẹp scope, chạy lại từ nguồn đã xác minh và kiểm tra artifact/deployment.
8. **Cập nhật policy:** sửa hợp đồng caller/callee, allowlist, trust policy, permission ceiling và quy trình review.

Không chỉ thay token mà bỏ qua nguyên nhân. Nếu callee có quyền rộng do service connection ở cấp tổ chức, cần sửa phạm vi cấp quyền. Nếu quyền xuất phát từ runner dùng chung, cần cô lập runner và kiểm tra credential tồn dư. Nếu workflow được gọi có thể nâng quyền do caller không giới hạn input, cần sửa cả caller và callee.

## 16. Lộ trình triển khai

Có thể triển khai theo thứ tự:

1. **Kiểm kê chuỗi gọi:** liệt kê reusable workflow, downstream pipeline, API, registry, scanner, cloud role và service connection.
2. **Lập bản đồ danh tính:** xác định principal ở mỗi hop, owner, issuer, audience, scope, expiry và resource.
3. **Đo quyền thực tế:** kiểm tra token/credential có thể truy cập gì từ bên trong job; tìm ambient authority và secret không cần thiết.
4. **Tách caller/callee:** xác định input allowlist, quyền tối đa caller có thể ủy quyền và điều kiện callee tự xác minh.
5. **Giảm quyền:** thay shared service account bằng workload identity riêng; loại bỏ token forwarding và secret inheritance không cần.
6. **Áp dụng federation:** dùng OIDC/token exchange với trust policy giới hạn repository, workflow, ref, environment và audience.
7. **Tách môi trường:** role staging/production riêng, approval và quyền deploy theo ứng dụng/tài nguyên.
8. **Kiểm toán và diễn tập:** thử caller không được phép, token sai audience, workflow bị sửa, callee yêu cầu scope rộng và credential bị thu hồi.

Đo hiệu quả bằng các câu hỏi: pipeline test có thể đọc secret production không; reusable workflow có thể ghi package khi caller chỉ cần đọc không; downstream pipeline có thể dùng token của caller để deploy không; và có thể truy vết một hành động cloud về đúng workflow/run/approval không?

## 17. Danh sách kiểm tra khi review

- [ ] Đã lập danh sách mọi reusable workflow, downstream pipeline và dịch vụ được gọi.
- [ ] Mỗi hop có caller, callee, owner và danh tính workload rõ ràng.
- [ ] Không truyền token người dùng hoặc bearer token rộng khi chỉ cần dữ liệu.
- [ ] Token có audience, scope, expiry và resource đích cụ thể.
- [ ] Quyền callee không vượt quá permission ceiling của caller và policy.
- [ ] Reusable workflow được pin theo revision bất biến và review như dependency.
- [ ] GITHUB_TOKEN được khai báo quyền tối thiểu ở cấp job.
- [ ] Secret được truyền rõ ràng theo tên; không dùng kế thừa toàn bộ nếu không có lý do.
- [ ] Job không tin cậy không truy cập secret, service connection hoặc runner có quyền cao.
- [ ] Downstream pipeline có allowlist caller/project và kiểm tra input.
- [ ] GitLab job token allowlist/trigger token hoặc Azure service connection/job scope được giới hạn theo nhu cầu.
- [ ] Jenkins credentials được giới hạn theo folder/job và agent phù hợp mức tin cậy.
- [ ] OIDC trust policy ràng buộc issuer, audience, subject, repository, workflow, ref và environment.
- [ ] Role staging và production được tách; production có approval.
- [ ] Callee tự xác minh caller, artifact digest, provenance và điều kiện nghiệp vụ.
- [ ] Mỗi run có parent/child correlation ID và audit record.
- [ ] Credential được thu hồi sau hành động hoặc hết hạn nhanh.
- [ ] Có quy trình xử lý khi phát hiện quyền kế thừa quá rộng hoặc token bị lộ.

## Kết luận

Quyền kế thừa khi gọi pipeline hoặc dịch vụ khác là một ranh giới ủy quyền cần được thiết kế rõ ràng. Caller không nên chuyển toàn bộ quyền hoặc secret của mình cho callee; callee không nên mặc định caller đã có quyền yêu cầu mọi hành động. Mỗi hop cần danh tính riêng, input được giới hạn, audience và scope phù hợp, credential ngắn hạn và policy được kiểm tra tại dịch vụ đích.

Khi quyền giảm dần theo chuỗi, token không bị chuyển tiếp tùy tiện, workload identity được tách theo nhiệm vụ và audit record liên kết được caller với callee, pipeline có thể phối hợp nhiều dịch vụ mà không tạo ra một đường quyền ngầm đến production.
