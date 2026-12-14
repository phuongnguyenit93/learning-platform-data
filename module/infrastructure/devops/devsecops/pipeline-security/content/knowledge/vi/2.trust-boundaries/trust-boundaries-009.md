# Quyền bắc cầu khi một job gọi thành phần có đặc quyền cao hơn

## Mục tiêu và phạm vi

Trong pipeline CI/CD, một job có thể gọi workflow tái sử dụng, action, plugin, runner service, build service, dịch vụ ký artifact hoặc API triển khai. Thành phần được gọi đôi khi có quyền lớn hơn job gọi nó. Khi đó, ranh giới tin cậy không còn nằm ở lệnh gọi trực tiếp: quyền có thể được truyền, kế thừa hoặc sử dụng thay cho caller qua nhiều lớp.

Bài học này phân tích hiện tượng **quyền bắc cầu** trong module **DEVSECOPS_PIPELINE_SECURITY**. Trọng tâm là cách một job ít đặc quyền có thể gián tiếp sử dụng quyền của thành phần có đặc quyền cao hơn, kể cả khi job đó không sở hữu credential hoặc quyền trực tiếp. Đây là một dạng rủi ro quan trọng trong chuỗi cung ứng phần mềm vì nó có thể biến một bước kiểm thử, một action bên thứ ba hoặc một đầu vào không đáng tin cậy thành đường dẫn tới registry, khóa ký hay môi trường production.

Sau khi học, người học có thể:

- Phân biệt quyền trực tiếp của job với quyền hiệu lực mà job có thể sử dụng thông qua thành phần khác.
- Nhận diện các mô hình ủy quyền, kế thừa credential và thành phần đóng vai trò deputy.
- Lập sơ đồ lời gọi và lần theo quyền qua nhiều ranh giới tin cậy.
- Đánh giá rủi ro khi job ít đặc quyền gọi workflow, action, runner hoặc dịch vụ có quyền cao.
- Thiết kế cơ chế ủy quyền có phạm vi, thời hạn, danh tính và mục đích rõ ràng.
- Kiểm chứng bằng thử nghiệm âm, log và bằng chứng audit rằng quyền không bị mở rộng ngoài chính sách.

## 1. Quyền bắc cầu là gì?

### 1.1. Quyền trực tiếp và quyền hiệu lực

Một job có thể chỉ được cấp quyền đọc mã nguồn. Tuy nhiên, job đó có thể gọi một dịch vụ nội bộ có quyền ghi registry. Nếu dịch vụ chấp nhận mọi yêu cầu từ job và thực hiện bằng danh tính của chính dịch vụ, job có thể yêu cầu dịch vụ ghi artifact dù bản thân job không có quyền ghi registry.

Trong tình huống này:

- **Caller:** job gửi yêu cầu.
- **Callee:** workflow, action, service hoặc API nhận và xử lý yêu cầu.
- **Principal:** danh tính mà hệ thống dùng để quyết định quyền.
- **Credential:** token, khóa, chứng thư hoặc thông tin xác thực đại diện cho principal.
- **Capability:** quyền cụ thể để thực hiện một hành động trên một tài nguyên.
- **Quyền trực tiếp:** quyền được cấp cho chính job.
- **Quyền bắc cầu:** khả năng job đạt được hành động thông qua thành phần khác đang có quyền cao hơn.

Quyền bắc cầu không nhất thiết là lỗi. Một job kiểm thử có thể yêu cầu dịch vụ lưu kết quả, hoặc một job build có thể yêu cầu dịch vụ ký xác nhận nguồn gốc. Vấn đề xuất hiện khi thành phần được gọi không giới hạn hành động theo danh tính, mục đích và dữ liệu của caller.

Cần đánh giá **quyền hiệu lực** của job, tức toàn bộ hành động mà job có thể khiến hệ thống thực hiện trực tiếp hoặc gián tiếp. Chỉ kiểm tra bảng quyền của job là chưa đủ.

### 1.2. Mô hình deputy có đặc quyền

Một thành phần có quyền cao có thể trở thành *confused deputy* (thành phần đại diện bị lợi dụng) khi nó sử dụng quyền của mình để phục vụ yêu cầu của caller mà không xác minh caller có được phép thực hiện hành động đó hay không.

Ví dụ:

1. Job kiểm thử chỉ có quyền đọc repository.
2. Job gọi một action nội bộ tên `publish-result`.
3. Action này lấy credential của service account có quyền ghi package.
4. Action nhận tên package và nội dung artifact từ job.
5. Action ghi package theo đúng yêu cầu, không kiểm tra nguồn build hoặc quyền phát hành.
6. Job đã khiến package được ghi bằng quyền của service account.

Job không cần đánh cắp token. Nó chỉ cần điều khiển đầu vào mà deputy chấp nhận.

Mô hình này có thể xảy ra ở nhiều lớp:

- Workflow tái sử dụng được gọi từ workflow khác.
- Action hoặc plugin chạy trong cùng môi trường với job.
- Runner service có quyền truy cập mạng nội bộ hoặc secret.
- Build service nhận lệnh từ job và dùng service account riêng.
- Dịch vụ ký artifact ký dữ liệu do caller cung cấp.
- Deployment controller triển khai theo yêu cầu của pipeline.
- API gateway hoặc broker đổi token của caller lấy credential khác.

### 1.3. Quyền bắc cầu qua nhiều lớp

Quyền có thể truyền qua một chuỗi lời gọi:

```mermaid
flowchart LR
    A["Job kiểm thử<br/>Quyền đọc mã"] -->|"Gọi yêu cầu"| B["Workflow tái sử dụng"]
    B -->|"Dùng service identity"| C["Build / publish service"]
    C -->|"Có quyền ghi"| D["Artifact registry"]
    D -->|"Artifact được chọn"| E["Deployment service"]
    E -->|"Có quyền triển khai"| F["Production"]
```

Trong sơ đồ này, job ban đầu có quyền thấp nhưng có thể tác động đến production nếu các thành phần phía sau tin tưởng đầu vào của nó quá mức. Mỗi mũi tên là một ranh giới cần có quy tắc xác thực và ủy quyền.

Hãy phân biệt ba điều:

1. **Khả năng gọi:** caller có thể kết nối hoặc khởi chạy thành phần.
2. **Khả năng yêu cầu:** caller có thể gửi một loại thao tác hoặc dữ liệu.
3. **Quyền thực hiện:** thành phần được gọi có thể làm gì bằng danh tính của nó.

Cho phép một job gọi dịch vụ không đồng nghĩa cho phép job yêu cầu mọi thao tác mà dịch vụ hỗ trợ.

## 2. Các cơ chế làm quyền lan truyền

### 2.1. Credential kế thừa từ môi trường thực thi

Nhiều thành phần chạy ngay trong tiến trình hoặc môi trường của job. Chúng có thể đọc biến môi trường, tệp credential, socket, workspace hoặc token mà job được cấp.

Ví dụ:

- Action chạy script trong cùng runner và có thể truy cập biến môi trường được đưa vào step.
- Plugin dùng token đã được cấu hình ở cấp job.
- Container build được mount Docker socket hoặc thư mục chứa credential.
- Script con nhận toàn bộ environment của tiến trình cha.
- Công cụ deploy tự tìm credential mặc định trên runner.

Khi đó, việc gọi một action hoặc script bên ngoài có thể làm lộ quyền của job cho mã mà người gọi không kiểm soát đầy đủ.

Cần kiểm tra cả quyền có thể đọc từ môi trường, không chỉ quyền khai báo trực tiếp trong cấu hình step. Đặc biệt, credential của runner hoặc cloud instance metadata có thể tạo ra quyền ngoài dự kiến.

### 2.2. Token được chuyển tiếp hoặc đổi lấy credential khác

Một job có thể gửi token tới dịch vụ trung gian. Dịch vụ đó xác minh token, sau đó đổi lấy token hoặc credential có phạm vi khác.

Mô hình đổi token có thể an toàn khi:

- Token nguồn được xác thực đầy đủ.
- Token đích chỉ đại diện cho đúng danh tính và mục đích được phép.
- Audience và recipient được giới hạn.
- Scope, tài nguyên và thời hạn được thu hẹp.
- Dịch vụ ghi nhận quan hệ giữa principal ban đầu và credential được cấp.

Rủi ro xuất hiện nếu dịch vụ chỉ xác minh token hợp lệ mà không kiểm tra token được cấp có đang đại diện cho đúng caller và đúng hành động hay không. Một token có chữ ký hợp lệ vẫn có thể được sử dụng sai ngữ cảnh.

Không chuyển tiếp token có quyền rộng qua nhiều job. Nếu thành phần sau cần quyền riêng, hãy cấp capability riêng cho thao tác đó và giới hạn thời gian sử dụng.

### 2.3. Service identity và quyền của dịch vụ

Một dịch vụ thường thực hiện thao tác bằng service account của chính nó. Caller có thể không có quyền trực tiếp với tài nguyên, nhưng dịch vụ có quyền.

Điều này phổ biến ở:

- Dịch vụ publish package.
- Dịch vụ tạo image hoặc build container.
- Dịch vụ ký artifact.
- Dịch vụ truy cập secret manager.
- Deployment controller.
- Hệ thống tạo release hoặc cập nhật manifest.

Dịch vụ phải phân biệt **danh tính của chính nó** với **danh tính của caller**. Credential của dịch vụ chỉ chứng minh dịch vụ có quyền truy cập tài nguyên; nó không chứng minh caller được phép yêu cầu mọi hành động mà credential đó hỗ trợ.

Nếu dịch vụ không giữ được ngữ cảnh caller, các lớp audit có thể chỉ ghi service account và mất dấu người hoặc job khởi tạo yêu cầu.

### 2.4. Workflow tái sử dụng và action

Workflow tái sử dụng giúp chuẩn hóa quy trình, nhưng cũng tạo ra ranh giới ủy quyền. Workflow được gọi có thể chạy với quyền token, secret hoặc môi trường do caller cung cấp.

Các điểm cần xem xét:

- Caller được phép gọi workflow nào?
- Workflow có được ghim vào phiên bản bất biến không?
- Quyền token được truyền vào là gì?
- Secrets được truyền rõ từng tên hay kế thừa toàn bộ?
- Workflow có nhận đầu vào do pull request hoặc nhánh không tin cậy kiểm soát không?
- Workflow có tự gọi thành phần có quyền cao hơn không?
- Có kiểm tra nguồn gọi, repository, ref và môi trường trước khi thực hiện hành động nhạy cảm không?

Với action, cần nhớ rằng mã action có thể thực thi trong bối cảnh runner. Nếu job có token ghi hoặc secret, action không đáng tin cậy có thể sử dụng các quyền đó ngay cả khi action không tự khai báo quyền riêng.

Không xem tên action nội bộ hoặc tên workflow là bằng chứng về độ tin cậy. Hãy kiểm tra nguồn mã, phiên bản, quyền runtime, dependency và cách xử lý đầu vào.

### 2.5. Runner, socket và tài nguyên dùng chung

Runner có thể mang quyền lớn hơn job đang chạy, ví dụ quyền truy cập mạng nội bộ, Docker daemon, credential cloud hoặc thư mục dùng chung.

Một job có thể gọi công cụ trên runner để yêu cầu hành động mà bản thân nó không được cấp quyền trực tiếp. Ví dụ, nếu job có thể điều khiển Docker daemon có quyền cao trên host, ranh giới container có thể không bảo vệ được host. Nếu nhiều job khác mức tin cậy dùng chung workspace hoặc cache có thể ghi, job sau có thể nhận dữ liệu do job trước đặt lại.

Các tài nguyên cần kiểm tra:

- Docker socket và container runtime.
- Credential helper và tệp cấu hình cloud.
- Instance metadata hoặc endpoint cấp token.
- Workspace, volume, cache và thư mục tạm.
- Process nền và daemon chạy lâu dài.
- Kết nối mạng nội bộ.
- Tài khoản hệ điều hành và quyền sudo.
- Artifact trung gian và file được job sau sử dụng.

Runner dùng một lần, phân nhóm theo mức tin cậy và hủy sau job giúp giảm khả năng một job để lại quyền hoặc dữ liệu cho job khác.

### 2.6. Dịch vụ ký và build có đặc quyền

Dịch vụ ký có thể giữ khóa mà job không được phép đọc. Đây là cách tốt để bảo vệ khóa, nhưng chỉ khi dịch vụ kiểm soát dữ liệu được ký và danh tính yêu cầu.

Nếu dịch vụ ký chấp nhận mọi digest do caller gửi, job có thể yêu cầu ký artifact không được build trong pipeline đáng tin cậy. Chữ ký khi đó vẫn hợp lệ về mặt mật mã, nhưng không chứng minh artifact có nguồn gốc đáng tin cậy.

Tương tự, build service có thể có quyền đọc nguồn riêng, truy cập cache hoặc ghi registry. Nếu caller điều khiển script, build argument hoặc source reference mà dịch vụ không kiểm tra, dịch vụ có thể trở thành đường thực thi mã hoặc ghi dữ liệu trái phép.

Dịch vụ ký nên xác minh attestation đầu vào, builder identity, repository, commit, workflow và chính sách phát hành. Dịch vụ build nên giới hạn nguồn, lệnh, tài nguyên và đích ghi theo caller đã xác thực.

## 3. Lập mô hình quyền theo chuỗi lời gọi

### 3.1. Vẽ call graph và trust boundary

Bắt đầu từ job khởi tạo và theo từng lời gọi cho tới tài nguyên cuối cùng. Với mỗi thành phần, ghi lại:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Caller | Thành phần nào gửi yêu cầu? |
| Callee | Thành phần nào nhận và thực hiện yêu cầu? |
| Principal | Danh tính nào được xác thực? |
| Credential | Token hoặc khóa nào được sử dụng? |
| Resource | Tài nguyên nào có thể bị đọc hoặc sửa? |
| Action | Hành động cụ thể nào được thực hiện? |
| Scope | Phạm vi repository, package, project hoặc môi trường nào? |
| Input control | Caller kiểm soát những dữ liệu nào? |
| Delegation | Quyền có được chuyển tiếp, đổi hoặc kế thừa không? |
| Lifetime | Quyền tồn tại trong bao lâu và được thu hồi thế nào? |
| Evidence | Log hoặc attestation nào liên kết yêu cầu với kết quả? |

Không dừng ở thành phần đầu tiên được gọi. Nếu workflow A gọi action B, action B gọi API C, và API C dùng service account D, hãy tiếp tục lần theo đến tài nguyên thực sự bị tác động.

### 3.2. Phân tích quyền hiệu lực

Có thể biểu diễn một thao tác như bộ năm:

[
(	ext{principal}, 	ext{action}, 	ext{resource}, 	ext{scope}, 	ext{context})
]

Ví dụ:

[
(	ext{job-verify}, 	ext{publish}, 	ext{package}, 	ext{production}, 	ext{pull-request})
]

Job có thể không có capability `publish` trực tiếp. Nhưng nếu nó có thể gọi dịch vụ publish, và dịch vụ chấp nhận yêu cầu không kiểm tra nguồn build, thao tác trên vẫn nằm trong quyền hiệu lực của job.

Để xác định quyền hiệu lực, lần theo:

1. Quyền trực tiếp của caller.
2. Thành phần caller có thể khởi chạy hoặc gọi.
3. Credential và danh tính mà từng thành phần sử dụng.
4. Dữ liệu caller có thể điều khiển.
5. Điều kiện kiểm tra được áp dụng trước khi thực hiện.
6. Tài nguyên và hành động cuối cùng.
7. Khả năng lặp lại, mở rộng phạm vi hoặc gọi tiếp thành phần khác.

Một thành phần có quyền cao chỉ nên cung cấp một capability hẹp. Nếu API hỗ trợ nhiều hành động, phải kiểm tra từng hành động và từng tài nguyên, không dựa trên việc caller đã xác thực thành công một lần.

### 3.3. Xác định mức tin cậy của đầu vào

Đầu vào của một lời gọi có thể đến từ:

- Người dùng hoặc pull request bên ngoài.
- Commit trong nhánh được bảo vệ.
- Workflow đã được review.
- Artifact có provenance hợp lệ.
- Dịch vụ nội bộ đã xác thực.
- Người phê duyệt hoặc hệ thống phát hành.

Gắn mức tin cậy cho từng nguồn và xác định nguồn nào có thể thay đổi đầu vào. Không để dữ liệu do pull request kiểm soát quyết định trực tiếp:

- Tên role hoặc service account.
- Đích registry hoặc project.
- Tên môi trường triển khai.
- Tệp cấu hình quyền.
- Workflow hoặc action được thực thi.
- Digest hoặc nguồn artifact được ký.
- Tên secret cần đọc.
- Lệnh chạy với quyền cao.

Đầu vào đã qua kiểm tra cú pháp vẫn có thể không được phép về mặt nghiệp vụ. Ví dụ, tên package hợp lệ nhưng thuộc namespace phát hành production mà caller không được quyền ghi.

## 4. Các kịch bản rủi ro điển hình

### 4.1. Job kiểm thử gọi workflow phát hành

**Bối cảnh:** Workflow kiểm thử chạy cho pull request. Để tái sử dụng logic, nó gọi workflow chung có khả năng publish artifact.

**Đường rủi ro:** Caller cung cấp tên artifact hoặc ref do pull request kiểm soát. Workflow chung sử dụng token hoặc secret có quyền ghi registry và không kiểm tra nguồn build. Pull request có thể khiến workflow ghi package không hợp lệ.

**Kiểm soát cần có:**

- Tách workflow kiểm thử và workflow phát hành.
- Workflow kiểm thử chỉ có quyền đọc.
- Workflow phát hành chỉ chạy từ nguồn và nhánh được cho phép.
- Không truyền secret phát hành qua workflow kiểm thử.
- Kiểm tra commit, repository, ref và provenance trước publish.
- Ghim workflow tái sử dụng vào commit bất biến đã review.

### 4.2. Action bên thứ ba sử dụng token của job

**Bối cảnh:** Job cần một action để đóng gói hoặc tải dữ liệu. Action chạy cùng runner với token có quyền ghi.

**Đường rủi ro:** Action hoặc dependency của action bị thay đổi, đọc token trong môi trường, sau đó sử dụng token để sửa repository hoặc package.

**Kiểm soát cần có:**

- Ghim action vào commit SHA đã xác minh.
- Kiểm tra mã nguồn và dependency của action.
- Cấp token quyền đọc ở job không cần ghi.
- Tắt lưu credential sau checkout nếu phù hợp.
- Không đưa secret vào step không cần.
- Tách job cần quyền ghi khỏi job thực thi mã bên ngoài.

### 4.3. Runner service thực hiện thao tác bằng quyền host

**Bối cảnh:** Job chạy trong container nhưng runner có Docker socket hoặc credential trên host.

**Đường rủi ro:** Job điều khiển runtime hoặc đọc tệp trên host, vượt qua giới hạn mà container dự kiến tạo ra. Credential của runner bị sử dụng để truy cập tài nguyên khác.

**Kiểm soát cần có:**

- Không mount socket hoặc credential host vào job không tin cậy.
- Dùng runner tạm thời và phân nhóm theo mức tin cậy.
- Hạn chế quyền hệ điều hành và mạng.
- Không chia sẻ host giữa job không tin cậy và job phát hành.
- Kiểm tra quyền thực tế của runner, không chỉ cấu hình container.

### 4.4. Dịch vụ ký bị lợi dụng như deputy

**Bối cảnh:** Job gửi digest đến dịch vụ ký để tạo chữ ký hoặc attestation.

**Đường rủi ro:** Dịch vụ ký chỉ xác thực danh tính gọi API nhưng không kiểm tra digest có được tạo từ builder và workflow tin cậy hay không. Artifact không được phép vẫn nhận chữ ký hợp lệ.

**Kiểm soát cần có:**

- Dịch vụ ký xác minh nguồn gốc build và chính sách artifact.
- Ràng buộc signer với repository, workflow và môi trường.
- Không cho caller tùy chọn khóa hoặc danh tính signer.
- Ghi lại caller, digest, policy decision và kết quả ký.
- Từ chối yêu cầu thiếu hoặc sai attestation.

### 4.5. Deployment controller tin vào yêu cầu từ pipeline

**Bối cảnh:** Nhiều pipeline gọi cùng một deployment API. API có service account quyền triển khai production.

**Đường rủi ro:** API chỉ kiểm tra token hợp lệ mà không ràng buộc caller với môi trường và artifact. Pipeline thử nghiệm có thể yêu cầu triển khai vào production.

**Kiểm soát cần có:**

- Ràng buộc danh tính caller với repository, workflow và environment.
- Chỉ chấp nhận artifact digest có provenance và gate đạt.
- Yêu cầu phê duyệt môi trường khi chính sách quy định.
- Tách quyền staging và production.
- Ghi audit event và correlation ID cho từng yêu cầu.
- Chặn yêu cầu chọn tùy ý project, cluster hoặc namespace.

### 4.6. Cache hoặc artifact trung gian làm cầu nối quyền

**Bối cảnh:** Job không tin cậy ghi dữ liệu vào cache hoặc artifact mà job đặc quyền sử dụng sau đó.

**Đường rủi ro:** Job sau tin dữ liệu vì nó đến từ pipeline nội bộ, rồi thực thi script, nạp cấu hình hoặc ký artifact dựa trên nội dung đã bị kiểm soát.

**Kiểm soát cần có:**

- Tách namespace cache theo repository, nhánh và mức tin cậy.
- Không để job không tin cậy ghi cache được job phát hành tin cậy sử dụng.
- Xác minh digest và nguồn artifact trước khi tiêu thụ.
- Không thực thi script lấy từ artifact trung gian nếu chưa review.
- Dùng artifact bất biến và metadata nguồn gốc có thể xác minh.

## 5. Thiết kế ủy quyền an toàn

### 5.1. Nguyên tắc cấp quyền tối thiểu

Cấp quyền cho mỗi thành phần theo đúng hành động cần thực hiện. Hạn chế theo nhiều chiều:

- **Principal:** ai hoặc workload nào được phép.
- **Action:** đọc, ghi, ký, publish, deploy hay xóa.
- **Resource:** repository, package, artifact, project hoặc cluster cụ thể.
- **Scope:** namespace, branch, tag, environment hoặc tenant.
- **Context:** nguồn sự kiện, workflow, commit, trạng thái review và kết quả gate.
- **Time:** thời điểm bắt đầu, hết hạn và thu hồi.

Tránh quyền tổng quát như `admin`, `write-all` hoặc quyền truy cập toàn tổ chức nếu chỉ cần ghi một package. Tránh credential có thời hạn dài khi thao tác chỉ diễn ra trong một job.

### 5.2. Ủy quyền tường minh thay vì kế thừa ngầm

Một lời gọi nhạy cảm nên truyền ngữ cảnh ủy quyền có cấu trúc, ví dụ:

- Danh tính caller đã xác thực.
- Mục đích và loại thao tác.
- Tài nguyên đích.
- Digest hoặc định danh dữ liệu đầu vào.
- Repository, commit và workflow nguồn.
- Môi trường đích.
- Thời hạn của yêu cầu.
- Mã tương quan để truy vết.

Callee tự xác minh ngữ cảnh và quyết định có thực hiện không. Không tin các trường caller tự khai nếu chúng không được ràng buộc bằng token, attestation hoặc nguồn dữ liệu đáng tin cậy.

Nếu nền tảng hỗ trợ token trao đổi hoặc token theo workload, dùng token có audience và scope cụ thể. Tránh chuyển tiếp một token gốc có quyền rộng đến nhiều dịch vụ.

### 5.3. Giữ nguyên danh tính caller xuyên suốt

Khi dịch vụ sử dụng service account riêng, vẫn phải giữ thông tin caller để ủy quyền và audit.

Một quyết định có thể cần đồng thời kiểm tra:

- **Service principal:** dịch vụ có quyền kỹ thuật để truy cập tài nguyên.
- **Caller principal:** job hoặc workflow nào yêu cầu hành động.
- **Delegation policy:** caller có được phép sử dụng dịch vụ cho hành động đó không.
- **Resource policy:** tài nguyên có chấp nhận hành động trong ngữ cảnh hiện tại không.

Không nên chỉ ghi service account vào log. Nếu mọi hành động đều hiện lên như cùng một danh tính dịch vụ, điều tra sau sự cố sẽ khó xác định pipeline hoặc người nào đã khởi tạo.

### 5.4. Ràng buộc danh tính OIDC và workload identity

OIDC hoặc workload identity có thể giúp job nhận credential ngắn hạn mà không lưu khóa dài hạn. Tuy nhiên, việc dùng token OIDC không tự động bảo đảm ủy quyền an toàn.

Chính sách tin cậy ở hệ thống đích nên giới hạn các claim liên quan, chẳng hạn:

- Issuer được tin cậy.
- Audience dành riêng cho dịch vụ nhận token.
- Repository hoặc project.
- Workflow hoặc workload identity cụ thể.
- Branch, tag hoặc ref được phép.
- Environment được phê duyệt.
- Thời hạn token và điều kiện phát hành.

Tránh chỉ kiểm tra một claim rộng như tổ chức hoặc repository nếu nhiều workflow trong phạm vi đó có mức tin cậy khác nhau. Khi cần quyền production, ràng buộc cả workflow phát hành và environment, đồng thời yêu cầu bằng chứng phê duyệt theo chính sách.

### 5.5. Tách workflow theo mức tin cậy

Có thể chia pipeline thành các vùng:

| Vùng | Nguồn đầu vào | Quyền phù hợp | Hành động được phép |
|---|---|---|---|
| Kiểm tra pull request | Mã đề xuất, có thể từ fork | Đọc, không có secret phát hành | Lint, test, scan |
| Build nhánh được bảo vệ | Commit đã review | Đọc nguồn, ghi artifact thử nghiệm có giới hạn | Build và tạo metadata |
| Phát hành | Commit và artifact đã được kiểm tra | Quyền publish có phạm vi | Đẩy artifact phát hành |
| Ký artifact | Attestation hợp lệ | Quyền ký được cô lập | Ký digest đã xác minh |
| Triển khai | Artifact digest và phê duyệt | Quyền triển khai theo environment | Deploy đúng artifact |
| Vận hành | Sự kiện runtime và audit | Quyền quan sát hoặc ứng phó được phân quyền | Theo dõi, rollback theo chính sách |

Tách vùng giúp giảm khả năng một job từ pull request đi tới quyền ký hoặc triển khai. Ranh giới phải được thực thi ở token, runner, secret, service account và API đích; chỉ đặt tên workflow khác nhau không tạo ra cô lập.

### 5.6. Kiểm soát đầu vào và chống confused deputy

Callee có đặc quyền phải kiểm tra dữ liệu caller gửi trước khi dùng quyền của nó. Tùy thao tác, cần:

- Xác thực định dạng và giới hạn kích thước.
- Ánh xạ giá trị đầu vào sang danh sách tài nguyên cho phép.
- Không nhận tên role, khóa hoặc service account tùy ý từ caller.
- Không thực thi script, expression hoặc template do caller không tin cậy cung cấp.
- Kiểm tra digest thay vì tin tag hoặc tên file.
- Xác minh provenance và signer trước khi ký hoặc triển khai.
- Ràng buộc thao tác với caller, repository, workflow và môi trường.
- Từ chối yêu cầu không đủ ngữ cảnh hoặc có claim mâu thuẫn.

Không để caller chọn một tài nguyên bất kỳ rồi yêu cầu deputy thực hiện thao tác bằng quyền rộng của deputy. Nếu dịch vụ cần hỗ trợ nhiều tài nguyên, hãy áp dụng policy engine hoặc allowlist theo danh tính và mục đích.

## 6. Ví dụ: workflow tái sử dụng có quyền giới hạn

Ví dụ dưới đây minh họa một workflow kiểm thử gọi workflow dùng chung với quyền đọc. Cú pháp cụ thể phụ thuộc nền tảng CI; commit SHA là placeholder cần được thay bằng phiên bản đã xác minh.

```yaml
name: verify-change

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    uses: acme/ci-policy/.github/workflows/verify.yml@<VERIFIED_FULL_COMMIT_SHA>
    permissions:
      contents: read
    with:
      artifact_mode: validation-only
```

Các điểm cần đánh giá:

- Workflow được gọi có nguồn và phiên bản đã review.
- Caller chỉ cấp quyền đọc.
- Không dùng cơ chế kế thừa toàn bộ secret cho workflow kiểm thử.
- Workflow được gọi không có đường gọi gián tiếp tới publish hoặc deploy.
- Đầu vào `artifact_mode` chỉ chọn hành vi được phép và không thể đổi thành quyền phát hành.
- Runner của job kiểm thử không có credential host hoặc quyền mạng nội bộ không cần thiết.

Nếu cần workflow phát hành, hãy tạo đường chạy riêng với điều kiện nguồn, phê duyệt và quyền rõ ràng. Quyền phát hành cần được cấp tại đúng job và giới hạn bởi policy ở hệ thống đích. Không nâng quyền của workflow kiểm thử chỉ để tái sử dụng một workflow phát hành tổng quát.

### 6.1. Ví dụ hợp đồng API của dịch vụ có đặc quyền

Giả sử dịch vụ publish có endpoint nhận yêu cầu như sau:

```json
{
  "operation": "publish",
  "repository": "team/service",
  "commit": "abc123...",
  "artifact_digest": "sha256:...",
  "environment": "release"
}
```

Các trường này chỉ là dữ liệu yêu cầu. Dịch vụ không được coi chúng là sự thật chỉ vì request đã xác thực. Trước khi publish, dịch vụ cần xác minh:

1. Token caller có audience dành cho dịch vụ và chưa hết hạn.
2. Caller thuộc repository và workflow được phép phát hành.
3. Commit tương ứng với nhánh hoặc tag được bảo vệ.
4. Artifact digest khớp với attestation do builder được tin cậy tạo.
5. Kết quả security gate đáp ứng chính sách.
6. Environment và phê duyệt hợp lệ.
7. Caller chỉ yêu cầu hành động nằm trong scope được cấp.

Nếu bất kỳ kiểm tra bắt buộc nào thất bại, dịch vụ phải từ chối yêu cầu và ghi lại lý do có thể kiểm toán. Dịch vụ không nên lấy một tên repository tùy ý rồi dùng service account của mình để ghi vào đó.

## 7. Kiểm chứng quyền bắc cầu

### 7.1. Ma trận kiểm tra

| Rủi ro | Thử nghiệm | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| Job đọc có thể gọi publish service | Gửi yêu cầu publish từ job kiểm thử | Bị từ chối do thiếu quyền hoặc provenance | Audit decision và mã từ chối |
| Caller giả mạo repository | Thay claim hoặc trường repository trong request | Token hoặc policy không khớp, yêu cầu bị từ chối | Claim đã xác minh và policy result |
| Action đọc được secret ngoài phạm vi | Chạy action thử trong job không có secret | Không có credential nhạy cảm để đọc | Cấu hình quyền và log thử nghiệm |
| Workflow tái sử dụng kế thừa quyền quá rộng | Gọi workflow từ nhánh không tin cậy | Không nhận quyền hoặc secret phát hành | Quyền hiệu lực của job |
| Dịch vụ ký chấp nhận artifact không tin cậy | Gửi digest không có attestation hợp lệ | Dịch vụ từ chối ký | Log xác minh provenance |
| Runner để lại credential cho job sau | Chạy job kiểm tra dấu vết sau job không tin cậy | Không tìm thấy credential hoặc dữ liệu cũ | Kết quả kiểm tra runner |
| Deployment API chấp nhận yêu cầu từ workflow sai | Gửi yêu cầu từ workflow thử nghiệm tới production | Bị chặn theo caller/environment policy | Audit event và policy decision |

Thực hiện các thử nghiệm này trong môi trường staging hoặc sandbox, với tài nguyên giả và credential giới hạn. Không thử khai thác trên production hoặc sử dụng secret thật để chứng minh đường rò rỉ.

### 7.2. Kiểm tra cả đường thành công và đường bị từ chối

Một chính sách chỉ được kiểm chứng khi xác nhận cả hai phía:

- Caller hợp lệ, đúng nguồn, đúng scope và có bằng chứng cần thiết được phép thực hiện thao tác.
- Caller không hợp lệ, sai nguồn hoặc yêu cầu vượt scope bị từ chối.
- Thay đổi một claim quan trọng làm quyết định thay đổi đúng như chính sách.
- Token hết hạn hoặc bị thu hồi không thể tiếp tục sử dụng.
- Artifact thay đổi digest sau khi ký bị từ chối.
- Workflow bị thay đổi khỏi phiên bản tin cậy không thể sử dụng quyền phát hành.
- Caller không thể đổi resource hoặc environment bằng cách sửa trường đầu vào.

Không chỉ kiểm tra HTTP status. Xác minh hành động thực tế có xảy ra hay không, dữ liệu nào đã được ghi, credential nào được dùng và log có đủ ngữ cảnh không.

### 7.3. Kiểm tra quyền thực tế và quyền kế thừa

Đối chiếu ba nguồn:

1. **Cấu hình:** quyền khai báo tại workflow, job, runner, service account và policy đích.
2. **Runtime:** token claim, environment, mount, network route và danh tính mà tiến trình thực sự nhận.
3. **Kết quả:** thao tác nào được phép, bị từ chối và được ghi audit.

Sự khác biệt giữa cấu hình và runtime có thể đến từ quyền kế thừa ở cấp tổ chức, mặc định nền tảng, role binding của cloud, runner image hoặc credential helper. Hãy kiểm tra các nguồn này khi quyền hiệu lực lớn hơn dự kiến.

## 8. Audit và ứng phó khi quyền bị lạm dụng

### 8.1. Dữ liệu audit cần lưu

Với mỗi hành động nhạy cảm, ghi nhận tối thiểu:

- Caller principal và nguồn xác thực.
- Callee/service principal.
- Workflow, repository, commit và lần chạy CI.
- Credential hoặc token identifier; không ghi giá trị bí mật.
- Action, resource và scope được yêu cầu.
- Environment và điều kiện phê duyệt.
- Digest artifact và provenance liên quan.
- Policy decision, lý do cho phép hoặc từ chối.
- Thời điểm, correlation ID và kết quả thao tác.

Nếu dịch vụ gọi tiếp một dịch vụ khác, truyền correlation ID và ngữ cảnh caller đã xác minh để có thể nối các sự kiện. Không dựa vào tên hiển thị do caller tự gửi làm bằng chứng danh tính.

### 8.2. Dấu hiệu cần điều tra

- Job kiểm thử gọi endpoint publish hoặc deploy.
- Một service account thực hiện hành động từ workflow hoặc repository lạ.
- Token được dùng với audience, scope hoặc thời gian bất thường.
- Dịch vụ ký nhận digest không có provenance.
- Deployment API nhận yêu cầu không gắn với phê duyệt.
- Runner truy cập mạng hoặc tài nguyên ngoài phạm vi job.
- Action hoặc workflow được nâng phiên bản mà không có review.
- Một job tạo artifact trong namespace phát hành dù không thuộc luồng release.

Các dấu hiệu này cần được đối chiếu với lịch phát hành, thay đổi cấu hình và quyền đã cấp. Một lần gọi dịch vụ hợp lệ về mặt kỹ thuật vẫn có thể vi phạm chính sách nếu caller không được phép yêu cầu hành động đó.

### 8.3. Quy trình xử lý

Khi nghi ngờ quyền bắc cầu bị lạm dụng:

1. Dừng hoặc cô lập workflow và runner liên quan nếu cần để ngăn hành động tiếp diễn.
2. Thu hồi token, session và credential có thể đã bị sử dụng sai.
3. Tạm khóa endpoint hoặc capability bị lợi dụng theo quy trình ứng phó.
4. Xác định các hành động đã được deputy thực hiện và tài nguyên bị ảnh hưởng.
5. Truy vết từ service principal về caller, workflow, commit và artifact.
6. Xác minh artifact, chữ ký và deployment liên quan; rollback theo chính sách khi cần.
7. Sửa policy, scope hoặc kiểm tra đầu vào đã thiếu.
8. Chạy lại các thử nghiệm âm để xác nhận đường tấn công đã bị chặn.
9. Lưu bằng chứng, nguyên nhân gốc và quyết định khôi phục.

Xóa hoặc thay đổi log có thể làm mất dấu vết. Bảo toàn audit trước khi thực hiện thao tác làm sạch nếu quy trình ứng phó cho phép.

## 9. Sai lầm thường gặp

**Chỉ xem quyền của caller.** Job có thể không có quyền ghi nhưng gọi được một dịch vụ có quyền ghi. Hãy đánh giá toàn bộ call graph và quyền hiệu lực.

**Tin rằng xác thực đồng nghĩa với ủy quyền.** Token hợp lệ chỉ chứng minh danh tính hoặc nguồn phát hành token. Nó không tự cấp quyền cho mọi hành động hoặc tài nguyên.

**Cho phép kế thừa toàn bộ secret.** Truyền tất cả secret cho workflow tái sử dụng làm tăng phạm vi ảnh hưởng khi workflow hoặc dependency bị xâm phạm. Chỉ truyền secret cần thiết, đúng job và đúng môi trường.

**Coi action là mã tin cậy vì được gọi từ repository nội bộ.** Action chạy trong runner có thể tiếp cận quyền runtime của job. Cần kiểm tra nguồn, phiên bản và quyền mà nó nhìn thấy.

**Tin vào trường đầu vào tự khai.** Repository, commit, environment hoặc digest trong request không phải bằng chứng nếu không được ràng buộc với danh tính và attestation đã xác minh.

**Chỉ ghi service account vào audit.** Điều này che khuất caller thực tế. Giữ danh tính caller và quan hệ ủy quyền xuyên suốt chuỗi lời gọi.

**Cho dịch vụ ký ký bất kỳ digest nào.** Chữ ký hợp lệ không bảo đảm artifact đến từ build đáng tin cậy. Dịch vụ ký phải kiểm tra provenance và policy.

**Dùng chung runner giữa các mức tin cậy.** Job ít đặc quyền có thể để lại dữ liệu hoặc tác động đến môi trường của job có quyền cao hơn. Cô lập runner và tài nguyên dùng chung.

## 10. Danh sách tự kiểm tra

Trước khi cho một job gọi thành phần có đặc quyền cao hơn, hãy xác nhận:

- [ ] Đã xác định caller, callee, principal và service identity.
- [ ] Đã lập call graph tới tài nguyên cuối cùng bị tác động.
- [ ] Đã tính quyền hiệu lực, gồm credential kế thừa và quyền của dịch vụ trung gian.
- [ ] Đã phân loại mức tin cậy của mọi đầu vào do caller kiểm soát.
- [ ] Callee kiểm tra caller và từng hành động, không chỉ xác thực token.
- [ ] Scope giới hạn theo action, resource, repository, environment và thời hạn.
- [ ] Token có audience phù hợp và không bị chuyển tiếp rộng.
- [ ] Secret được truyền tường minh, tối thiểu và đúng job.
- [ ] Action, workflow và dependency được ghim vào phiên bản đã xác minh.
- [ ] Runner không để job ít tin cậy tiếp cận credential hoặc tài nguyên của job đặc quyền.
- [ ] Dịch vụ ký xác minh provenance trước khi ký.
- [ ] Deployment API xác minh caller, artifact digest và phê duyệt.
- [ ] Audit lưu cả caller và service principal cùng quyết định policy.
- [ ] Đã thử yêu cầu hợp lệ và các trường hợp vượt quyền phải bị từ chối.
- [ ] Có quy trình thu hồi credential, cô lập runner và truy vết hành động khi xảy ra sự cố.

## Kết luận

Quyền của một job không chỉ được quyết định bởi token gắn trực tiếp với job đó. Khi job gọi workflow, action, runner hoặc dịch vụ có đặc quyền cao hơn, nó có thể sử dụng quyền thông qua thành phần trung gian. Vì vậy, bảo vệ ranh giới tin cậy cần theo dõi danh tính caller, danh tính dịch vụ, dữ liệu đầu vào, phạm vi ủy quyền và hành động cuối cùng trên tài nguyên. Mỗi deputy phải tự kiểm tra quyền của caller trước khi dùng credential của mình; mỗi lần chuyển tiếp quyền cần có scope và thời hạn rõ ràng; mỗi quyết định nhạy cảm cần để lại bằng chứng có thể truy vết. Kiểm soát được các điều kiện này giúp pipeline duy trì đặc quyền tối thiểu xuyên suốt chuỗi lời gọi, từ job kiểm thử đến build, ký artifact và triển khai.

