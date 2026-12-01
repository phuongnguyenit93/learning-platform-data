# Protected environment và bước phê duyệt theo quyền hỗ trợ

Một pipeline có thể tự động kiểm thử và triển khai ứng dụng, nhưng môi trường production thường cần kiểm soát ai được phép phát hành và ai phải xem xét trước khi thay đổi có hiệu lực. GitLab cung cấp **Protected environments** để giới hạn người có quyền triển khai tới một môi trường, cùng **Deployment approvals** để yêu cầu một hoặc nhiều người phê duyệt trước khi job triển khai được chạy.

Bài học thuộc chương **Môi trường triển khai** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ tạo deployment job gắn với một environment, bảo vệ environment bằng danh sách quyền, cấu hình các approval rule theo người dùng/nhóm/vai trò, hiểu cách GitLab xử lý tự phê duyệt và thực hiện bước chạy job sau khi đủ approval. Các tính năng Protected environments và Deployment approvals hiện thuộc GitLab Premium và Ultimate.

## 1. Protected environment giải quyết vấn đề gì?

GitLab environment đại diện cho một nơi ứng dụng được triển khai, ví dụ:

- `development`: môi trường phát triển.
- `staging`: môi trường kiểm thử trước phát hành.
- `production`: môi trường phục vụ người dùng thật.
- `review/<branch-slug>`: môi trường review tạm thời cho một nhánh hoặc merge request.

Nếu không giới hạn quyền, nhiều thành viên có thể kích hoạt job triển khai tới cùng một environment. Với production, điều này có thể tạo rủi ro như triển khai chưa được kiểm tra, thay đổi ngoài lịch phát hành hoặc sử dụng nhầm artifact.

Protected environment cho phép xác định ai được triển khai tới environment cụ thể. Chỉ những người, nhóm hoặc vai trò được cấp quyền mới có thể thực hiện deployment vào environment được bảo vệ. GitLab administrator có thể truy cập tất cả environments, kể cả protected environments.

Protected environment là lớp kiểm soát quyền trên đích triển khai. Nó khác với protected branch:

| Cơ chế | Bảo vệ điều gì? | Câu hỏi được trả lời |
|---|---|---|
| Protected branch/tag | Nhánh hoặc tag trong repository | Ai được push, merge hoặc tạo ref phát hành? |
| Protected environment | Đích triển khai | Ai được phép triển khai tới staging/production? |
| Deployment approval | Quy trình phê duyệt trước deployment | Ai phải đồng ý trước khi deployment được chạy? |
| `when: manual` | Thao tác bắt đầu một job | Ai có thể bấm chạy job theo quyền job/runner hiện có? |

Các cơ chế có thể phối hợp. Ví dụ, protected branch giới hạn ai có thể thay đổi mã trên `main`; protected environment giới hạn ai được deploy production; approval rule yêu cầu nhóm Security và Release cùng phê duyệt.

## 2. Điều kiện và quyền cần có

Protected environments và Deployment approvals được hỗ trợ trên GitLab Premium và Ultimate, bao gồm GitLab.com, Self-Managed và Dedicated. Project phải bật CI/CD; nếu CI/CD bị tắt, Protected environments không khả dụng trong UI và API có thể trả về `403 Forbidden`.

Các quyền chính:

- Để protect hoặc unprotect environment, cần ít nhất vai trò Maintainer.
- Để cập nhật các thuộc tính environment được bảo vệ như URL, tier hoặc description, người dùng còn phải nằm trong danh sách `Allowed to deploy`.
- Tài liệu Deployment approvals hiện hành yêu cầu quyền Maintainer hoặc Owner để cập nhật environment.
- Để thêm nhiều approval rules, tài liệu GitLab yêu cầu vai trò Developer trong project; Maintainer và Owner cũng có quyền này.
- GitLab administrator có thể sử dụng mọi environment, kể cả environment được bảo vệ.

Với GitLab Free, có thể dùng protected branch, job manual và quy trình review để giảm rủi ro, nhưng đó không phải tính năng Protected environments và Deployment approvals tương đương. Hãy kiểm tra tier và phiên bản GitLab của instance trước khi thiết kế quy trình phụ thuộc vào approval rules.

## 3. Tạo deployment job gắn với environment

GitLab chỉ có thể bảo vệ một environment đã được khai báo trong cấu hình CI/CD và được tạo trong project. Job triển khai cần khai báo `environment.name` trùng với tên environment sẽ bảo vệ.

Ví dụ:

```yaml
stages:
  - verify
  - deploy

verify_release:
  stage: verify
  image: alpine:3.21
  script:
    - echo "Release checks passed"

deploy_production:
  stage: deploy
  image: alpine:3.21
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
    url: https://app.example.com
  resource_group: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Trong ví dụ:

- `environment.name: production` gắn job với environment có tên `production`.
- `environment.url` cung cấp liên kết tới ứng dụng sau khi triển khai.
- `resource_group: production` tuần tự hóa các job dùng cùng resource group, tránh hai deployment chạy đồng thời.
- `rules` giới hạn pipeline nào đưa job vào đồ thị; nó không thay thế quyền của Protected environment.

Job không cần khai báo `when: manual` để GitLab áp dụng Deployment approvals. Khi environment được bảo vệ và có approval rules, các deployment job hướng tới environment đó sẽ bị chặn cho tới khi đủ phê duyệt. Sau khi đủ approval, GitLab vẫn yêu cầu người có quyền chạy job thực hiện thao tác Run job thủ công. Đây là bước riêng trong quy trình approval.

Nếu job đã khai báo `when: manual`, người dùng sẽ có thêm điều kiện manual theo cấu hình job. Hãy phân biệt điều kiện chạy job này với approval rule của protected environment.

## 4. Bảo vệ environment trong GitLab UI

Sau khi project có deployment job tạo environment, người có quyền phù hợp có thể bảo vệ environment:

1. Mở project trên GitLab.
2. Chọn **Settings → CI/CD**.
3. Mở phần **Protected environments**.
4. Chọn **Protect an environment**.
5. Chọn environment cần bảo vệ, ví dụ `production`.
6. Trong **Allowed to deploy**, chọn vai trò, người dùng hoặc nhóm được phép triển khai.
7. Trong **Approvers**, chọn vai trò, người dùng hoặc nhóm có quyền phê duyệt.
8. Trong **Approval rules**, đặt số approval cần có cho từng rule.
9. Chọn **Protect** để lưu cấu hình.

Nếu environment chưa xuất hiện trong danh sách, hãy kiểm tra job có khai báo đúng `environment.name` và pipeline đã tạo environment đó chưa. Tên environment trong job phải khớp với environment đang được bảo vệ; nếu job deploy tới một tên khác, rule của environment production sẽ không áp dụng cho tên khác đó.

## 5. Allowed to deploy: ai được phép triển khai?

`Allowed to deploy` xác định ai được phép thực hiện deployment tới environment. GitLab cho phép chọn vai trò, người dùng cụ thể hoặc nhóm đã được mời vào project.

| Lựa chọn | Phạm vi quyền |
|---|---|
| Maintainers | Tất cả thành viên project có vai trò Maintainer |
| Developers + Maintainers | Thành viên có vai trò Developer hoặc Maintainer |
| User cụ thể | Người dùng có vai trò Developer, Maintainer hoặc Owner trong project |
| Group được mời vào project | Thành viên nhóm được cấp quyền theo cấu hình chia sẻ nhóm |
| Group Reporter | Có thể cấp deployment-only access mà không cấp quyền push/merge branch |

Nhóm được chọn phải được mời vào project. Nhóm được mời với vai trò Reporter có thể xuất hiện trong danh sách để cấp quyền triển khai riêng. Cách này hữu ích khi đội vận hành cần deploy production nhưng không cần quyền sửa mã nguồn hoặc merge vào nhánh được triển khai.

Theo mặc định, quyền nhóm chỉ áp dụng cho thành viên trực tiếp của nhóm. Nếu muốn tính cả thành viên từ nhóm kế thừa, bật tùy chọn **Enable group inheritance** khi cấu hình hoặc dùng API với kiểu kế thừa tương ứng.

Quyền deploy không đồng nghĩa quyền sửa cấu hình bảo vệ. Maintainer có thể cập nhật danh sách Allowed to deploy và approval rules; người dùng có quyền deploy chỉ được phép thực hiện deployment theo cấu hình đã được quản trị.

## 6. Approvers và Approval rules

`Approvers` xác định ai có thể phê duyệt deployment. Có thể chọn vai trò, user hoặc group. Các nhóm approver phải được mời vào project; user cụ thể cần có vai trò Developer, Maintainer hoặc Owner để xuất hiện trong danh sách. Quyền nhóm mặc định tính thành viên trực tiếp, trừ khi bật group inheritance.

Một approval rule xác định:

- Entity được phép phê duyệt: user, group hoặc vai trò.
- Số approval cần nhận từ entity đó.
- Điều kiện để deployment được phép đi tiếp.

Nếu environment có nhiều approval rules, mọi rule đều phải đạt số lượng approval yêu cầu trước khi deployment được mở khóa. Ví dụ:

| Approval rule | Người/nhóm được chọn | Số approval cần |
|---|---|---:|
| Security review | Nhóm Security | 1 |
| Release review | Nhóm Release Managers | 1 |
| Product acceptance | Nhóm QA Leads | 1 |

Với ví dụ này, mỗi deployment production cần một approval từ Security, một approval từ Release Managers và một approval từ QA Leads. Đây là các yêu cầu đồng thời, không phải chỉ cần bất kỳ một người nào trong ba nhóm đồng ý.

Khi cấu hình, hãy bảo đảm số approval yêu cầu không vượt quá số thành viên đủ điều kiện trong rule và có đủ người có quyền deploy. Tài liệu GitLab khuyến nghị số approval cần thiết phải nhỏ hơn số người được phép deploy. Nên dự phòng thành viên nghỉ phép hoặc rời nhóm để deployment không bị mắc kẹt vì thiếu approver.

Một người chỉ có thể đưa ra một approval cho mỗi deployment, kể cả khi người đó thuộc nhiều approver groups. Nếu cùng một người nằm trong cả nhóm Security và Release Managers, approval của họ không được tính thành hai approval riêng. Hãy thiết kế các nhóm approver có đủ thành viên khác nhau để đạt tổng số approval mong muốn.

## 7. Không cho người kích hoạt pipeline tự phê duyệt

Mặc định, người kích hoạt deployment pipeline không thể tự phê duyệt deployment job của chính pipeline đó. Cơ chế này hỗ trợ nguyên tắc phân tách nhiệm vụ: người đề xuất triển khai không tự mình hoàn tất bước phê duyệt.

Nếu quy trình của tổ chức cho phép self-approval, GitLab có tùy chọn:

1. Mở **Settings → CI/CD**.
2. Mở phần **Protected environments**.
3. Chọn **Approval options**.
4. Bật **Allow pipeline triggerer to approve deployment**.

Chỉ bật tùy chọn này khi chính sách kiểm soát nội bộ cho phép. Với production, nên giữ mặc định để người khác xem xét và phê duyệt. GitLab administrator có thể approve hoặc reject mọi deployment.

Cần phân biệt người kích hoạt pipeline với người chạy deployment job sau khi đã đủ approval. Việc chạy job sau phê duyệt là bước thực thi deployment; nó không tự tạo thêm approval.

## 8. Quy trình approval từ lúc tạo pipeline đến khi triển khai

Một deployment tới protected environment có approval rules thường diễn ra như sau:

```mermaid
flowchart TD
    A[Pipeline được tạo] --> B[Deployment job nhắm tới production]
    B --> C[GitLab kiểm tra Protected environment]
    C --> D[Deployment bị blocked và chờ approvals]
    D --> E{Tất cả approval rules đã đạt?}
    E -- Chưa --> F[Chờ approver hoặc bị reject]
    F --> D
    E -- Đạt --> G[Người có quyền chọn Run job]
    G --> H[Runner thực thi deployment]
    H --> I[Environment được cập nhật]
```

Các bước thực tế:

1. Pipeline tạo deployment job có `environment.name` trùng với environment được bảo vệ.
2. GitLab nhận diện protected environment và áp dụng approval rules.
3. Deployment bị chặn cho tới khi đủ số approval của tất cả rules.
4. Approver mở trang deployment, xem thông tin và chọn **Approve** hoặc **Reject**; có thể thêm comment giải thích.
5. Khi tất cả approval đã được cấp, người có quyền triển khai chọn **Run job** để bắt đầu deployment.
6. Runner thực thi script; nếu job thành công, GitLab ghi nhận deployment mới trong environment.

Approve không tự động khởi chạy job triển khai. Nếu một deployment bị reject, không nên tìm cách chạy lại cùng job bằng quyền khác để bỏ qua quyết định; hãy xử lý lý do reject, tạo một deployment mới theo quy trình và xin approval lại.

## 9. Phê duyệt deployment trong UI và xem lịch sử

Người có quyền phê duyệt hoặc deploy có thể kiểm tra deployment trong UI:

1. Mở **Operate → Environments**.
2. Chọn environment, ví dụ `production`.
3. Tìm deployment đang chờ và chọn badge trạng thái của deployment.
4. Xem danh sách approver đủ điều kiện, số approval đã có và số còn thiếu.
5. Kiểm tra ai đã approve và lịch sử approve/reject.
6. Chọn **Approve** hoặc **Reject**, có thể thêm comment nêu lý do.

Một deployment có nhãn **blocked** đang chờ approval hoặc điều kiện bảo vệ liên quan. Chi tiết approval giúp người vận hành biết rule nào chưa đạt và ai có thể xử lý.

Nếu user hoặc group là approver duy nhất trong một rule bị xóa vĩnh viễn, GitLab tự động chuyển rule để Maintainer trở lên của project hoặc group có thể phê duyệt; việc chuyển được ghi thành audit event. Nếu chỉ remove hoặc unshare group, rule vẫn có thể tiếp tục tham chiếu approver cũ. Khi thay đổi nhân sự hoặc nhóm, hãy cập nhật approval rule để quyền phê duyệt phản ánh đúng tổ chức hiện tại.

## 10. Kết hợp protected environment với protected branch, secrets và deploy job

Protected environment kiểm soát đích triển khai. Để có quy trình production an toàn, nên phối hợp thêm các cơ chế:

- **Protected branch/tag:** giới hạn ai được thay đổi mã và ref được phép phát hành.
- **Approval rules:** yêu cầu các nhóm độc lập xem xét trước khi triển khai.
- **Protected CI/CD variables:** chỉ cấp credential production cho pipeline chạy trên ref được bảo vệ.
- **Environment-scoped variables:** giới hạn biến cho environment tương ứng nếu phù hợp với cấu trúc project.
- **Runner tags:** chọn runner có network và công cụ cần thiết cho production.
- **`resource_group`:** tuần tự hóa deployment tới cùng môi trường.
- **Artifact/image theo commit SHA:** bảo đảm deployment sử dụng đúng phiên bản đã được kiểm thử và phê duyệt.

Ví dụ pipeline:

```yaml
stages:
  - test
  - package
  - deploy

unit_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test

package_release:
  stage: package
  image: alpine:3.21
  script:
    - ./scripts/package-release.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

deploy_production:
  stage: deploy
  image: alpine:3.21
  tags:
    - production-deploy
  resource_group: production
  script:
    - ./scripts/deploy.sh production dist/
  environment:
    name: production
    url: https://app.example.com
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Trong ví dụ, `rules` chỉ đưa deploy job vào pipeline trên nhánh mặc định. Protected environment vẫn kiểm tra quyền deploy và approval rules khi job nhắm tới `production`. Runner tag chọn runner có khả năng triển khai, còn `resource_group` tránh các deployment chồng lấn.

Không đưa password, private key hoặc deploy token vào YAML hay artifact. Lưu secret trong CI/CD variables được bảo vệ hoặc secret manager phù hợp; chỉ cấp cho job và environment cần dùng. Approval không thay thế kiểm soát secret: người có quyền chạy deployment job vẫn cần credential được cấp đúng phạm vi.

## 11. Quản lý Protected environments bằng API

Ngoài UI, GitLab có Protected environments API để tạo, liệt kê và cập nhật quyền của environment. API yêu cầu CI/CD được bật trong project và thuộc Premium/Ultimate.

Một yêu cầu tạo protected environment có dạng:

```bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "production",
    "deploy_access_levels": [
      { "access_level": 40 },
      { "group_id": 12345 }
    ],
    "approval_rules": [
      {
        "group_id": 67890,
        "required_approvals": 1
      }
    ]
  }' \
  "https://gitlab.example.com/api/v4/projects/PROJECT_ID/protected_environments"
```

Trong ví dụ:

- `name` là tên environment cần bảo vệ.
- `deploy_access_levels` chứa vai trò hoặc nhóm được phép deploy.
- `access_level: 40` đại diện Maintainer access.
- `group_id` là ID của nhóm đã được mời vào project.
- `approval_rules` chứa nhóm approver và số approval cần có.

Các access level thường gặp trong Protected environments API là `30` cho Developer, `40` cho Maintainer và `60` cho Admin. Khi dùng API để cập nhật hoặc xóa một entry đã tồn tại, cần truyền ID của entry tương ứng; thao tác xóa dùng `_destroy: true` theo API schema. Không dùng token cá nhân trực tiếp trong repository; hãy truyền token qua biến môi trường an toàn và chỉ cấp quyền API tối thiểu cần thiết.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy environment trong Protected environments | Job chưa tạo environment hoặc tên environment không đúng | Kiểm tra `environment.name` và lịch sử pipeline |
| Người dùng không thể deploy | Không nằm trong Allowed to deploy hoặc group chưa được mời vào project | Kiểm tra role, user/group membership và group sharing |
| Approver không xuất hiện trong danh sách | User thiếu role phù hợp hoặc group chưa được mời | Kiểm tra quyền project và danh sách invited groups |
| Thành viên nhóm kế thừa không thể approve | Group inheritance chưa bật | Kiểm tra Enable group inheritance |
| Deployment vẫn blocked sau một approval | Còn approval rule khác chưa đủ số lượng | Xem trạng thái từng rule và số approval còn thiếu |
| Một người không thể đóng góp hai approval | GitLab chỉ cho một approval mỗi user cho một deployment | Bố trí approver khác nhau giữa các nhóm |
| Người kích hoạt pipeline không approve được | Self-approval bị tắt theo mặc định | Kiểm tra người trigger và Approval options |
| Job vẫn chưa chạy sau khi đủ approval | Approval không tự động chạy deployment job | Người có quyền chọn Run job |
| Job deploy tới môi trường khác vẫn chạy | Tên environment trong job không khớp protected environment | So sánh `environment.name` chính xác |
| API trả về `403 Forbidden` | CI/CD bị tắt hoặc token/người gọi không đủ quyền | Kiểm tra CI/CD project setting và quyền API |
| Không thể protect/unprotect environment | Người thao tác không có Maintainer hoặc Owner | Kiểm tra project role |

Khi xử lý sự cố, kiểm tra theo thứ tự: job có khai báo environment đúng không, environment đã được protect chưa, user có quyền deploy không, approver có đủ điều kiện không, từng approval rule đã đạt chưa, và cuối cùng job đã được người có quyền chạy thủ công chưa.

## 13. Bài thực hành: bảo vệ production bằng approval rules

Thực hiện trên project thử nghiệm hoặc một environment staging trước khi áp dụng production.

**Bước 1 — Tạo deployment job.**

Thêm job `deploy_production` vào .gitlab-ci.yml, khai báo `environment.name: production`. Chạy pipeline để GitLab tạo environment.

**Bước 2 — Bảo vệ environment.**

Mở Settings → CI/CD → Protected environments và chọn Protect an environment. Chọn `production` và đặt Allowed to deploy là nhóm Release Managers hoặc Maintainers.

**Bước 3 — Thêm approver.**

Mời nhóm Security và QA vào project. Thêm các nhóm vào Approvers và tạo approval rule yêu cầu một approval từ mỗi nhóm.

**Bước 4 — Kiểm tra quyền nhóm.**

Dùng một thành viên trực tiếp và một thành viên kế thừa của nhóm để kiểm tra quyền. Quan sát kết quả trước và sau khi bật group inheritance.

**Bước 5 — Tạo pipeline deployment.**

Chạy pipeline trên nhánh được phép. Xác nhận deployment job bị blocked và hiển thị các approval rules cần hoàn tất.

**Bước 6 — Thử self-approval.**

Kích hoạt pipeline bằng một tài khoản approver. Xác nhận tài khoản đó không thể tự approve theo mặc định. Kiểm tra tùy chọn Allow pipeline triggerer to approve deployment trong project thử nghiệm.

**Bước 7 — Phê duyệt và chạy job.**

Đăng nhập bằng các approver khác nhau, approve từng rule và ghi comment. Sau khi đủ approval, dùng tài khoản có quyền deploy chọn Run job. Xác nhận deployment hoàn tất.

**Bước 8 — Thử reject.**

Tạo deployment khác và reject từ một approver. Quan sát trạng thái blocked/rejected và ghi lại lý do. Sau đó tạo deployment mới theo quy trình đã sửa.

**Bước 9 — Kiểm tra lịch sử.**

Mở deployment status badge, kiểm tra approver đủ điều kiện, số approval, người đã phê duyệt và lịch sử quyết định.

Khi hoàn thành, người học cần giải thích được:

1. Protected environment khác protected branch ở phạm vi bảo vệ nào?
2. `Allowed to deploy` khác `Approvers` như thế nào?
3. Vì sao deployment job phải khai báo đúng `environment.name`?
4. GitLab xử lý nhiều approval rules như thế nào?
5. Vì sao cùng một người không thể cung cấp hai approval cho cùng deployment?
6. Vì sao người trigger pipeline không tự approve được theo mặc định?
7. Sau khi đủ approval, vì sao vẫn cần thao tác Run job?
8. Vì sao approval không thay thế protected variables, runner restrictions và branch protection?

## 14. Nguyên tắc thiết kế

Hãy định nghĩa rõ environment production, nhóm được phép deploy và nhóm có quyền phê duyệt. Giữ danh sách approver đủ người để deployment không bị mắc kẹt khi có thành viên vắng mặt. Nếu dùng nhiều approval rules, hãy chọn các nhóm có thành viên đủ độc lập và đặt số approval phù hợp với số người có thể thực sự phê duyệt.

Dùng protected branch/tag để kiểm soát mã nguồn, protected environment để kiểm soát đích triển khai, approval rules để phân tách người triển khai và người phê duyệt. Bảo vệ secret, chọn runner phù hợp, tuần tự hóa deployment và lưu lại lý do phê duyệt. Kiểm thử quy trình trên staging trước khi áp dụng cho production.

## 15. Kết luận

Protected environment giới hạn ai được phép triển khai tới một environment cụ thể. Deployment approvals bổ sung bước phê duyệt theo vai trò, người dùng hoặc nhóm; mọi approval rule được cấu hình phải đạt yêu cầu trước khi deployment có thể tiếp tục.

Quy trình còn có bước Run job sau khi đủ approval; approve không tự khởi chạy deployment. Kết hợp các quyền deploy, approver, protected branches, secrets và runner giúp quy trình phát hành có phân tách trách nhiệm, dễ kiểm tra và phù hợp với chính sách của tổ chức.

## Tài liệu tham khảo

- [GitLab Docs: Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab Docs: Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/)
- [GitLab Docs: Protected environments API](https://docs.gitlab.com/api/protected_environments/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)

