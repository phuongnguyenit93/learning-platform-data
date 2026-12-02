# Phê duyệt thủ công hoặc tự động theo mức rủi ro

Một pipeline Infrastructure as Code (IaC) có thể kiểm tra cú pháp, quét bảo mật, tạo bản xem trước và xác minh chính sách trước khi thay đổi hạ tầng. Tuy nhiên, trước khi thực thi, nhóm vẫn cần quyết định ai hoặc cơ chế nào có quyền cho phép thay đổi đi tiếp. Một cập nhật nhãn trên môi trường thử nghiệm có thể ít rủi ro, trong khi thay đổi IAM, route mạng hoặc xóa database production cần được xem xét chặt chẽ hơn.

**Phê duyệt theo mức rủi ro là cách lựa chọn giữa phê duyệt tự động và phê duyệt thủ công dựa trên phạm vi, tác động và khả năng phục hồi của thay đổi.** Thay đổi có rủi ro thấp, giới hạn rõ và vượt qua đầy đủ kiểm tra có thể được pipeline tự động cho phép. Thay đổi có tác động lớn, ảnh hưởng dữ liệu hoặc bảo mật, hoặc khó đảo ngược cần người có trách nhiệm đánh giá và phê duyệt trước khi apply.

Mục tiêu là tạo một quy trình CI/CD có tốc độ phù hợp với mức rủi ro. Việc phê duyệt phải gắn với commit, môi trường, plan và danh tính thực thi cụ thể; quyết định cần được ghi lại để có thể truy vết sau này.

## Phân biệt review mã, approval triển khai và apply

Trong CI/CD, một thay đổi IaC có thể đi qua nhiều mốc. Các mốc này có mục đích khác nhau:

| Mốc | Câu hỏi cần trả lời | Người hoặc cơ chế quyết định |
|---|---|---|
| Review mã | Cấu hình có đúng, rõ ràng và phù hợp kiến trúc không? | Reviewer, CODEOWNERS hoặc nhóm chuyên môn |
| Kiểm tra tự động | Mã, dependency, policy và plan có vượt qua các điều kiện bắt buộc không? | CI jobs và policy engine |
| Approval triển khai | Thay đổi cụ thể có được phép tác động lên môi trường đích lúc này không? | Người phê duyệt hoặc chính sách tự động được ủy quyền |
| Apply | Có thực thi kế hoạch đã được chấp thuận không? | Pipeline với danh tính triển khai được kiểm soát |
| Xác minh sau triển khai | Hạ tầng và dịch vụ có đạt trạng thái mong đợi không? | Kiểm tra tự động và người sở hữu dịch vụ |

Một pull request được review và merge không tự động đồng nghĩa với việc production đã được phê duyệt triển khai. Tương tự, một plan vượt qua policy checks không chứng minh thay đổi phù hợp với lịch bảo trì, mức độ sẵn sàng hoặc yêu cầu nghiệp vụ tại thời điểm apply.

Với Terraform, quy trình thường tạo plan trước, lưu plan thành artifact, cho người hoặc policy đánh giá rồi mới chạy `terraform apply` trên chính saved plan đó. Nếu plan đã lỗi thời hoặc state thay đổi khiến Terraform từ chối áp dụng, cần tạo plan mới và thực hiện lại các bước đánh giá cần thiết.

## Vì sao cần quyết định dựa trên rủi ro?

Yêu cầu mọi thay đổi đều phải chờ người bấm duyệt có thể làm chậm những thay đổi nhỏ, lặp lại và đã được kiểm soát tốt. Ngược lại, tự động apply mọi plan hợp lệ có thể cho phép một thay đổi nguy hiểm đi vào production mà không có người chịu trách nhiệm đánh giá.

Phân loại theo rủi ro giúp tập trung thời gian review vào những thay đổi có thể gây hậu quả lớn. Một quy trình phù hợp thường có ba nguyên tắc:

- **Tự động hóa phần có thể kiểm chứng:** format, validate, lint, test, scan, policy checks và những điều kiện triển khai rõ ràng.
- **Yêu cầu con người khi cần phán đoán:** thay đổi có tác động rộng, ảnh hưởng dữ liệu, bảo mật, tính sẵn sàng hoặc có khả năng phục hồi thấp.
- **Ghi nhận mọi quyết định:** dù tự động hay thủ công, phải biết điều kiện nào cho phép thay đổi tiếp tục và phiên bản nào đã được áp dụng.

Không nên dùng riêng số lượng resource trong plan để xác định rủi ro. Một thay đổi một dòng có thể mở quyền quản trị toàn tài khoản; một plan tạo hàng chục tài nguyên thử nghiệm có thể ít rủi ro hơn nếu phạm vi cô lập và có thể xóa an toàn.

## Các yếu tố dùng để đánh giá rủi ro

Trước khi chọn cơ chế approval, hãy đánh giá ít nhất các yếu tố sau:

| Yếu tố | Câu hỏi đánh giá | Dấu hiệu rủi ro cao |
|---|---|---|
| Môi trường | Thay đổi tác động tới development, staging hay production? | Production, hệ thống dùng chung hoặc môi trường có yêu cầu sẵn sàng cao |
| Loại hành động | Plan tạo, cập nhật, thay thế hay xóa tài nguyên? | Destroy, replace, thay đổi tại chỗ có tác động lớn |
| Bảo mật | Có thay đổi IAM, firewall, public access, encryption hoặc secret access không? | Mở rộng quyền, public exposure, tắt kiểm soát bảo vệ |
| Dữ liệu | Có ảnh hưởng database, volume, backup hoặc retention không? | Xóa, di chuyển hoặc thay đổi dữ liệu khó phục hồi |
| Phạm vi ảnh hưởng | Bao nhiêu dịch vụ, account, region hoặc nhóm người dùng bị tác động? | Tài nguyên lõi, nhiều hệ thống phụ thuộc hoặc nhiều tenant |
| Khả năng đảo ngược | Có thể revert an toàn và nhanh không? | Không thể khôi phục hoặc cần thao tác thủ công phức tạp |
| Độ chắc chắn | Plan có giá trị unknown, drift hoặc dependency chưa rõ không? | Không thể đánh giá đầy đủ hành động trước apply |
| Thời điểm | Có đang trong change window hoặc thời gian tải cao không? | Ngoài giờ cho phép, sát thời điểm đóng sổ hoặc sự kiện quan trọng |
| Bằng chứng | Có test, policy result, backup và owner rõ ràng không? | Thiếu test, thiếu owner hoặc chưa có phương án phục hồi |

Nhóm có thể chuyển các yếu tố này thành một ma trận hoặc điểm rủi ro. Tuy nhiên, cần xác định các điều kiện chặn cứng: một số hành động như xóa dữ liệu production hoặc vô hiệu hóa kiểm soát bảo mật có thể luôn yêu cầu approval chuyên biệt, bất kể điểm tổng hợp.

## Ma trận phê duyệt tham khảo

Ma trận dưới đây là ví dụ để bắt đầu thiết kế. Mỗi tổ chức cần hiệu chỉnh theo kiến trúc, yêu cầu tuân thủ, mức độ quan trọng của dịch vụ và khả năng kiểm soát hiện có.

| Mức rủi ro | Ví dụ | Cách phê duyệt tham khảo |
|---|---|---|
| Thấp | Thay đổi nhãn không nhạy cảm ở development; cập nhật module thử nghiệm trong phạm vi cô lập | Tự động cho phép sau khi CI và policy checks đạt |
| Trung bình | Thêm tài nguyên staging; cập nhật cấu hình ứng dụng production không gây thay thế hoặc thay đổi quyền | Tự động nếu đáp ứng điều kiện rõ ràng, hoặc một reviewer/owner phê duyệt tùy chính sách |
| Cao | Thay đổi route, security group, IAM role, node pool hoặc resource có thể gây gián đoạn production | Phê duyệt thủ công bởi owner hoặc nhóm chuyên môn; có thể cần thêm approval triển khai |
| Rất cao | Xóa database/volume, thay đổi mã hóa, mở public access, thay đổi quyền quản trị hoặc tác động nhiều môi trường | Chặn mặc định; yêu cầu nhiều bên phê duyệt, change record và phương án phục hồi rõ ràng |

Một quy tắc tự động có thể cho phép thay đổi rủi ro thấp khi tất cả điều kiện đều đạt. Nếu thiếu dữ liệu, policy engine lỗi hoặc không thể phân loại plan, pipeline nên chuyển sang trạng thái cần xem xét hoặc chặn, theo chính sách của môi trường.

## Điều kiện phù hợp cho phê duyệt tự động

Phê duyệt tự động có nghĩa pipeline tự quyết định cho phép bước triển khai tiếp tục khi các điều kiện được định nghĩa trước đều đạt. Đây không phải là bỏ qua kiểm soát. Các điều kiện cần rõ, có thể kiểm tra và được tổ chức ủy quyền.

Một thay đổi chỉ nên được tự động cho phép khi đáp ứng những điều kiện phù hợp như:

- Môi trường đích được phép tự động triển khai, thường là development hoặc staging.
- Resource nằm trong danh sách loại tài nguyên và module đã được kiểm soát.
- Plan không có destroy hoặc replace ngoài danh sách được phép.
- Không thay đổi IAM, public access, firewall nhạy cảm, encryption hoặc chính sách dữ liệu.
- Policy checks, tests, lint và các kiểm tra bắt buộc đều đạt.
- Plan được tạo từ commit đã xác định và đầu vào đã khóa.
- State không bị thay đổi theo cách làm plan mất hiệu lực.
- Có owner, lịch sử triển khai và phương án xử lý lỗi.
- Hạn mức số lượng, chi phí hoặc phạm vi tài nguyên không bị vượt.

Ví dụ, pipeline có thể tự động apply một thay đổi thêm nhãn `CostCenter` cho một nhóm máy development nếu plan chỉ cập nhật nhãn được phép, không thay đổi quyền hay thuộc tính mạng, và policy engine xác nhận phạm vi đúng.

Tự động approval cần được giới hạn theo môi trường, module, loại resource và loại hành động. Không nên cấp một quyền tự động tổng quát cho toàn bộ repository chỉ vì phần lớn thay đổi trước đây có rủi ro thấp.

## Khi nào cần phê duyệt thủ công?

Phê duyệt thủ công phù hợp khi quyết định đòi hỏi hiểu biết về bối cảnh nghiệp vụ, kiến trúc hoặc khả năng chấp nhận rủi ro mà policy tự động chưa thể đánh giá đầy đủ.

Các trường hợp thường cần người phê duyệt:

- Thay đổi trên production hoặc nền tảng dùng chung.
- Plan có hành động destroy hoặc replace tài nguyên quan trọng.
- Thay đổi IAM, security boundary, public endpoint, route hoặc firewall.
- Thay đổi database, storage, backup, retention hoặc encryption.
- Thay đổi ảnh hưởng nhiều account, region, tenant hoặc dịch vụ phụ thuộc.
- Plan chứa giá trị quan trọng `known after apply` khiến tác động chưa thể xác định đầy đủ.
- Drift chưa rõ nguyên nhân hoặc thay đổi khẩn cấp chưa được ghi nhận.
- Ngoại lệ policy, thay đổi vượt ngân sách hoặc triển khai ngoài change window.

Người phê duyệt phải có quyền và chuyên môn phù hợp với phạm vi. Ví dụ, thay đổi IAM cần security owner; thay đổi database cần database owner; thay đổi production network cần platform/network owner. Người phê duyệt không nên chỉ nhìn màu xanh của pipeline mà cần đọc phần tóm tắt plan, hành động rủi ro và phương án phục hồi.

## Phê duyệt theo mức rủi ro trong CI/CD

Một pipeline có thể chia thành các bước sau:

```mermaid
flowchart TD
    A[Commit và pull request] --> B[Format, validate, test và scan]
    B --> C[Terraform plan]
    C --> D[Policy checks và risk classification]
    D --> E{Mức rủi ro?}
    E -- Thấp và đủ điều kiện --> F[Automatic approval]
    E -- Trung bình --> G[Owner review hoặc approval theo policy]
    E -- Cao hoặc rất cao --> H[Manual approval chuyên trách]
    E -- Vi phạm hard rule --> I[Block hoặc exception workflow]
    F --> J[Apply saved plan]
    G --> J
    H --> J
    I --> K[Sửa mã hoặc xin exception]
    K --> B
    J --> L[Post-deployment verification]
```

Các bước chính:

1. **Kiểm tra mã:** chạy format, validate, lint, test module, secret scan và IaC security scan.
2. **Tạo plan:** sử dụng đúng backend, workspace, account, region và biến của môi trường.
3. **Đánh giá policy:** kiểm tra hành động và thuộc tính trước/sau trong plan.
4. **Phân loại rủi ro:** xác định mức độ theo resource, hành động, môi trường, dữ liệu và tác động.
5. **Chọn approval path:** tự động cho phép nếu đủ điều kiện; yêu cầu reviewer hoặc nhóm chuyên môn nếu rủi ro cao; chặn nếu vi phạm hard rule.
6. **Apply:** dùng đúng saved plan đã được đánh giá và phê duyệt.
7. **Xác minh:** kiểm tra trạng thái tài nguyên, health check, log, metric và ghi lại kết quả.

Nếu plan thay đổi sau khi phê duyệt, pipeline phải tạo plan mới và chạy lại policy/risk classification. Không được giữ nguyên approval cũ rồi áp dụng một kế hoạch khác có tác động chưa được xem xét.

## Gắn approval với commit, plan và môi trường

Approval chỉ có ý nghĩa nếu biết chính xác người hoặc policy đã chấp thuận điều gì. Một bản ghi phê duyệt nên liên kết với:

- Commit SHA hoặc revision của mã IaC.
- Pull request hoặc change request liên quan.
- Hash hoặc định danh của plan artifact.
- Backend, state key/workspace và môi trường đích.
- Account/project, region và phạm vi resource.
- Phiên bản Terraform/provider/module và policy bundle.
- Kết quả test, policy evaluation và risk classification.
- Người phê duyệt hoặc tên policy tự động đã quyết định.
- Thời điểm phê duyệt, thời hạn hiệu lực và danh tính thực thi apply.

Plan file có thể chứa dữ liệu nhạy cảm, vì vậy không nên đính kèm công khai trong PR hoặc gửi qua kênh không được bảo vệ. Có thể hiển thị phần tóm tắt đã lọc cho reviewer và lưu artifact gốc trong kho có kiểm soát quyền truy cập.

Approval nên hết hiệu lực khi commit, biến đầu vào, policy bundle, môi trường hoặc plan thay đổi đáng kể. Nếu chờ quá lâu và trạng thái hạ tầng đã đổi, hãy tạo plan mới để đánh giá lại.

## Separation of duties và quyền phê duyệt

Separation of duties (phân tách nhiệm vụ) giảm nguy cơ một cá nhân tự đề xuất, tự phê duyệt và tự triển khai thay đổi rủi ro cao mà không có kiểm soát độc lập.

Một mô hình phân quyền có thể gồm:

| Vai trò | Trách nhiệm |
|---|---|
| Người đề xuất | Viết mã, giải thích mục tiêu, cung cấp test và phương án phục hồi |
| Reviewer kỹ thuật | Đánh giá mã, dependency, plan và tác động kiến trúc |
| Policy engine | Kiểm tra quy tắc tự động và phân loại các điều kiện có thể máy kiểm chứng |
| Change approver | Chấp thuận thời điểm và phạm vi triển khai theo quy trình thay đổi |
| Deployment identity | Thực thi apply với quyền giới hạn, không phải tài khoản cá nhân của reviewer |
| Service owner | Xác minh dịch vụ sau triển khai và chấp nhận trạng thái vận hành |

Với môi trường nhạy cảm, người tạo pull request không được tự approve deployment; người có quyền sửa policy không nên tự cấp ngoại lệ cho chính thay đổi của mình mà không có review độc lập. Có thể yêu cầu hai approval từ hai nhóm khác nhau đối với thay đổi IAM hoặc dữ liệu quan trọng.

Không phải mọi thay đổi đều cần nhiều người. Với thay đổi nhỏ ở môi trường phát triển, một reviewer hoặc policy tự động có thể đủ. Mức phân tách cần tương ứng với tác động và yêu cầu kiểm soát.

## Thiết lập manual gate trong nền tảng CI/CD

Nhiều nền tảng CI/CD có cơ chế bảo vệ môi trường hoặc job thủ công. Cách cấu hình khác nhau nhưng mục tiêu giống nhau: giữ bước apply ở trạng thái chờ cho đến khi người có quyền phê duyệt.

### GitHub Actions và protected environment

Một job apply có thể tham chiếu environment:

```yaml
jobs:
  apply-production:
    needs: plan-production
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Download approved plan artifact
        uses: actions/download-artifact@v4
        with:
          name: production-tfplan

      - name: Apply saved plan
        run: terraform apply -input=false tfplan
```

Trong GitHub, required reviewers và các quy tắc bảo vệ environment được cấu hình trong phần settings của repository hoặc organization tùy khả năng gói sử dụng. Khi job tham chiếu environment có quy tắc phê duyệt, job sẽ chờ cho tới khi điều kiện được đáp ứng. Đoạn YAML chỉ minh họa cách gắn job với environment; nó không tự định nghĩa danh sách reviewer.

Artifact tải xuống phải được tạo từ đúng commit và được bảo vệ. Pipeline thực tế cần kiểm tra working directory, phiên bản Terraform, backend và metadata trước apply. Không nên tin một artifact chỉ vì tên file giống nhau.

### GitLab CI/CD và protected environments

GitLab có thể dùng job `when: manual` và protected environments để kiểm soát triển khai:

```yaml
apply_production:
  stage: deploy
  script:
    - terraform apply -input=false tfplan
  when: manual
  environment:
    name: production
```

Quyền chạy job và người được phép deploy tới protected environment được thiết lập trong cấu hình dự án/nhóm. Ví dụ này cho thấy job cần thao tác thủ công; cấu hình thực tế phải bảo đảm plan artifact được chuyển từ job plan, cùng đúng commit và backend.

### Nền tảng khác

Azure DevOps có approvals and checks cho environment hoặc resource; các nền tảng khác cũng có manual gate, protected deployment hoặc change approval. Cần xác minh semantics của nền tảng đang dùng: ai được approve, approval có hết hạn không, có thể tự approve hay không và thay đổi đầu vào có làm gate phải chạy lại không.

## Thiết kế phê duyệt tự động bằng policy

Một policy engine có thể quyết định tự động cho phép hoặc từ chối thay đổi dựa trên plan và metadata. Ví dụ, một policy có thể cho phép tự động apply ở development nếu:

- Không có resource destroy hoặc replace.
- Không có thay đổi IAM, security group, public access hoặc encryption.
- Chỉ thay đổi resource trong allowlist.
- Không vượt giới hạn số lượng hoặc chi phí.
- Tất cả test và scanner bắt buộc đạt.
- Plan được tạo từ commit đã merge và state đúng workspace.

Policy có thể được viết bằng OPA/Rego, Sentinel hoặc cơ chế tương đương. Cần version hóa policy và kiểm thử với các plan mẫu để bảo đảm policy không vô tình cho phép hành động nguy hiểm.

Ví dụ logic quyết định ở mức khái niệm:

```text
if policy_check_failed:
    decision = BLOCK
elif environment == "development" and plan_has_only_allowlisted_updates:
    decision = AUTO_APPROVE
elif plan_has_destroy_or_replace or changes_security_boundary:
    decision = REQUIRE_MANUAL_APPROVAL
else:
    decision = REQUIRE_OWNER_REVIEW
```

Đây là logic minh họa, không phải cú pháp của một policy engine cụ thể. Hệ thống thực tế cần xử lý cả giá trị unknown, tài nguyên không nhận diện được, ngoại lệ có thời hạn và lỗi khi policy engine không hoạt động.

### Không tự động phê duyệt khi không thể đánh giá

Nếu pipeline không tải được policy bundle, không đọc được plan JSON, không xác định được môi trường hoặc không có đủ dữ liệu để phân loại, không nên mặc định coi thay đổi là rủi ro thấp.

Với thay đổi bắt buộc tuân thủ, áp dụng nguyên tắc fail closed: không cho apply khi chưa thể xác minh policy. Với kiểm tra tư vấn ít rủi ro, tổ chức có thể cho phép tiếp tục theo quy trình ngoại lệ đã định nghĩa, nhưng cần ghi nhận lỗi và biện pháp bù trừ.

## Change window và phê duyệt theo thời điểm

Một plan có thể an toàn về kỹ thuật nhưng không phù hợp để triển khai tại một thời điểm nhất định. Ví dụ, thay đổi route trong giờ cao điểm hoặc nâng cấp database ngay trước kỳ chốt sổ có thể tạo rủi ro vận hành.

Approval theo rủi ro cần xét:

- Change window được phép cho môi trường hoặc dịch vụ.
- Trạng thái incident và freeze window.
- Lịch backup, snapshot hoặc đồng bộ dữ liệu.
- Khả năng hỗ trợ của nhóm on-call trong thời gian triển khai.
- Thứ tự thay đổi giữa các dịch vụ phụ thuộc.
- Điều kiện dừng rollout và tiêu chí rollback/recovery.

Một phê duyệt có thể giới hạn thời gian hiệu lực. Nếu quá thời hạn, pipeline cần yêu cầu đánh giá lại thay vì dùng một approval cũ cho trạng thái hạ tầng đã thay đổi.

## Phê duyệt khẩn cấp và break-glass

Sự cố nghiêm trọng đôi khi yêu cầu thay đổi ngoài lịch bình thường. Break-glass là cơ chế truy cập hoặc phê duyệt khẩn cấp có phạm vi và thời hạn kiểm soát, không phải quyền bỏ qua mọi quy tắc.

Quy trình khẩn cấp nên có:

1. Điều kiện kích hoạt rõ, chẳng hạn incident severity cao hoặc nguy cơ mất dữ liệu/dịch vụ.
2. Danh tính khẩn cấp riêng, quyền tối thiểu cho hành động cần thiết và thời hạn ngắn.
3. Người phê duyệt độc lập nếu tình huống cho phép; nếu không thể chờ, yêu cầu hậu kiểm bắt buộc.
4. Ghi nhận ticket incident, người thực hiện, lệnh hoặc plan, tài nguyên và thời điểm.
5. Thu hồi quyền break-glass ngay khi kết thúc.
6. Cập nhật mã IaC và tạo PR để phản ánh trạng thái mới hoặc quyết định khôi phục.
7. Review sau sự cố, xác định nguyên nhân và cải thiện quy trình để tránh lặp lại.

Không nên dùng break-glass để bỏ qua review vì tiện lợi hoặc để triển khai thay đổi đã biết từ trước. Mọi lần sử dụng cần được kiểm toán và có người chịu trách nhiệm.

## Bảo vệ plan, state và thông tin phê duyệt

Plan file và state có thể chứa giá trị nhạy cảm, định danh tài nguyên và chi tiết kiến trúc. Hệ thống approval cũng có thể lưu nhận xét, danh tính và bằng chứng nội bộ.

Các nguyên tắc bảo vệ:

- Lưu plan trong artifact store có quyền truy cập giới hạn và thời gian lưu phù hợp.
- Không đính kèm plan JSON hoặc state vào PR công khai.
- Chỉ hiển thị phần tóm tắt đã lọc cho người phê duyệt.
- Gắn artifact với commit SHA, environment, backend/state và policy version.
- Cấp quyền đọc plan cho reviewer có nhu cầu; cấp quyền apply cho deployment identity riêng.
- Không đưa token, password hoặc secret vào nội dung approval, comment hay log.
- Lưu audit record về người hoặc policy đã quyết định, thời điểm và kết quả triển khai.

Đánh dấu biến Terraform là `sensitive` giúp hạn chế hiển thị ở một số đầu ra nhưng không bảo đảm giá trị không xuất hiện trong state hoặc plan. Vì vậy, phải bảo vệ các artifact này theo mức độ nhạy cảm tương ứng.

## Xử lý plan thay đổi hoặc bị lỗi thời sau approval

Một approval cần được gắn với một plan cụ thể. Nếu sau approval có thay đổi mới về mã, biến, provider, module, policy hoặc state, kế hoạch có thể không còn phản ánh nội dung đã được xem xét.

Quy tắc vận hành:

- Nếu commit thay đổi, tạo plan mới và chạy lại kiểm tra/policy.
- Nếu state thay đổi hoặc Terraform báo saved plan không còn hợp lệ, dừng apply và tạo plan mới.
- Nếu policy bundle được cập nhật theo cách ảnh hưởng quyết định, đánh giá lại plan theo policy version mới.
- Nếu môi trường hoặc account đích thay đổi, yêu cầu approval mới cho đúng phạm vi.
- Không dùng một plan được phê duyệt cho staging để apply sang production.

Với Terraform, `terraform apply tfplan` áp dụng saved plan thay vì tự tạo một kế hoạch tương tác mới. Nếu saved plan không còn hợp lệ, Terraform có thể từ chối. Đây là tín hiệu cần quay lại bước plan và review, không phải lỗi nên tìm cách bỏ qua.

## Ví dụ: một thay đổi đi qua hai mức approval

Giả sử nhóm thêm một rule ingress cho dịch vụ web. Ở development, rule chỉ mở TCP/443 từ dải mạng nội bộ thử nghiệm; ở production, thay đổi tương tự cần cập nhật security group dùng chung.

Quy trình có thể là:

1. Developer mở PR, mô tả nguồn lưu lượng, cổng và dịch vụ sử dụng.
2. CI chạy format, validate, lint, secret scan và policy checks.
3. Terraform plan cho development chỉ có một cập nhật trong phạm vi allowlist, không đổi IAM hoặc public exposure. Policy tự động cho phép apply development.
4. Pipeline kiểm tra health endpoint và lưu kết quả.
5. Với production, plan được tạo riêng từ backend và biến production. Policy phân loại thay đổi là high risk vì security group dùng chung.
6. Network owner review diff và plan; service owner xác nhận change window; người có thẩm quyền phê duyệt deployment.
7. Pipeline áp dụng đúng saved plan production đã được review.
8. Kiểm tra kết nối từ nguồn hợp lệ và xác nhận các nguồn ngoài phạm vi vẫn bị từ chối.
9. Lưu commit, plan identifier, approval, danh tính apply và kết quả kiểm tra.

Ví dụ cho thấy cùng một loại thay đổi có thể có quy trình approval khác nhau tùy môi trường và phạm vi ảnh hưởng. Việc phân loại cần dựa trên plan thực tế chứ không chỉ tên công việc hoặc nhãn PR.

## Đo lường chất lượng quy trình approval

Một quy trình phê duyệt tốt cần cân bằng tốc độ, chất lượng quyết định và khả năng truy vết. Có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Approval lead time | Thời gian từ khi plan sẵn sàng đến khi được phê duyệt |
| Automatic approval rate | Tỷ lệ thay đổi được tự động cho phép theo policy |
| Manual approval rate | Tỷ lệ thay đổi cần người xem xét |
| Rejection rate | Tỷ lệ thay đổi bị từ chối hoặc yêu cầu sửa trước apply |
| Change failure rate | Tỷ lệ triển khai gây incident hoặc cần phục hồi |
| Approval expiry rate | Tỷ lệ approval hết hạn trước khi apply |
| Policy exception rate | Tỷ lệ thay đổi cần ngoại lệ khỏi policy |
| Audit completeness | Tỷ lệ lần apply có đủ commit, plan, approval và deployment record |

Không nên đặt mục tiêu tăng automatic approval rate bằng cách hạ thấp điều kiện. Nếu thời gian approval cao, hãy tìm nguyên nhân như thiếu owner, plan khó đọc, cảnh báo giả hoặc quy trình phân quyền không rõ. Nếu change failure rate tăng, cần xem lại phân loại rủi ro và tiêu chí phê duyệt.

## Những sai lầm thường gặp

- **Bắt buộc manual approval cho mọi thay đổi:** tạo hàng đợi và làm chậm thay đổi nhỏ đã được kiểm soát. Tự động hóa những trường hợp rủi ro thấp có điều kiện rõ.
- **Tự động apply mọi plan xanh:** CI pass không chứng minh thay đổi phù hợp nghiệp vụ hoặc thời điểm. Xét loại resource, hành động và môi trường.
- **Dựa vào tên PR để phân loại rủi ro:** nội dung plan mới thể hiện tác động thực tế. Phân loại dựa trên plan và metadata đáng tin cậy.
- **Approval không gắn với plan:** có thể áp dụng kế hoạch khác với kế hoạch đã review. Gắn approval với commit và artifact cụ thể.
- **Dùng cùng một quyền cho reviewer và apply:** làm mờ trách nhiệm và tăng phạm vi ảnh hưởng. Tách người phê duyệt với deployment identity.
- **Cho người đề xuất tự approve thay đổi production:** giảm tính độc lập của kiểm soát. Áp dụng separation of duties theo mức rủi ro.
- **Không hết hạn approval:** plan cũ có thể được apply khi state hoặc lịch vận hành đã thay đổi. Đặt thời hạn và yêu cầu tạo lại plan khi cần.
- **Fail open khi policy engine lỗi:** thay đổi có thể tiếp tục mà chưa được đánh giá. Chọn hành vi fail closed cho policy bắt buộc.
- **Ngoại lệ không có owner hoặc thời hạn:** tạo đường vòng lâu dài. Ghi lý do, phạm vi, người phê duyệt và ngày hết hạn.
- **Dùng break-glass như quy trình thông thường:** làm suy yếu kiểm soát. Giới hạn điều kiện, quyền, thời gian và hậu kiểm.
- **Không xác minh sau apply:** approval chỉ cho phép triển khai, không chứng minh dịch vụ hoạt động đúng. Thực hiện health check và lưu bằng chứng.

## Checklist thiết kế phê duyệt theo rủi ro

Trước khi đưa quy trình vào production, hãy xác nhận:

- Có ma trận rủi ro dựa trên môi trường, hành động, bảo mật, dữ liệu, phạm vi và khả năng phục hồi.
- Có hard rule chặn những thay đổi không được phép bất kể điểm rủi ro.
- Điều kiện tự động approval được định nghĩa cụ thể và giới hạn theo resource, module, môi trường.
- Manual approval được định tuyến tới đúng owner và nhóm chuyên môn.
- Review mã, approval triển khai, merge và apply được phân biệt rõ.
- Approval gắn với commit, plan, policy version, backend/state và môi trường.
- Saved plan được bảo vệ và pipeline áp dụng đúng artifact đã được chấp thuận.
- Có separation of duties và deployment identity với quyền tối thiểu.
- Approval có thời hạn và bị vô hiệu khi đầu vào hoặc plan thay đổi.
- Có change window, emergency path và break-glass được kiểm soát.
- Ngoại lệ có lý do, owner, approval, biện pháp bù trừ và ngày hết hạn.
- Có kiểm tra sau apply, audit trail và chỉ số đánh giá quy trình.

## Kết luận

Phê duyệt thủ công hoặc tự động theo mức rủi ro giúp quy trình IaC vừa có thể triển khai nhanh những thay đổi nhỏ đã được kiểm soát, vừa giữ được sự xem xét độc lập đối với thay đổi có tác động lớn. Quyết định cần dựa trên môi trường, hành động trong plan, bảo mật, dữ liệu, phạm vi ảnh hưởng, khả năng phục hồi và chất lượng bằng chứng.

Khi approval gắn với commit, saved plan và môi trường cụ thể, có phân tách nhiệm vụ, thời hạn hiệu lực và audit record, pipeline có thể tự động hóa phần quyết định rõ ràng mà vẫn giữ trách nhiệm của con người ở những điểm cần phán đoán. Đây là nền tảng để tích hợp CI/CD an toàn và duy trì quyền kiểm soát đối với các thay đổi hạ tầng.
