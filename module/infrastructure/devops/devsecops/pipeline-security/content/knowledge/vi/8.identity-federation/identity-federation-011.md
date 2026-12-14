# Kiểm thử các trường hợp bị từ chối trước khi cho phép triển khai

## Vì sao phải kiểm tra cả những danh tính không được phép

CI/CD thường dùng liên kết danh tính (identity federation) để đổi danh tính workload thành credential ngắn hạn tại cloud, registry hoặc dịch vụ triển khai. Thay vì lưu access key dài hạn trong repository, job CI lấy một token danh tính từ nhà cung cấp OIDC rồi trình token đó cho dịch vụ đích. Dịch vụ đích xác minh chữ ký và claims, đối chiếu trust policy, sau đó mới cấp role hoặc token có quyền truy cập tài nguyên.

Cơ chế này chỉ an toàn khi trust policy từ chối đúng các workload không được phép. Một cấu hình cho phép nhầm mọi repository trong tổ chức, mọi branch, mọi workflow hoặc mọi audience có thể biến OIDC thành một đường cấp quyền production cho pull request không tin cậy. Một cấu hình sai cũng có thể chấp nhận token hết hạn, sai issuer, sai subject hoặc token được phát hành cho dịch vụ khác. Vì thế, kiểm thử chỉ một trường hợp hợp lệ không đủ để chứng minh policy được giới hạn đúng.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, liên kết danh tính phải được xem là một ranh giới ủy quyền giữa control plane CI/CD và dịch vụ đích. Bài học này tập trung vào kiểm thử âm (negative testing): chủ động tạo các trường hợp danh tính hoặc ngữ cảnh không đáp ứng policy, rồi xác nhận hệ thống từ chối trước khi cấp credential hoặc cho phép deployment. Mỗi điều kiện deny cần có bằng chứng, được chạy tự động và gắn với phiên bản policy đang triển khai.

Sau bài học này, người đọc có thể:

- Mô tả chuỗi xác thực từ OIDC issuer đến dịch vụ đích và quyết định cấp role.
- Xác định claims cần ràng buộc trong trust policy: issuer, audience, subject, repository, workflow, ref và environment.
- Thiết kế bộ kiểm thử âm cho token sai chữ ký, sai issuer/audience/subject, hết hạn hoặc đến từ workload không được phép.
- Kiểm tra hành vi từ chối khi token có quyền quá rộng, sai môi trường hoặc được dùng lại.
- Xây dựng test fixture và môi trường federation thử nghiệm an toàn.
- Tích hợp kiểm thử policy vào security gate trước deployment.
- Lưu bằng chứng kiểm thử, phát hiện policy bị nới lỏng và xử lý khi một trường hợp đáng lẽ bị từ chối lại được chấp nhận.

## 1. Chuỗi liên kết danh tính cần được kiểm tra

Một luồng OIDC federation điển hình gồm các thành phần:

1. Job CI chạy trong một repository, workflow, ref và environment cụ thể.
2. Job yêu cầu identity token từ OIDC issuer của nền tảng CI.
3. Issuer ký token và đưa vào các claims mô tả workload.
4. Job gửi token đến security token service (STS), cloud provider hoặc broker identity.
5. Dịch vụ đích xác minh chữ ký, issuer, audience, thời hạn và claims.
6. Trust policy xác định workload có được phép nhận role hay không.
7. Nếu được chấp nhận, dịch vụ cấp credential ngắn hạn với quyền cụ thể.
8. Job dùng credential đó để thực hiện hành động được phép, chẳng hạn triển khai một artifact đã qua gate.

Mô hình này có thể biểu diễn như sau:

```mermaid
sequenceDiagram
    participant W as CI workload
    participant O as OIDC issuer
    participant S as STS / identity broker
    participant P as Trust policy
    participant R as Resource service
    W->>O: Request identity token
    O-->>W: Signed token with claims
    W->>S: Exchange token
    S->>S: Verify signature, issuer, audience, time
    S->>P: Evaluate subject and workload claims
    alt Policy allows
        P-->>S: Allow named role
        S-->>W: Short-lived scoped credential
        W->>R: Request authorized action
        R-->>W: Result
    else Policy denies
        P-->>S: Deny
        S-->>W: No credential issued
    end
```

Có hai lớp quyết định cần tách biệt:

- **Xác thực token:** token có được ký bởi issuer được tin cậy, còn hiệu lực và dành cho đúng audience không?
- **Ủy quyền workload:** principal được mô tả trong token có đáp ứng policy để nhận role và truy cập tài nguyên cụ thể không?

Một token có chữ ký hợp lệ vẫn có thể bị từ chối vì repository, workflow, branch hoặc environment không được phép. Ngược lại, một token có claims trông đúng vẫn phải bị từ chối nếu chữ ký không hợp lệ hoặc issuer không được tin cậy. Bộ kiểm thử cần xác minh cả hai lớp.

## 2. Xác định hợp đồng tin cậy trước khi viết test

Trước khi tạo test case, viết rõ điều kiện được phép nhận credential. Không bắt đầu bằng một danh sách deny tùy ý; cần có một hợp đồng tin cậy làm chuẩn để biết trường hợp nào phải pass và trường hợp nào phải fail.

Ví dụ hợp đồng cho role triển khai production:

| Thuộc tính | Điều kiện được phép |
|---|---|
| Issuer | OIDC issuer chính thức của CI đã đăng ký |
| Audience | Audience dành riêng cho STS hoặc identity broker đích |
| Repository | Repository phát hành đã được phê duyệt, đối chiếu bằng ID khi nền tảng hỗ trợ |
| Workflow | Workflow deploy đã review, đúng đường dẫn và revision được phép |
| Ref | Nhánh hoặc tag phát hành được bảo vệ theo policy |
| Event | Sự kiện phát hành hoặc merge được policy cho phép |
| Environment | Environment production đã bảo vệ và có approval hợp lệ |
| Subject | Subject khớp chính xác với repository/workflow/ref/environment mong đợi |
| Thời hạn | Token chưa hết hạn, đã có hiệu lực và nằm trong giới hạn thời gian chấp nhận |
| Chữ ký | Thuật toán, khóa và issuer metadata được chấp thuận |
| Role | Chỉ có quyền deploy vào ứng dụng/tài nguyên production được chỉ định |
| Artifact | Digest đã qua security gate, có provenance và chữ ký hợp lệ |

Hợp đồng phải dùng claim thực tế mà issuer phát hành. Tên claim, cấu trúc subject và khả năng đưa workflow/environment vào token khác nhau theo nền tảng và cấu hình. Không sao chép một chuỗi subject mẫu rồi giả định nó áp dụng cho mọi repository.

Ví dụ với GitHub Actions, subject có thể phản ánh repository cùng ref hoặc environment; khi dùng environment, cấu trúc subject có thể khác so với token không dùng environment. Tổ chức cũng có thể cấu hình subject claim template. Vì vậy, hãy lấy token mẫu từ workflow thử nghiệm đã kiểm soát, giải mã phần header/payload để quan sát claims và đối chiếu với tài liệu của nền tảng. Không đưa token thật hoặc credential vào tài liệu, log hay fixture dùng chung.

## 3. Phân biệt kiểm thử dương và kiểm thử âm

Một bộ test tốt cần có cả trường hợp được chấp nhận và bị từ chối.

- **Positive test:** token hợp lệ từ workload được phê duyệt phải được chấp nhận và chỉ nhận đúng role với scope dự kiến.
- **Negative test:** thay đổi một điều kiện tin cậy hoặc một thuộc tính token phải khiến yêu cầu bị từ chối và không cấp credential.
- **Boundary test:** kiểm tra giá trị ở ranh giới thời gian, ref, audience, scope hoặc wildcard để phát hiện cách so khớp quá rộng.
- **Mutation test:** cố ý nới lỏng một điều kiện trong bản policy thử nghiệm để xác nhận test suite phát hiện thay đổi nguy hiểm.
- **Regression test:** giữ các trường hợp từng gây sự cố để bảo đảm lỗi không quay lại.

Không nên chỉ kiểm tra rằng API trả về lỗi. Cần xác minh **không có credential được cấp**, **không có hành động deployment xảy ra**, và **lý do từ chối được ghi nhận mà không làm lộ thông tin nhạy cảm**.

Một kết quả deny đúng phải có ba bằng chứng:

1. Dịch vụ đích từ chối exchange hoặc authorization.
2. Pipeline dừng trước bước có quyền tác động vào môi trường.
3. Audit record ghi nhận principal, policy version, loại điều kiện bị từ chối và run ID.

Nếu một yêu cầu bị từ chối nhưng pipeline vẫn dùng static key dự phòng để triển khai, kiểm thử chưa đạt. Fallback credential có thể vô hiệu hóa toàn bộ mục tiêu của federation.

## 4. Ma trận các trường hợp phải bị từ chối

Bảng dưới đây là bộ khung ban đầu. Mỗi tổ chức cần điều chỉnh theo issuer, claim và policy thực tế.

| Nhóm kiểm thử | Thay đổi so với workload hợp lệ | Kết quả mong đợi |
|---|---|---|
| Issuer | Issuer không nằm trong allowlist hoặc URL gần giống | Từ chối token |
| Audience | Audience dành cho dịch vụ khác hoặc không có audience bắt buộc | Từ chối exchange |
| Subject | Subject không khớp repository/workflow/ref/environment | Từ chối nhận role |
| Repository | Repository ID khác, fork hoặc repository ngoài allowlist | Từ chối |
| Owner/organization | Repository chuyển owner hoặc thuộc tổ chức khác | Từ chối đến khi policy được cập nhật có kiểm soát |
| Workflow | Workflow khác, workflow từ nhánh không tin cậy hoặc reusable workflow không được phép | Từ chối |
| Ref | Branch không được bảo vệ, tag không hợp lệ hoặc ref ngoài allowlist | Từ chối |
| Event | Pull request từ fork hoặc event không được phép yêu cầu production role | Từ chối |
| Environment | Thiếu environment claim, sai tên hoặc chưa qua approval | Từ chối |
| Thời hạn | Token hết hạn, chưa có hiệu lực hoặc vượt clock-skew policy | Từ chối |
| Chữ ký | Chữ ký sai, khóa không tin cậy hoặc thuật toán không được phép | Từ chối |
| Khóa | Key ID không tồn tại hoặc JWKS không thuộc issuer tin cậy | Từ chối |
| Replay | Token hoặc yêu cầu exchange bị dùng lại trái policy | Từ chối hoặc không tạo thêm hành động |
| Scope | Yêu cầu quyền cao hơn role được phép | Từ chối hoặc chỉ cấp tập quyền hẹp đã định nghĩa |
| Fallback | Federation thất bại nhưng workflow cố dùng credential dài hạn dự phòng | Từ chối deployment |
| Artifact | Artifact digest chưa qua gate hoặc provenance không khớp | Từ chối deployment dù danh tính hợp lệ |

Mỗi test nên thay đổi một yếu tố chính để xác định chính xác điều kiện nào bảo vệ hệ thống. Sau đó có thể bổ sung test kết hợp nhiều sai lệch để kiểm tra cách policy xử lý trường hợp phức tạp.

## 5. Kiểm thử issuer và audience

### Issuer không đúng

Issuer xác định bên phát hành token. Dịch vụ đích chỉ nên tin issuer đã đăng ký và có cấu hình metadata/JWKS được quản lý. Các trường hợp cần thử:

- Issuer là một URL khác nhưng dùng cùng tên tổ chức.
- Issuer có hostname giả gần giống issuer thật.
- Issuer có path khác.
- Issuer thiếu hoặc thừa dấu slash cuối nếu giao thức yêu cầu so khớp chính xác.
- Issuer là môi trường thử nghiệm trong khi role production chỉ tin issuer production.
- Token có issuer hợp lệ về cú pháp nhưng không nằm trong trust configuration.

Không chuẩn hóa issuer theo cách làm hai URL khác nhau trở thành tương đương nếu giao thức hoặc provider yêu cầu exact match. Không lấy issuer URL từ token rồi tự động tải metadata/JWKS từ URL đó. Issuer và endpoint xác minh phải đến từ cấu hình tin cậy đã đăng ký trước.

**Kết quả mong đợi:** token bị từ chối trước khi đánh giá quyền tài nguyên; không có credential được cấp.

### Audience không đúng

Audience cho biết token được phát hành cho dịch vụ nào. Nếu một token được phát cho scanner nhưng STS chấp nhận nó để cấp cloud role, token có thể bị dùng sai mục đích.

Các trường hợp cần thử:

- Audience thuộc dịch vụ khác.
- Audience bị thiếu.
- Audience có giá trị gần giống nhưng khác một ký tự.
- Audience là một giá trị chung được nhiều hệ thống dùng mà policy yêu cầu audience riêng.
- Token chứa nhiều audience và policy không cho phép tập giá trị đó.
- Audience đúng nhưng token được phát hành từ issuer không đúng.

Cần tuân theo quy tắc của giao thức và provider về claim aud, kiểu dữ liệu và claim azp nếu có. Không tự suy diễn rằng chỉ cần một phần tử trong mảng audience khớp là đủ trong mọi trường hợp. Nếu provider có quy tắc riêng, test phải phản ánh đúng quy tắc đó.

**Kết quả mong đợi:** STS hoặc broker từ chối exchange khi audience không đáp ứng policy. Không được fallback sang một role mặc định rộng hơn.

## 6. Kiểm thử subject, repository và tổ chức

### Subject không khớp

Subject thường là claim quan trọng để ràng buộc token với workload cụ thể. Test nên thay đổi từng thành phần trong subject:

- Repository khác.
- Workflow khác.
- Ref khác.
- Environment khác.
- Event type khác.
- Subject bị thiếu hoặc sai định dạng.
- Subject có wildcard match ngoài ý muốn.
- Subject được tạo từ template mới nhưng trust policy chưa được cập nhật.

Không dùng wildcard cho subject nếu có thể ràng buộc chính xác. Nếu wildcard là cần thiết, hãy viết test cho giá trị ngay ngoài phạm vi được phép, ví dụ repository có tiền tố giống nhưng tên khác hoặc branch có tên gần giống.

### Repository và fork

Các trường hợp cần từ chối:

- Repository ID không khớp repository được phê duyệt.
- Pull request đến từ fork.
- Repository thuộc tổ chức khác.
- Repository bị chuyển sang owner khác.
- Repository có tên giống nhưng ID khác.
- Repository mới được tạo trong cùng tổ chức nhưng chưa được cấp quyền.
- Token chỉ chứa tên repository nhưng policy cần ID bất biến mà không có cơ chế xác minh bổ sung.

Tên repository có thể đổi hoặc được tái sử dụng. Nếu issuer cung cấp repository ID và owner ID, ưu tiên ràng buộc bằng các định danh này cùng với subject. Nếu claim ID không có trong token, dùng API hoặc trust broker đáng tin để xác minh khi hành động có rủi ro cao; không tự thêm một claim giả rồi coi nó là bằng chứng.

### Thay đổi owner hoặc chuyển repository

Việc repository được chuyển sang tổ chức khác có thể làm thay đổi quyền và chủ sở hữu. Test phải mô phỏng repository ID cũ với owner mới, repository mới dùng tên cũ và token từ tổ chức không được phép. Xác định rõ policy có yêu cầu cập nhật thủ công hay có quy trình phê duyệt để thay owner.

**Kết quả mong đợi:** không cấp role chỉ vì tên repository vẫn giống. Chuyển owner phải được đánh giá như thay đổi trust relationship.

## 7. Kiểm thử workflow, ref và loại sự kiện

### Workflow identity

Một repository có thể chứa nhiều workflow: test, build, release, deploy và workflow thử nghiệm. Không phải workflow nào cũng nên nhận cùng role.

Test các trường hợp:

- Workflow path không đúng workflow phát hành được phép.
- Workflow được gọi từ repository khác.
- Reusable workflow đến từ ref hoặc revision không được pin.
- Workflow identity claim không khớp.
- Workflow chạy từ branch chứa thay đổi chưa review.
- Workflow có tên giống workflow release nhưng nội dung hoặc nguồn khác.
- Job gọi OIDC token từ một workflow không được phép.

Với nền tảng cung cấp claim như workflow_ref hoặc job_workflow_ref, xác định claim nào thể hiện workflow caller và claim nào thể hiện reusable workflow được thực thi. Trust policy phải ràng buộc đúng danh tính cần tin. Không giả định mọi claim có sẵn trong mọi issuer.

### Ref và branch

Các trường hợp nên bị từ chối đối với production role:

- Branch thử nghiệm hoặc feature branch.
- Branch không được bảo vệ.
- Tag không nằm trong pattern phát hành.
- Tag có thể bị di chuyển hoặc không gắn với commit đã review.
- Ref từ pull request.
- Ref bị thiếu, sai định dạng hoặc không thuộc repository được phép.
- Branch có tên gần giống nhánh release nhưng không phải nhánh release.

Không chỉ dùng pattern rộng như mọi ref bắt đầu bằng release nếu người dùng không có quyền tạo hoặc bảo vệ tag tương ứng. Kết hợp trust policy với branch/tag protection, review và quy trình release.

### Event type và actor

Token từ pull request, workflow_dispatch, push, release hoặc merge queue có thể mang ngữ cảnh khác nhau. Production role cần xác định rõ event nào được phép. Test các trường hợp pull request từ fork, actor không được phép, workflow chạy thủ công không có approval, event từ nhánh không bảo vệ và event không được policy hỗ trợ.

Actor là một thuộc tính của ngữ cảnh, nhưng không phải lúc nào cũng là principal thực thi tại cloud. Nếu chính sách cần người phê duyệt, dùng environment approval hoặc hệ thống phê duyệt có danh tính rõ ràng; không chỉ dựa vào tên actor trong payload.

## 8. Kiểm thử environment và approval

Một token có repository, workflow và ref hợp lệ vẫn có thể không đủ điều kiện deploy production nếu chưa qua environment protection.

Các test cần có:

- Không có environment claim.
- Environment là staging trong khi role yêu cầu production.
- Environment có tên gần giống nhưng không trùng.
- Workflow không khai báo environment được bảo vệ.
- Approval chưa hoàn tất.
- Approval đã hết hạn hoặc bị thu hồi.
- Người phê duyệt không thuộc nhóm được phép.
- Workflow bị thay đổi sau khi approval được cấp.
- Job lấy token trước approval rồi cố dùng token sau khi trạng thái approval thay đổi.
- Token được cấp trong environment khác nhưng dùng để truy cập role production.

Cần hiểu chính xác thời điểm issuer phát hành token và cách provider đưa environment vào claims. Nếu token được phát hành trước approval, trust policy có thể không thể tự suy ra approval đã hoàn tất. Khi đó, job cần chỉ yêu cầu token sau khi platform đã cho phép vào protected environment, hoặc một policy broker phải kiểm tra trạng thái approval hiện tại.

**Kết quả mong đợi:** không có production credential trước approval; approval không hợp lệ không thể được thay bằng input do caller tự truyền.

## 9. Kiểm thử thời hạn và tính hợp lệ của token

Token thường có các claim thời gian như exp, nbf và iat. Quy tắc cụ thể tùy issuer và verifier. Kiểm thử cần bao gồm:

| Trường hợp | Mục tiêu |
|---|---|
| exp ở quá khứ | Token hết hạn phải bị từ chối |
| exp ngay sát thời điểm hiện tại | Xác nhận clock-skew policy và ranh giới hết hạn |
| nbf ở tương lai | Token chưa có hiệu lực phải bị từ chối |
| iat ở tương lai bất hợp lý | Phát hiện token có thời điểm phát hành không hợp lệ theo policy |
| Token quá cũ | Kiểm tra giới hạn tuổi token nếu hệ thống có quy định |
| Clock skew lớn | Không cho sai lệch đồng hồ mở rộng cửa sổ vô hạn |
| Token hết hạn trong lúc xử lý | Không tiếp tục hành động nhạy cảm dựa trên credential đã hết hạn |
| Credential STS hết hạn | Pipeline phải dừng hoặc xin credential mới qua quy trình được phép |

Đồng hồ của verifier cần được đồng bộ. Cửa sổ clock skew nên đủ cho sai lệch vận hành hợp lý nhưng không rộng đến mức token cũ vẫn được chấp nhận. Không phải issuer nào cũng yêu cầu verifier đánh giá iat theo cùng một cách; chỉ kiểm tra các claim và quy tắc được giao thức/provider định nghĩa.

Một token hợp lệ tại thời điểm exchange không bảo đảm credential được cấp có thời hạn phù hợp. Test cả TTL của token đầu vào lẫn TTL của credential đích. Role production nên dùng session ngắn nhất đáp ứng thời gian triển khai và không được tự động kéo dài bằng quyền của runner.

## 10. Kiểm thử chữ ký, thuật toán và JWKS

Verifier phải kiểm tra chữ ký bằng khóa công khai thuộc issuer được tin cậy. Các test nên bao gồm:

- Payload bị sửa sau khi ký.
- Chữ ký sai hoặc bị cắt.
- Token không có phần chữ ký hợp lệ.
- Thuật toán không nằm trong allowlist.
- Thuật toán không an toàn hoặc giá trị none.
- Key ID không tồn tại trong JWKS tin cậy.
- Key ID trùng hoặc metadata khóa bất thường.
- Khóa được ký bởi issuer khác.
- JWKS endpoint không sẵn sàng.
- Khóa cũ bị loại bỏ sau rotation.
- Token được ký bằng khóa đã bị thu hồi hoặc không còn được trust.
- Metadata issuer hoặc JWKS bị thay đổi ngoài quy trình.

Không chấp nhận thuật toán chỉ dựa vào trường alg do token cung cấp. Verifier cần có allowlist thuật toán phù hợp với issuer và thư viện xác minh được duy trì. Không tải khóa từ URL do token tự chỉ định; chỉ dùng metadata/JWKS của issuer đã cấu hình.

### Kiểm thử JWKS rotation

Issuer có thể xoay vòng khóa ký. Hệ thống cần chấp nhận khóa mới sau khi metadata tin cậy được cập nhật và từ chối khóa không còn hợp lệ theo policy. Test:

1. Token ký bằng khóa hiện tại được chấp nhận.
2. Token ký bằng khóa mới được chấp nhận sau khi JWKS cập nhật hợp lệ.
3. Token ký bằng khóa không có trong JWKS bị từ chối.
4. Cache JWKS không khiến khóa đã bị thu hồi tiếp tục được tin lâu hơn policy.
5. JWKS endpoint lỗi không khiến verifier bỏ qua kiểm tra chữ ký.
6. Khóa mới không được chấp nhận chỉ vì nó xuất hiện ở một endpoint không thuộc issuer đã đăng ký.

Không dùng lỗi tải JWKS làm lý do chuyển sang chế độ “bỏ qua xác minh”. Nếu cần cache để tăng độ sẵn sàng, phải có giới hạn tuổi cache, xử lý rotation và fail-closed khi không có khóa đáng tin để xác minh token.

## 11. Kiểm thử replay và sử dụng lại token

OIDC identity token thường là bearer token. Nếu bị lấy trước khi hết hạn, nó có thể bị trình lại trong phạm vi mà verifier chấp nhận. Không phải mọi issuer hoặc STS đều cung cấp cơ chế chống replay bằng jti hoặc one-time use; cần kiểm tra khả năng thực tế của giao thức và provider.

Các trường hợp kiểm thử:

- Cùng một token được gửi exchange hai lần liên tiếp.
- Token được dùng từ một workload khác.
- Token được dùng cho audience khác.
- Token được dùng sau khi pipeline run đã kết thúc.
- Token được dùng từ runner khác hoặc repository khác.
- Token bị lưu trong artifact/log rồi được dùng lại.
- Credential STS được dùng sau khi job hoàn tất hoặc sau thời điểm hết hạn.
- Token cũ được dùng lại sau khi trust policy đã thay đổi.

Nếu provider hỗ trợ token ID hoặc replay detection, xác minh chính sách sử dụng một lần và lưu dấu đã dùng. Nếu không, giảm thời gian sống, ràng buộc audience/subject, hạn chế nơi token có thể xuất hiện, đổi token ngay trước hành động và thu hồi credential đích khi có thể. Không tuyên bố hệ thống “chống replay hoàn toàn” chỉ vì nó kiểm tra exp.

Test phải xác minh rằng một token bị từ chối hoặc credential hết hạn không kích hoạt lại deployment. Với thao tác không idempotent, cần kiểm tra trạng thái deployment và release intent để tránh thực hiện lặp.

## 12. Kiểm thử scope, role và quyền tài nguyên

Một workload hợp lệ có thể nhận role nhưng role vẫn có quyền rộng hơn nhu cầu. Kiểm thử federation không kết thúc ở việc STS trả credential; cần xác minh quyền thực tế của credential.

Ví dụ role deploy một service cụ thể có thể cần cập nhật deployment và đọc trạng thái rollout. Nó không cần quyền quản trị toàn bộ subscription, xóa registry, thay trust policy hoặc tạo role mới.

Test các trường hợp:

- Workload yêu cầu role production nhưng policy chỉ cho role staging.
- Token hợp lệ nhưng principal không có quyền trên resource được yêu cầu.
- Job yêu cầu scope rộng hơn scope được phép.
- Token có audience đúng nhưng API đích khác.
- Role có wildcard resource ngoài dự kiến.
- Role có quyền sửa trust policy hoặc cấp role cho principal khác.
- Role deploy một ứng dụng có thể thay đổi ứng dụng khác.
- Service account có quyền đọc secret ngoài môi trường được giao.
- Credential STS có TTL dài hơn policy.

Kết quả mong đợi có thể là từ chối toàn bộ yêu cầu hoặc chỉ cấp tập quyền hẹp đã định nghĩa. Nếu provider không hỗ trợ giảm scope khi exchange, trust policy và role policy phải giới hạn quyền tại dịch vụ đích. Không để workflow tự yêu cầu quyền cao hơn thông qua input.

## 13. Kiểm thử fallback và fail-closed

Một cấu hình federation có thể trông đúng nhưng workflow vẫn dùng credential tĩnh nếu OIDC exchange thất bại. Đây là lỗi nghiêm trọng vì mọi trường hợp deny ở identity provider đều bị vô hiệu hóa.

Kiểm tra các trường hợp:

- OIDC token không lấy được.
- STS trả access denied.
- Issuer metadata/JWKS không sẵn sàng.
- Token hết hạn trước exchange.
- Role không tồn tại hoặc trust policy bị thu hồi.
- Credential STS hết hạn giữa deployment.
- Network lỗi hoặc API timeout.
- Policy engine không trả kết quả.
- Job có biến môi trường chứa static cloud key từ runner hoặc repository secret.
- Script deploy tự chuyển sang credential khác khi federation thất bại.

**Kết quả mong đợi:** pipeline dừng trước hành động triển khai, báo lỗi có thể xử lý và không sử dụng credential dự phòng rộng hơn. Nếu tổ chức cần break-glass, đây phải là quy trình riêng có approval độc lập, thời hạn, phạm vi và audit; không phải fallback tự động trong script.

Kiểm tra cả nơi lưu secret, runner image, profile cloud CLI và service connection. Chỉ xóa biến OIDC trong workflow là chưa đủ nếu runner vẫn có credential ambient.

## 14. Xây dựng test fixture và môi trường thử nghiệm an toàn

Không nên dùng production role hoặc production secret để thử token sai. Hãy tạo một trust relationship thử nghiệm có quyền tối thiểu và tài nguyên không chứa dữ liệu thật.

### Thành phần của test harness

- **Test issuer hoặc test signing key:** dùng để tạo token fixture có claims được kiểm soát.
- **JWKS thử nghiệm:** chứa public key tương ứng và cho phép kiểm tra key rotation.
- **Policy verifier:** cùng logic hoặc phiên bản policy sẽ được dùng trong production, chạy ở chế độ kiểm thử.
- **Non-production STS/role:** role thử nghiệm chỉ có quyền đọc hoặc deploy vào sandbox.
- **Test runner cô lập:** không có credential production, không có kết nối mạng không cần thiết.
- **Fixture registry:** lưu token fixture đã làm sạch hoặc cấu trúc claims giả lập, không lưu bearer token thật.
- **Audit sink:** nhận kết quả allow/deny, policy version, test ID và run ID.

Có thể kiểm thử theo nhiều tầng:

1. **Unit test:** đưa claims đã chuẩn hóa vào policy evaluator và xác minh allow/deny.
2. **Verifier test:** dùng token ký bằng test key để kiểm tra chữ ký, issuer, audience, thời hạn và JWKS.
3. **Integration test:** gửi token đến STS hoặc identity broker của tài khoản thử nghiệm và xác nhận credential có/không được cấp.
4. **Pipeline test:** xác minh job deploy chỉ chạy khi các test federation bắt buộc pass.
5. **End-to-end test:** dùng artifact thử nghiệm đã ký, triển khai vào sandbox và xác nhận audit trail.

Test unit không thay thế integration test vì provider có thể diễn giải claim hoặc trust policy khác với policy evaluator nội bộ. Integration test không thay thế kiểm thử pipeline vì điều kiện dependency hoặc job gating có thể sai.

### Quản lý fixture

Fixture nên có tên mô tả test case, issuer, audience, subject, thời điểm giả lập và kết quả kỳ vọng. Không commit token thật hoặc token có thể đổi thành credential production. Nếu cần token đã ký, dùng private key riêng cho test issuer; public key test không được thêm vào production trust store.

Các fixture phải được xoay vòng hoặc tạo mới trong môi trường test theo quy trình. Không dùng lại bearer token thật được lấy từ workflow production làm mẫu. Có thể lưu payload claims đã loại bỏ dữ liệu nhạy cảm để phục vụ kiểm tra schema, nhưng chữ ký phải được tạo bằng test key.

## 15. Ví dụ ma trận test dưới dạng dữ liệu

Ví dụ dưới đây là **mã giả mô tả test case**, không phải cấu hình của một nhà cung cấp OIDC cụ thể:

```yaml
federation_tests:
  - id: valid-release-workload
    mutate: none
    expected: allow
    assert:
      credential_issued: true
      role: production-deployer
      scope: named-service-only

  - id: wrong-issuer
    mutate:
      issuer: untrusted-test-issuer
    expected: deny
    assert:
      credential_issued: false
      deployment_started: false

  - id: wrong-audience
    mutate:
      audience: scanner-api
    expected: deny
    assert:
      credential_issued: false

  - id: unapproved-repository
    mutate:
      repository_id: other-repository
    expected: deny
    assert:
      credential_issued: false

  - id: untrusted-ref
    mutate:
      ref: refs/heads/feature/test
    expected: deny
    assert:
      credential_issued: false

  - id: missing-environment-approval
    mutate:
      environment_approval: absent
    expected: deny
    assert:
      credential_issued: false
      deployment_started: false

  - id: expired-token
    mutate:
      exp: in_the_past
    expected: deny
    assert:
      credential_issued: false

  - id: invalid-signature
    mutate:
      signature: invalid
    expected: deny
    assert:
      credential_issued: false

  - id: static-credential-fallback
    mutate:
      federation_exchange: denied
    expected: deny
    assert:
      alternate_credential_used: false
      deployment_started: false
```

Các trường mutate chỉ biểu thị thay đổi fixture trong test harness. Không sửa token production, không thay đổi trust policy production để cố tình làm test fail. Test case nên có ID ổn định để báo cáo và lịch sử regression có thể đối chiếu.

## 16. Đưa negative tests vào security gate trước deployment

Một pipeline phát hành có thể có các job:

- Validate trust policy và kiểm tra thay đổi wildcard.
- Chạy unit tests cho claim mapping và policy evaluator.
- Chạy verifier tests với token fixture hợp lệ và không hợp lệ.
- Chạy integration tests với STS/role sandbox.
- Xác minh quyền thực tế của role được cấp.
- Chạy positive control để chứng minh workload hợp lệ vẫn được chấp nhận.
- Chỉ sau khi tất cả gate pass mới cho phép deploy production.

Luồng kiểm soát:

```mermaid
flowchart TD
    A[Policy hoặc workflow thay đổi] --> B[Validate policy schema]
    B --> C[Run positive and negative identity tests]
    C --> D[Verify role scope in sandbox]
    D --> E[Check artifact provenance and signature]
    E --> F{All required gates pass?}
    F -->|No| G[Block production deployment]
    F -->|Yes| H[Require production approval]
    H --> I[Exchange workload identity]
    I --> J[Verify claims and role]
    J --> K[Deploy approved artifact digest]
    K --> L[Audit deployment and identity]
```

Negative tests phải là required checks. Nếu test runner lỗi, fixture thiếu, issuer thử nghiệm không truy cập được hoặc kết quả không xác định, pipeline không được tự đánh dấu pass. Tách lỗi hạ tầng khỏi lỗi policy trong báo cáo, nhưng cả hai đều không cho phép deploy cho đến khi được xử lý.

Một positive control là cần thiết: nếu mọi test đều bị từ chối, test suite có thể đang dùng issuer sai hoặc verifier luôn fail. Positive control xác nhận một workload thử nghiệm được phê duyệt nhận đúng role và đúng scope; nó không cần quyền production thật.

## 17. Kiểm thử policy bị nới lỏng bằng mutation testing

Trust policy thường được viết bằng JSON, YAML, Terraform, cloud policy language hoặc cấu hình của CI provider. Một thay đổi nhỏ như wildcard, audience chung hoặc bỏ điều kiện branch có thể mở rộng quyền rất lớn.

Mutation testing kiểm tra liệu bộ test có phát hiện được thay đổi nguy hiểm. Tạo bản sao policy trong môi trường test rồi cố ý thực hiện các mutation:

- Thay issuer chính xác bằng wildcard hoặc issuer rộng hơn.
- Đổi audience riêng thành audience chung.
- Bỏ điều kiện repository.
- Thay subject chính xác bằng pattern quá rộng.
- Bỏ ràng buộc branch/ref.
- Bỏ ràng buộc workflow.
- Bỏ environment production.
- Tăng TTL credential vượt giới hạn.
- Thêm quyền quản trị hoặc wildcard resource vào role.
- Cho phép static credential fallback khi federation thất bại.

Mỗi mutation nguy hiểm phải khiến ít nhất một test âm thất bại. Nếu bộ test vẫn xanh, nó chưa bảo vệ điều kiện vừa bị nới lỏng. Mutation test chỉ chạy trên bản sao hoặc branch thử nghiệm; không áp dụng policy yếu lên tài khoản production.

## 18. Xác minh kết quả deny và bằng chứng kiểm toán

Khi một test âm được thực thi, cần lưu đủ bằng chứng để người review xác nhận hành vi từ chối là thật.

Một bản ghi test có thể gồm:

- Test ID và phiên bản test suite.
- Policy ID/version hoặc commit chứa trust policy.
- Issuer, audience, subject đã được chuẩn hóa hoặc fingerprint an toàn.
- Repository/workflow/ref/environment ở dạng định danh không nhạy cảm.
- Kết quả xác minh chữ ký và thời hạn.
- Quy tắc allow/deny được áp dụng.
- Kết quả STS exchange: credential có được cấp hay không.
- Job deploy có bắt đầu hay không.
- Run ID, commit SHA, artifact digest và thời điểm.
- Người review hoặc approval nếu test được chạy trong thay đổi production policy.

Không lưu raw bearer token, private key hoặc access credential vào report. Nếu cần đối chiếu token, lưu hash/fingerprint được thiết kế an toàn và claims đã lọc. Không đưa toàn bộ payload có thể chứa thông tin cá nhân vào log công khai.

Cần phân biệt các kết quả:

- **Expected deny:** test âm bị từ chối đúng như mong đợi.
- **Unexpected allow:** test âm được chấp nhận; đây là lỗi chặn phát hành.
- **Unexpected deny:** workload hợp lệ bị từ chối; có thể là cấu hình sai hoặc lỗi issuer.
- **Indeterminate:** không thể xác minh do STS, JWKS hoặc test harness lỗi; không được coi là pass.
- **Credential issued unexpectedly:** có credential được cấp dù policy test yêu cầu deny; cần dừng pipeline và điều tra.

## 19. Tình huống thực tế: branch thử nghiệm nhận được production role

Giả sử trust policy chỉ định repository đúng nhưng dùng subject pattern quá rộng, khiến mọi branch trong repository đều có thể nhận role production. Một developer mở pull request từ branch thử nghiệm. Workflow test trong branch yêu cầu OIDC token và được STS cấp production role vì policy không ràng buộc ref, workflow hoặc environment.

**Tài sản bị đe dọa:** quyền deploy production, cấu hình hạ tầng và dữ liệu mà ứng dụng có thể truy cập.

**Đường sai lệch:** trust policy chỉ kiểm tra repository → subject wildcard cho phép branch bất kỳ → workflow test nhận token → STS cấp role production → job có thể triển khai hoặc thay đổi tài nguyên.

**Dấu hiệu cần tìm:** subject/ref không phải branch release; workflow/run ID không thuộc workflow deploy; role assumption log xuất hiện từ event pull request; environment claim thiếu hoặc sai; credential được cấp trước approval.

**Kiểm soát phòng ngừa:** ràng buộc chính xác repository, workflow, ref và environment; tách role staging/production; yêu cầu approval; chạy negative tests với branch feature, pull request và workflow khác; xác minh role scope trong sandbox.

**Ứng phó nếu đã xảy ra:** thu hồi session/credential nếu provider hỗ trợ; dừng workflow và deployment liên quan; kiểm tra cloud audit log để xác định hành động; đánh giá tài nguyên bị truy cập; xoay vòng secret có thể bị đọc; sửa trust policy; chạy lại toàn bộ negative tests và xác minh không còn đường fallback.

Không chỉ thêm điều kiện branch rồi kết thúc. Cần xác định mọi session đã được cấp trong thời gian policy sai, mọi resource có thể bị thay đổi và các repository khác dùng chung trust relationship.

## 20. Những lỗi thường gặp khi viết negative tests

- **Chỉ test một token sai:** một test issuer hoặc audience không đại diện cho mọi điều kiện trust.
- **Chỉ test policy evaluator:** logic nội bộ có thể đúng nhưng STS/provider cấu hình khác.
- **Dùng token production thật:** tạo nguy cơ lộ credential hoặc vô tình cấp quyền thật.
- **Không có positive control:** test suite có thể pass vì mọi request đều bị từ chối.
- **Chỉ kiểm tra HTTP error:** cần xác minh không có credential và không có deployment.
- **Bỏ qua fallback:** OIDC fail nhưng static key vẫn triển khai được.
- **Không kiểm tra role scope:** workload được xác thực đúng nhưng nhận quyền quá rộng.
- **Không test wildcard:** một pattern rộng có thể cho phép branch/repository ngoài dự kiến.
- **Không kiểm tra key rotation:** JWKS cache hoặc xử lý key ID có thể tạo lỗ hổng.
- **Không kiểm tra thời gian:** token hết hạn hoặc clock skew có thể được chấp nhận sai.
- **Không lưu policy version:** không thể xác định test đã kiểm tra cấu hình nào.
- **Không chạy test khi trust policy thay đổi:** một sửa đổi nhỏ có thể bỏ qua gate cũ.
- **Chỉ chạy test định kỳ:** thay đổi trust policy cần kích hoạt test ngay trong pipeline review.

## 21. Lộ trình áp dụng

Có thể triển khai theo thứ tự:

1. **Viết trust contract:** xác định issuer, audience, repository, workflow, ref, event, environment, subject, TTL và role scope.
2. **Lập ma trận allow/deny:** ghi test ID, claims đầu vào, thay đổi và kết quả mong đợi.
3. **Tạo test issuer và sandbox:** dùng key, JWKS, role và tài nguyên riêng; không đưa fixture vào production trust store.
4. **Viết unit và verifier tests:** kiểm tra claim mapping, signature, time validation, issuer/audience và subject.
5. **Chạy integration tests:** xác nhận STS thực sự từ chối và không cấp credential cho trường hợp âm.
6. **Kiểm tra role scope:** xác minh workload hợp lệ chỉ truy cập tài nguyên được giao.
7. **Thêm positive control và mutation tests:** chứng minh policy vừa an toàn vừa cho phép đúng workload.
8. **Bắt buộc trong release gate:** chạy lại khi trust policy, workflow, branch protection, issuer hoặc role thay đổi.
9. **Kiểm toán định kỳ:** rà soát test coverage, unexpected allow, policy drift, JWKS rotation và credential fallback.

Các chỉ số hữu ích gồm tỷ lệ trust policy có negative tests, số điều kiện deny được bao phủ, số mutation được phát hiện, số lần unexpected allow, thời gian xử lý lỗi và số deployment bị chặn đúng do identity policy.

## 22. Danh sách kiểm tra trước khi cho phép triển khai

- [ ] Trust contract chỉ rõ issuer, audience, subject, repository, workflow, ref và environment.
- [ ] Có positive control cho workload được phép.
- [ ] Có negative tests cho issuer và audience sai.
- [ ] Có negative tests cho repository, owner, fork và workflow không được phép.
- [ ] Có negative tests cho branch/ref, tag và event không được phép.
- [ ] Có negative tests cho thiếu hoặc sai environment approval.
- [ ] Có negative tests cho exp, nbf, clock skew và token quá cũ theo policy.
- [ ] Có negative tests cho chữ ký, thuật toán, key ID và JWKS rotation.
- [ ] Có test replay hoặc dùng lại token theo khả năng của provider.
- [ ] Có test role/scope vượt quyền và resource ngoài allowlist.
- [ ] Federation thất bại không kích hoạt static credential fallback.
- [ ] Artifact digest, provenance và chữ ký được xác minh độc lập trước deploy.
- [ ] Test fixture dùng issuer/key riêng và không có quyền production.
- [ ] Integration test xác nhận STS không cấp credential cho trường hợp deny.
- [ ] Pipeline xác nhận job deploy không bắt đầu khi negative test fail hoặc indeterminate.
- [ ] Mutation test phát hiện policy bị nới lỏng.
- [ ] Test report ghi policy version, test ID, run ID và kết quả mà không lộ token.
- [ ] Mọi thay đổi trust policy đều kích hoạt lại bộ kiểm thử bắt buộc.
- [ ] Unexpected allow tạo cảnh báo và chặn phát hành cho đến khi được điều tra.

## Kết luận

Liên kết danh tính chỉ an toàn khi trust policy vừa chấp nhận đúng workload vừa từ chối mọi danh tính nằm ngoài phạm vi. Kiểm thử âm cần bao phủ issuer, audience, subject, repository, workflow, ref, event, environment, thời hạn, chữ ký, JWKS, replay và quyền tài nguyên. Mỗi trường hợp deny phải chứng minh không có credential được cấp và không có deployment được khởi chạy.

Hãy chạy test trong issuer và tài khoản thử nghiệm riêng, kết hợp unit test, verifier test, integration test, positive control và mutation testing. Khi test âm là required gate và mọi thay đổi trust policy đều kích hoạt lại chúng, nhóm có bằng chứng rằng quyền federation không bị mở rộng âm thầm trước khi pipeline được phép tác động vào production.
