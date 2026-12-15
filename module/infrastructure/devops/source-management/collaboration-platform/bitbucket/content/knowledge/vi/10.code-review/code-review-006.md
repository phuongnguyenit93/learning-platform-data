# Thiết lập người rà soát mặc định ở project và repository trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **default reviewers** (người rà soát mặc định) trong quy trình pull request và code review trên Bitbucket.
2. Phân biệt cấu hình người rà soát ở **project** và **repository**, biết khi nào nên dùng phạm vi chung hoặc quy tắc riêng.
3. Xác định người cần review theo quyền sở hữu mã, chuyên môn, mức độ rủi ro và trách nhiệm thay thế; tránh đặt tên cá nhân thiếu khả năng bàn giao.
4. Cấu hình, kiểm tra và cập nhật default reviewers trong Bitbucket Cloud theo quyền quản trị được cấp.
5. Phân biệt **được tự động đề xuất/thêm vào PR** với **được yêu cầu phê duyệt trước khi merge**; kết hợp merge checks, branch restrictions và Bitbucket Pipelines.
6. Xác minh cấu hình bằng PR thử nghiệm, xử lý tình huống người review bị thiếu quyền, trùng lặp hoặc đã rời nhóm.

Bài thuộc chương **Rà soát mã** của mô-đun **COLLABORATION_BITBUCKET**. Trong tổ chức cộng tác phát triển trên Bitbucket, workspace, project và repository giúp xác định phạm vi mã, còn branch, pull request và code review cung cấp luồng đưa thay đổi vào nhánh chính. Thiết lập đúng người rà soát mặc định giúp phản hồi nhanh hơn và làm rõ trách nhiệm, nhưng cần kết hợp phân quyền, merge checks, CI/CD, webhook, runner và quy tắc bảo mật để việc phát hành được kiểm soát.

> **Phạm vi:** Hướng dẫn tập trung vào **Bitbucket Cloud**. Đường dẫn menu, khả năng đặt default reviewers ở cấp project, cấu hình theo nhánh và các điều kiện merge có thể thay đổi theo gói, quyền tài khoản và phiên bản giao diện; Bitbucket Data Center có thể khác. Tên người, nhóm, project và repository trong ví dụ đều giả định. Không tự mở rộng quyền hoặc thay đổi chính sách production khi chưa được ủy quyền.

## 1. Người rà soát mặc định là gì?

Trong pull request (PR), tác giả đề nghị đưa thay đổi từ **source branch** vào **destination branch**. Reviewer đọc diff, đánh giá yêu cầu, đặt câu hỏi, góp ý và xác nhận thay đổi theo quy trình nhóm. Người quản trị có thể đặt **default reviewers** để những người phù hợp được đưa vào danh sách reviewer khi tạo PR, thay vì tác giả phải nhớ và chọn tay từng lần.

Ví dụ, mọi PR hướng vào repository `checkout-api` có thể cần các maintainer của nhóm Checkout đọc. Nếu người tạo PR quên chọn reviewer, rủi ro là thay đổi bị bỏ sót hoặc chậm xử lý. Cấu hình mặc định giúp chuẩn hóa điểm bắt đầu.

**Default reviewer không tự đồng nghĩa với “người bắt buộc phải approve”.** Việc được thêm vào danh sách reviewer, việc có quyền gửi approval, và việc hệ thống **chặn merge** đến khi đủ approval là ba chuyện khác nhau.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Default reviewers** | Ai thường nên được mời xem PR? | Tech lead và maintainer Checkout. |
| **Reviewer được chọn trong PR** | PR hiện tại đã mời ai tham gia? | Lan, Bình. |
| **Review / approval** | Người review đã đọc và đưa ra đánh giá gì? | Lan comment, Bình approve. |
| **Merge checks** | Điều kiện nào phải thỏa để được merge, có bị cưỡng chế không? | Cần đủ số phê duyệt và kết quả build theo chính sách. |
| **Branch restrictions** | Ai được push hoặc merge nhánh đích? | Chỉ người được cấp quyền thao tác trên `main`. |
| **Pipelines / build status** | Mã đề nghị merge đã qua bước kiểm tra tự động nào? | Unit test và lint xanh trên commit PR. |

Một PR có thể có reviewer mặc định nhưng chưa được ai đọc. Ngược lại, một PR có đủ comment/approval mà pipeline vẫn lỗi hoặc nhánh đích bị hạn chế quyền thì chưa chắc được merge.

### 1.1. Luồng minh họa

```mermaid
flowchart TD
    A["Developer push feature branch"] --> B["Tạo PR đến repository đích"]
    B --> C["Default reviewers của project/repository<br/>được áp dụng theo cấu hình"]
    C --> D["Kiểm tra danh sách reviewer<br/>và bổ sung chuyên gia nếu cần"]
    D --> E["Review diff, trao đổi và chỉnh sửa"]
    E --> F["CI / Bitbucket Pipelines báo kết quả"]
    F --> G{"Merge checks và quyền merge đạt?"}
    G -- "Chưa" --> H["Bổ sung test, review<br/>hoặc giải quyết xung đột"]
    H --> E
    G -- "Đạt" --> I["Merge theo chính sách"]
```

Đây là sơ đồ nghiệp vụ: cấu hình nào thực sự thêm người, điều kiện merge nào thực sự được cưỡng chế và cách hệ thống xử lý PR sau mỗi lần push cần được kiểm chứng tại workspace thực tế.

## 2. Phân biệt cấp project và cấp repository

### 2.1. Cấu trúc tài nguyên

Giả sử một workspace có hai project và bốn repository:

```text
Workspace: acme-engineering
├── Project: COMMERCE
│   ├── checkout-api
│   └── catalog-web
└── Project: PLATFORM
    ├── ci-templates
    └── infra-modules
```

Các project nhóm repository theo miền nghiệp vụ hoặc năng lực kỹ thuật. Người review cho **toàn bộ COMMERCE** có thể khác người chỉ am hiểu **checkout-api**.

### 2.2. Reviewer mặc định cấp project

Cấu hình ở **project** phù hợp khi nhiều repository trong cùng project có **một nhóm reviewer chung**, chẳng hạn người phụ trách kiến trúc Commerce:

- Tạo điểm bắt đầu nhất quán cho nhiều repository.
- Tránh phải lặp danh sách chung trên từng repo khi nền tảng hỗ trợ cấu hình này.
- Dễ bảo trì các thay đổi trách nhiệm mang tính project.
- Có thể gây quá tải nếu mời mọi người cho cả những PR không liên quan chuyên môn.

**Điều kiện quan trọng:** Cần xác minh Bitbucket Cloud của tổ chức có hiển thị và cho phép sử dụng mục **Default reviewers** tại **Project settings** hay không. Nếu không có tính năng ở cấp project trong cấu hình hiện tại, không suy đoán cách tạo quyền này bằng cách chỉnh một repository hoặc một file bất kỳ.

### 2.3. Reviewer mặc định cấp repository

Cấu hình ở **repository** phù hợp khi repo có người chịu trách nhiệm kỹ thuật riêng:

- `checkout-api`: reviewer am hiểu API, nghiệp vụ thanh toán/đơn hàng.
- `catalog-web`: reviewer hiểu UI, accessibility và tương tác với catalog.
- `ci-templates`: reviewer chuyên Bitbucket Pipelines, runner và quyền triển khai.
- `infra-modules`: reviewer am hiểu IaC, network và thay đổi có thể ảnh hưởng hạ tầng.

Trong Bitbucket Cloud, có thể tìm phần **Default reviewers** trong **Repository settings** với tài khoản có quyền phù hợp. Khi tạo PR, cần xác minh người đã được đề xuất/thêm có đúng như mong đợi không.

### 2.4. Phạm vi nào nên quản lý nội dung nào?

| Tiêu chí | Project | Repository |
| --- | --- | --- |
| Mục tiêu | Áp dụng hướng dẫn chung cho nhiều repo | Phù hợp chuyên môn và ownership cụ thể |
| Ví dụ | Nhóm kiến trúc Commerce được mời xem thay đổi trong project | Maintainer Checkout được mời với `checkout-api` |
| Ưu điểm | Nhất quán, giảm lặp cấu hình khi được hỗ trợ | Chính xác, hạn chế người không liên quan |
| Rủi ro | Dễ tạo quá nhiều thông báo hoặc thiếu chuyên môn sâu | Có thể bỏ quên repo mới hoặc thay người chậm |
| Chủ thể bảo trì | Người có quyền quản trị project phù hợp | Người có quyền quản trị repository phù hợp |
| Kiểm thử | Mở PR thử vào nhiều repo khác nhau | Mở PR thử vào repo đó |

**Không tự giả định quy tắc ưu tiên** kiểu “repository luôn ghi đè project” hoặc “luôn lấy hợp nhất tất cả reviewer”. Khi cả hai cấp có cài đặt, hãy kiểm tra hiệu quả thực tế bằng PR mới vào repository đích, vì kết quả phụ thuộc hành vi của tính năng và loại cấu hình đang dùng.

### 2.5. Default reviewers khác với nhóm quyền

Một nhóm như `bb-checkout-maintainers` có thể dùng để **quản lý quyền truy cập**, nhưng tên nhóm không tự động làm mọi thành viên thành reviewer. Tính năng có cho chọn một nhóm hay chỉ tài khoản cá nhân trong danh sách default reviewers cần xác minh theo giao diện và gói dịch vụ.

Do đó nên quản lý hai lớp riêng:

1. **Danh sách vai trò cần review** trong quy trình nội bộ: người phụ trách kỹ thuật, reviewer dự phòng, người kiểm tra bảo mật.
2. **Danh sách danh tính thực được Bitbucket thêm vào PR**: tài khoản mà tính năng default reviewers hiện hỗ trợ.

Khi người phụ trách thay đổi, phải cập nhật cả ownership record lẫn các cài đặt Bitbucket có tham chiếu tài khoản cũ.

## 3. Thiết kế danh sách reviewer dựa trên trách nhiệm

Không nên chọn reviewer chỉ vì họ có quyền Admin, xuất hiện trong project hoặc có thâm niên. Người review cần **đủ kiến thức, thời gian và quyền xem diff**, đồng thời biết khi nào cần hỏi chuyên gia khác.

### 3.1. Ma trận reviewer minh họa

| Thay đổi | Reviewer thường trực | Người cần tham vấn khi có rủi ro | Dấu hiệu cần kiểm tra |
| --- | --- | --- | --- |
| API đơn hàng trong `checkout-api` | Maintainer Checkout | Owner API contract / QA | Tương thích client, test biên |
| Tính giá/chiết khấu | Maintainer Checkout | Đại diện nghiệp vụ Finance/Product | Tính đúng và tác động dữ liệu |
| UI `catalog-web` | Maintainer Catalog | UX/Accessibility | Ảnh trước/sau, test giao diện |
| File `bitbucket-pipelines.yml` | CI/CD maintainer | Security / Platform | Trigger, secret, runner, deploy |
| Webhook hoặc tích hợp ngoài | Maintainer dịch vụ | Owner hệ thống nhận webhook | Payload, xác thực, xử lý lỗi |
| IaC và cấu hình production | Platform maintainer | Security / On-call | Diff hạ tầng, rollback và kiểm thử |
| Tài liệu README nhỏ | Maintainer repo | Người dùng tài liệu nếu cần | Độ chính xác, liên kết |

Ma trận trên là **quy ước tổ chức**, không phải tính năng tự động định tuyến reviewer theo đường dẫn file. Nếu muốn tự động chọn người dựa trên đường dẫn, nhánh hoặc loại thay đổi, phải xác minh sản phẩm/tích hợp đang dùng hỗ trợ quy tắc đó hay không; không coi default reviewers thông thường là bộ máy phân tích nội dung PR.

### 3.2. Nguyên tắc chọn reviewer

1. **Gắn với chủ sở hữu:** Người am hiểu module và chịu trách nhiệm bảo trì nên nằm trong vòng review.
2. **Tách tác giả và người kiểm tra:** Không coi approval của chính tác giả là kiểm tra độc lập.
3. **Có người dự phòng:** Khi reviewer chính nghỉ/vắng, PR vẫn có người được ủy quyền để review.
4. **Tránh tất cả mọi người cho mọi PR:** Nhiều reviewer được đề xuất không đồng nghĩa chất lượng tăng; có thể dẫn đến tâm lý “ai đó sẽ xem”.
5. **Theo mức rủi ro:** Một PR đổi hướng dẫn nhỏ có thể cần ít reviewer hơn PR đổi quyền deploy, schema hoặc hạ tầng.
6. **Chú ý giờ và năng lực làm việc:** Reviewer được thêm nhưng không có thời gian khiến hàng đợi PR kéo dài.
7. **Dễ bàn giao:** Khi người thay đổi vai trò, phải rà soát mọi project/repo và PR đang chờ liên quan.

### 3.3. Trách nhiệm của vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| **Tác giả PR** | Chọn đúng source/destination, trình bày mục đích và test, bảo đảm reviewer phù hợp được mời. |
| **Reviewer** | Đọc diff, kiểm tra logic/rủi ro/test, phản hồi cụ thể và phê duyệt chỉ khi đủ cơ sở. |
| **Repository maintainer** | Giữ danh sách default reviewers hợp lý, xác minh cấu hình và vòng đời reviewer. |
| **Project administrator** | Phối hợp cấu hình ở project nếu có và được cấp quyền, tránh xung đột với quyền repo. |
| **Security / CI/CD owner** | Đánh giá thay đổi nhạy cảm về secret, token, pipeline, runner, webhook, deployment. |
| **Service owner** | Chấp thuận mức kiểm soát rủi ro và cơ chế escalation khi reviewer không đáp ứng. |

**Quản trị viên cấu hình không nhất thiết là reviewer tốt nhất.** Một người có quyền chỉnh Default reviewers không đồng nghĩa họ nên duyệt mọi PR hoặc được bypass merge checks.

## 4. Điều kiện chuẩn bị trước khi thay đổi cài đặt

Trước khi thao tác trong Bitbucket Cloud, hoàn thành kiểm tra:

- Đang ở **workspace/project/repository đúng**, không phải một fork hoặc repo sandbox có tên gần giống.
- Repo cần có nhánh mặc định rõ ràng như `main`; đã biết nguồn PR thường hướng vào nhánh nào.
- Có danh sách người review phù hợp và người dự phòng, đã trao đổi trách nhiệm.
- Reviewer có tài khoản Bitbucket đang hoạt động và **quyền truy cập đủ để tham gia review** theo cấu hình sản phẩm.
- Tài khoản thực hiện có **quyền quản trị ở cấp được sửa**. Repository admin không mặc nhiên sửa được thiết lập ở project.
- Đã biết branch restrictions, merge checks và chính sách approval hiện tại; tránh nhầm cấu hình người được mời với yêu cầu bắt buộc.
- Có repository/nhánh demo để xác minh tác động mà không gây sự kiện CI/CD production ngoài ý muốn.

### 4.1. Ghi nhận cấu hình hiện tại

| Mục | Ví dụ cần ghi |
| --- | --- |
| Workspace | `acme-engineering` |
| Project | `COMMERCE` |
| Repository đích | `checkout-api` |
| Nhánh đích | `main` |
| Default reviewers project | Danh sách quan sát được / “chưa cấu hình” / “không có tùy chọn” |
| Default reviewers repo | Danh sách quan sát được / “chưa cấu hình” |
| Merge checks | Kiểm tra số lượng approval/build có được bật và cưỡng chế không |
| Người phê duyệt thay đổi | Service owner / người quản trị được ủy quyền |
| Kênh liên hệ | Nhóm Checkout, đầu mối dự phòng |

Đừng suy từ danh sách reviewer của **một PR cũ** ra cấu hình mặc định hiện tại: PR có thể đã được tác giả thêm/xóa reviewer thủ công, và cấu hình có thể đã thay đổi từ khi PR được tạo.

## 5. Thiết lập default reviewers tại project

### 5.1. Khi nào dùng cấp project?

Giả sử hai repo `checkout-api` và `catalog-web` cùng tuân theo quy tắc review của project `COMMERCE`. Nhóm muốn mời một hoặc hai người có nhiệm vụ điều phối chất lượng sản phẩm cho mọi PR, ngoài reviewer kỹ thuật ở từng repo.

Nếu Bitbucket Cloud của bạn **có khả năng cấu hình project-level default reviewers**, có thể quản lý nhóm người chung ở cấp project. Cần đánh giá rủi ro thông báo nhiều, vì người review ở project có thể không có đủ ngữ cảnh của từng module.

### 5.2. Các bước cấu hình trên giao diện

1. Truy cập Bitbucket Cloud và mở **workspace** đúng.
2. Chọn **project `COMMERCE`** trong danh sách Projects.
3. Tìm **Project settings** rồi tìm mục **Default reviewers** hoặc tùy chọn tương ứng theo phiên bản hiện hành.
4. Nếu mục này tồn tại, xác định có cần quyền quản trị project và liệu cấu hình áp dụng cho những repository nào.
5. Chọn **các danh tính reviewer được phê duyệt** và lưu bằng thao tác do giao diện cung cấp.
6. Mở lại trang để xác nhận danh sách được lưu. Ghi rõ ngày, người thực hiện, người phê duyệt.
7. Mở một **PR thử nghiệm mới** vào `checkout-api` và một PR mới vào `catalog-web`, ghi lại reviewer thực sự được thêm/gợi ý, sau đó đóng PR thử theo quy định.

**Nếu không thấy tùy chọn:** Không kết luận quyền Admin repo đã đủ; hãy xác minh gói/phiên bản, quyền project và tài liệu quản trị hiện hành. Nếu product không hỗ trợ cấu hình này trong môi trường của bạn, duy trì chính sách chung ở tài liệu quản trị và đặt default reviewers ở từng repository được phép.

### 5.3. Tránh ba giả định sai

- **“Mọi thay đổi project sẽ tự áp vào PR đã mở.”** Không nên giả định: một PR đang mở có trạng thái reviewer riêng. Thử nghiệm trên PR **mới** và rà soát PR tồn đọng nếu cần.
- **“Project reviewers có nghĩa mọi người trong project đều có thể approve.”** Không; quyền tham gia review phụ thuộc tài khoản và quyền truy cập cụ thể.
- **“Project reviewers tự động được yêu cầu approve.”** Không; yêu cầu approval thuộc lớp merge checks/quy tắc kiểm soát riêng.

## 6. Thiết lập default reviewers tại repository

### 6.1. Cấu hình cơ bản

Ví dụ repo `checkout-api` cần mời maintainer chuyên trách:

1. Mở `acme-engineering/checkout-api`.
2. Vào **Repository settings** với tài khoản có quyền phù hợp.
3. Tìm **Default reviewers** (vị trí/tên mục có thể thay đổi).
4. Xem danh sách reviewer hiện có và xác minh họ vẫn còn phụ trách repo.
5. Bổ sung hoặc thay đổi các tài khoản reviewer được phép theo ownership record.
6. Lưu và xác nhận cấu hình mới.
7. Tạo PR demo đến `main` để kiểm tra ai thực sự được thêm; không chỉ tin vào việc nút Save báo thành công.

Trong repo khác, ví dụ `ci-templates`, danh sách cần những người hiểu Pipelines và runner. Không sao chép máy móc toàn bộ reviewer của `checkout-api` sang repo hạ tầng nếu nhiệm vụ khác.

### 6.2. Cấp repository khác cấp project

Nếu project đã có cấu hình reviewer chung và repo còn có người riêng, hãy **kiểm chứng cả hai cấp trong một PR mới**:

| Tình huống | Điều cần làm |
| --- | --- |
| Reviewer chung của project và reviewer riêng repo đều xuất hiện | Kiểm tra số người hợp lý, loại trùng hoặc quá tải theo hành vi/công cụ đang dùng. |
| Chỉ reviewer riêng repo xuất hiện | Xác minh tính năng/điều kiện áp dụng cấu hình ở project, quyền và nhánh đích. |
| Chỉ reviewer project xuất hiện | Kiểm tra repo settings đã lưu, quyền người review và các điều kiện chọn reviewer. |
| Không reviewer nào xuất hiện | Kiểm tra PR mới, repo đích, quyền truy cập, tính năng và bản ghi cấu hình. |

Không đưa ra kết luận “một cấp ghi đè cấp kia” chỉ dựa trên tên menu hoặc bảng cấu hình. **Kết quả của PR mới** là bằng chứng trực tiếp cho môi trường cụ thể.

### 6.3. Chọn người review theo thay đổi lớn

Một PR ở `checkout-api` có thể đồng thời sửa `bitbucket-pipelines.yml`, endpoint API và cấu hình deployment. Default reviewers ở repo tạo danh sách nền, nhưng **tác giả PR vẫn phải bổ sung người có chuyên môn bảo mật/CI/CD** theo chính sách.

Nếu chính sách yêu cầu một vai trò cụ thể phải phê duyệt, cần xem khả năng cấu hình **merge checks/required reviewer rules** hoặc cơ chế phê duyệt tương đương do sản phẩm/tổ chức hỗ trợ. Không coi việc tác giả tự thêm reviewer là bảo đảm họ đã tham gia.

## 7. Kiểm chứng bằng pull request thử nghiệm

Cấu hình default reviewers hoàn tất về mặt vận hành **chỉ khi người dùng kiểm tra được nó hoạt động**.

### 7.1. Tạo nhánh thử nghiệm

Trên repository **sandbox có quyền ghi**, dùng nhánh mới để tránh tác động production:

```bash
git status -sb
git remote -v
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c test/default-reviewers
```

Tạo file `reviewer-check.md` bằng trình soạn thảo, nội dung vô hại:

```markdown
# Kiểm tra reviewer mặc định

PR thử nghiệm xác minh danh sách reviewer được đề xuất
khi tạo PR vào nhánh main.
```

Sau đó:

```bash
git add reviewer-check.md
git diff --cached
git commit -m "test: verify default reviewers setup"
git push -u origin test/default-reviewers
```

Các lệnh giả định repo dùng nhánh `main` và có file đã được tạo. Nếu tính năng branch restrictions không cho phép push/tạo nhánh, không bypass: dùng sandbox hoặc nhờ maintainer thực hiện.

### 7.2. Mở PR trong Bitbucket

1. Trong repository sandbox, chọn **Create pull request**.
2. Xác minh **source repository + branch** là `test/default-reviewers` và **destination repository + branch** là `main`.
3. Xem danh sách reviewer tự động được thêm hoặc gợi ý.
4. Ghi lại reviewer nào thuộc cấu hình project, reviewer nào thuộc repo (nếu có thể đối chiếu).
5. Đối chiếu quyền của họ và người thay thế nếu một reviewer vắng mặt.
6. Thêm reviewer chuyên môn thủ công **chỉ khi mục đích test yêu cầu** và ghi rõ đó là thay đổi thủ công, không phải do default reviewers.
7. Lưu PR thử; quan sát danh sách reviewer, trạng thái review và các kiểm tra hiện hành. Không merge vào nhánh thật chỉ để “thử cho đủ”.

**Chú ý khi đo lường:** Danh sách reviewer ở màn hình tạo PR và danh sách đã lưu trên PR đều có giá trị; nếu bạn sửa thủ công trước khi tạo, phải phân biệt người mặc định với người được tác giả thêm/xóa.

### 7.3. Bảng nghiệm thu

| Kiểm tra | Kết quả cần có |
| --- | --- |
| Đúng phạm vi | PR đang trỏ đến đúng repository và branch đích. |
| Project reviewer | Được đề xuất/thêm nếu cấu hình project hiện có và được áp dụng. |
| Repository reviewer | Được đề xuất/thêm theo cấu hình repository hiện hành. |
| Quyền xem PR | Reviewer có thể mở diff bằng tài khoản của chính mình. |
| Cơ chế phê duyệt | Thấy rõ ai đã approve và điều kiện nào (nếu có) đang chặn merge. |
| Pipeline | Nếu có CI, trạng thái build gắn với commit PR phù hợp. |
| Dọn bài test | PR và branch thử được xử lý theo quy định, không xóa nhầm nhánh dùng chung. |

Nếu một người không có quyền mở diff của repository private, việc tên họ xuất hiện trên PR **chưa giúp review xảy ra**. Phải sửa quyền theo chính sách hoặc chọn reviewer khác được phép; không gửi mã sang kênh không được ủy quyền.

### 7.4. Khi PR phát sinh từ fork

Với PR từ fork, source và destination có thể thuộc hai repository khác nhau. Cấu hình nào áp dụng thường liên quan **repository đích nhận thay đổi**, nhưng phải kiểm tra hành vi thực tế của Bitbucket Cloud trong trường hợp cross-repository PR.

Trước khi thử, xác minh:

- Fork có được phép theo chính sách dữ liệu của workspace không?
- Người được mời có quyền xem diff và repository đích không?
- Những điều kiện review/merge nào áp dụng ở destination branch?
- CI/Pipelines có giới hạn quyền hoặc secret đối với PR từ fork không?

Không để giả định về default reviewers dẫn tới việc công khai fork mã nội bộ hoặc cấp thêm quyền cho người không được phép.

## 8. Reviewer mặc định và merge checks: hai cơ chế khác nhau

### 8.1. Ví dụ cần hiểu đúng

Giả sử `checkout-api` có default reviewers là Lan và Bình. Tác giả mở PR, Bitbucket thêm họ vào danh sách. PR đã được Lan comment nhưng Bình chưa đọc.

Nếu repository **không có merge check yêu cầu approval** hoặc cấu hình chỉ cảnh báo, việc có hai reviewer trong danh sách **không bảo đảm** merge bị chặn. Người có quyền merge vẫn có thể thực hiện tùy branch restrictions và các điều kiện khác.

Muốn bảo đảm luồng phê duyệt theo chính sách, quản trị viên cần xác minh:

1. Các **merge checks** nào có sẵn trong gói dịch vụ.
2. Có quy tắc về **số lượng approval tối thiểu** hoặc loại phê duyệt được phép cấu hình không.
3. Điều kiện đó được **cưỡng chế** hay chỉ hiển thị cảnh báo.
4. Các vai trò hoặc quyền **bypass** có được kiểm soát không.
5. Các điều kiện có áp dụng cho PR đích `main` đúng như dự kiến không.

**Số lượng approval không đồng nghĩa danh tính reviewer đúng.** Nếu cần Security review khi thay đổi secret/runner, chỉ yêu cầu “ít nhất một approval” không tự đảm bảo approval đó đến từ Security. Phải có chính sách, khả năng cấu hình chuyên biệt hoặc kiểm soát bổ sung và thử nghiệm hiệu lực.

### 8.2. Bảng so sánh

| Cơ chế | Thiết lập gì? | Có tự chứng minh PR an toàn không? |
| --- | --- | --- |
| **Default reviewers** | Danh sách người được mời/thêm khi tạo PR | Không |
| **Minimum approvals** (nếu hỗ trợ/cưỡng chế) | Số approval cần để merge | Không; cần xem chất lượng approval và phạm vi. |
| **Required reviewers** (nếu tính năng được hỗ trợ) | Vai trò/người cần review theo chính sách | Không; vẫn phải đánh giá nội dung. |
| **Branch restrictions** | Quyền thao tác trên branch | Không; là lớp giới hạn quyền. |
| **Build/CI merge checks** | Điều kiện trạng thái kiểm tra | Không; test chỉ bao phủ những gì được chạy. |
| **Owner approval ngoài hệ thống** | Quyết định chấp nhận rủi ro của người chịu trách nhiệm | Cần lưu bằng chứng và thực thi theo quy trình. |

Không nên bật/tắt merge checks tùy tiện trong lúc kiểm thử default reviewers. Hai nhóm cài đặt phục vụ các mục đích riêng và có thể ảnh hưởng tới quá trình phát hành.

### 8.3. Đừng biến mặc định thành nút thắt

Chọn quá nhiều default reviewers có thể làm hàng đợi PR kéo dài, nhưng giảm quá ít lại có nguy cơ bỏ sót miền nghiệp vụ. Cách cân bằng:

- Danh sách mặc định **đủ nhỏ** và gần với owner thực tế.
- Có reviewer dự phòng và cơ chế chuyển giao khi người chính vắng mặt.
- PR rủi ro cao bổ sung người review đặc biệt theo checklist.
- Theo dõi **thời gian phản hồi review** và PR bị treo, thay vì chỉ đếm số tài khoản được thêm.
- Thường xuyên rà soát reviewer mặc định cùng với quyền repository và ownership.

## 9. Liên hệ với Pipelines, webhook, runner và bảo mật

### 9.1. Reviewer là người, CI là bằng chứng tự động

Bitbucket Pipelines chạy test/build theo cấu hình. Reviewer có thể xác minh:

- File `bitbucket-pipelines.yml` có thay đổi không?
- Pipeline nào chạy khi push vào branch hoặc mở PR?
- Run có gắn với đúng commit của PR không?
- Những job quan trọng có thực sự chạy và đạt kết quả không?
- Các bước triển khai có sử dụng quyền đặc biệt, secret, runner hay môi trường production không?

Reviewer mặc định phù hợp không miễn cho tác giả ghi rõ bằng chứng test. **CI xanh không chứng minh đã có review độc lập**, cũng như approval không bảo đảm tất cả test đều đạt.

### 9.2. PR thay đổi webhook hoặc runner

Một PR trong `ci-templates` có thể đổi trigger, callback hoặc script của runner. Reviewer kỹ thuật chung của project chưa chắc hiểu hậu quả khi webhook xử lý sự kiện nhiều lần, token bị lộ hoặc runner có quyền mạng quá rộng.

Khi gặp thay đổi như vậy:

1. Bổ sung đúng owner của CI/CD hoặc Security nếu quy trình yêu cầu.
2. Kiểm tra config/secret **theo nguyên tắc không lộ giá trị**.
3. Ghi kết quả thử trên môi trường được phép và plan rollback.
4. Đối chiếu quyền triển khai, branch restrictions và merge checks.
5. Không tắt merge checks hay chia sẻ token để “đẩy PR qua nhanh”.

### 9.3. Phân quyền reviewer

Quyền **Read/Write/Admin** tại workspace, project hoặc repository và quyền thao tác PR cần được xem riêng. Nếu người được chọn mặc định không thể xem repository private hoặc thao tác review theo chính sách, hãy sửa nguồn quyền hợp lệ hoặc thay người; không cho họ mật khẩu hoặc SSH key của người khác.

Một người có quyền quản trị rộng chưa chắc nên làm reviewer cho mọi repo. Mục tiêu của danh sách mặc định là **đúng chuyên môn**, không phải gom mọi quyền vào một người.

## 10. Bảo trì danh sách và bàn giao khi nhân sự thay đổi

### 10.1. Khi reviewer rời nhóm

Giả sử Bình chuyển sang dự án khác nhưng vẫn đang là default reviewer của `checkout-api`. Nếu chỉ sửa ownership record mà không kiểm tra Bitbucket:

- PR mới có thể tiếp tục mời Bình, gây chậm phản hồi.
- Bình có thể không còn quyền xem repo và không thể hoàn tất review.
- PR đang mở vẫn có thể giữ Bình trong danh sách dù cấu hình mặc định đã thay đổi.
- Nhóm dễ tưởng rằng PR “đã giao cho reviewer” nhưng thực tế không ai chịu trách nhiệm.

Quy trình bảo trì:

1. Service owner xác nhận người thay thế, ví dụ Mai.
2. Quản trị viên kiểm tra tất cả **project và repository** nơi Bình được cấu hình mặc định.
3. Cập nhật danh sách tại đúng cấp và kiểm tra quyền của Mai.
4. Mở PR mới thử cấu hình; rà soát **PR đang mở** để chuyển reviewer nếu cần.
5. Thông báo kênh nhóm, cập nhật ownership/runbook.
6. Rà soát quyền của Bình tại repo/project và tài khoản tích hợp liên quan nếu vai trò thay đổi.
7. Ghi thời điểm, người thực hiện và kết quả xác minh.

### 10.2. Nguyên tắc rà soát định kỳ

Có thể kiểm tra trong kỳ vận hành/quý hoặc khi có thay đổi tổ chức:

| Câu hỏi | Dấu hiệu cần xử lý |
| --- | --- |
| Người được thêm mặc định có còn phụ trách repo không? | Tài khoản nghỉ việc, chuyển nhóm, không còn quyền truy cập. |
| Có reviewer dự phòng không? | Chỉ một người được mời, PR treo khi họ vắng mặt. |
| Cấu hình project có làm repo bị mời quá nhiều người không? | PR nhỏ vẫn ping nhiều nhóm không liên quan. |
| Reviewer có đủ chuyên môn và thời gian không? | PR tích tụ, trả lời chậm, phản hồi không đi vào logic. |
| Merge checks đang bảo vệ `main` đúng không? | Có thể merge dù thiếu approval theo chính sách hoặc build thất bại. |
| CI/CD reviewer có thấy thay đổi Pipelines/runner không? | Các PR hạ tầng thiếu người hiểu rủi ro vận hành. |
| Có trùng hoặc cấu hình thừa không? | Một người xuất hiện ở nhiều nơi hoặc danh sách khó bảo trì. |

Các phép đo như thời gian đến lần review đầu tiên, số PR treo và số lần reviewer bị thay thủ công có thể hỗ trợ điều chỉnh chính sách, nhưng không nên chấm điểm năng lực cá nhân chỉ từ số comment/approval.

## 11. Tình huống thực tế: phối hợp reviewer ở project và repo

### Bối cảnh

Project `COMMERCE` có hai repository:

- `checkout-api`, owner kỹ thuật là Checkout Engineering.
- `catalog-web`, owner kỹ thuật là Catalog Engineering.

Nhóm muốn review nhất quán toàn project nhưng vẫn đảm bảo chuyên môn. Hai người An và Bình phụ trách kiến trúc Commerce; Lan là maintainer Checkout; Mai là maintainer Catalog.

### 11.1. Thiết kế ban đầu

| Phạm vi | Đối tượng review dự định | Vì sao |
| --- | --- | --- |
| Project `COMMERCE` | An (review chung), Bình (dự phòng) | Kiểm tra tác động giữa các dịch vụ, phù hợp khi tính năng project-level có sẵn. |
| Repo `checkout-api` | Lan | Hiểu API, validation, test backend. |
| Repo `catalog-web` | Mai | Hiểu UI, trạng thái front-end và accessibility. |
| PR đổi `bitbucket-pipelines.yml` | Owner CI/CD bổ sung thủ công/theo chính sách | Kiểm tra runner, secret và deployment. |

Chưa nên cấu hình mọi người ở tất cả repo rồi yêu cầu tất cả approve. Nhóm cần tách **danh sách được đề xuất** với **quy tắc approve thực sự cần**.

### 11.2. Thử nghiệm và phát hiện

Nhóm mở hai PR sandbox:

| PR | Kỳ vọng | Kết quả cần ghi thực tế |
| --- | --- | --- |
| `test/checkout-readme` → `checkout-api:main` | Reviewer project phù hợp và Lan được mời nếu tính năng áp dụng | Danh sách do Bitbucket thực tế thêm |
| `test/catalog-readme` → `catalog-web:main` | Reviewer project phù hợp và Mai được mời nếu tính năng áp dụng | Danh sách do Bitbucket thực tế thêm |

Nếu người thuộc project không xuất hiện, trước tiên xác minh **cấu hình project có thực sự được hỗ trợ và lưu hay không**, thay vì tạo thêm quyền Admin. Nếu cả ba người liên tục bị mời vào mọi PR nhỏ và review trở nên chậm, nhóm có thể giảm reviewer chung và giữ owner repo; thay đổi dựa trên dữ liệu thử nghiệm và trách nhiệm.

### 11.3. Kịch bản thay đổi nhạy cảm

Một PR thứ ba trong `checkout-api` thay đổi validator và pipeline triển khai. Mặc dù Lan được thêm mặc định, tác giả vẫn cần kiểm tra quy định có yêu cầu CI/CD owner và Security review không. Merge checks phải được kiểm chứng trên **nhánh đích và commit hiện tại**. Có thể cần chuyển PR thành draft/chưa sẵn sàng đến khi xử lý xong test, tùy công cụ cho phép.

**Kết luận:** Cấu hình reviewer chung ở project giúp không quên góc nhìn sản phẩm; reviewer riêng ở repo giúp review đúng kỹ thuật. Nhưng **cách áp dụng hai cấp phải được kiểm tra**, và review nhạy cảm vẫn cần điều phối theo rủi ro.

## 12. Khắc phục lỗi và ngộ nhận thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có mục Default reviewers trong Project settings | Gói/giao diện không hỗ trợ hoặc thiếu quyền | Xác minh quyền, tính năng và tài liệu sản phẩm; dùng repo-level nếu cần. |
| Không thấy Repository settings | Tài khoản chỉ có Read/Write hoặc đang ở sai repo | Kiểm tra URL, quyền và nhờ maintainer có quyền. |
| Reviewer đã được lưu nhưng PR cũ không có | PR có trạng thái reviewer riêng; cấu hình mới áp dụng khi tạo PR mới | Tạo PR mới để thử; cập nhật PR cũ thủ công nếu phù hợp. |
| Reviewer không thấy diff repo private | Thiếu quyền repository, tài khoản không còn hoạt động hoặc chọn sai user | Kiểm tra tài khoản và cấp quyền tối thiểu hợp lệ. |
| Reviewer không có chuyên môn | Chọn theo Admin/nhóm chung thay vì ownership | Rà soát ma trận trách nhiệm và người dự phòng. |
| Quá nhiều reviewer trong mỗi PR | Cấu hình nhiều cấp/chọn quá rộng | Kiểm tra actual PR, giảm danh sách nền và bổ sung người theo rủi ro. |
| Reviewer ở project không xuất hiện tại repo đích | Điều kiện tính năng không áp dụng, chưa lưu hoặc hành vi của phiên bản khác | Kiểm tra phạm vi và thử PR mới, tránh suy ra ưu tiên cấu hình. |
| Có 2 default reviewers nhưng PR vẫn merge khi chưa ai approve | Default reviewers không phải merge checks, hoặc check không cưỡng chế | Kiểm tra rules và enforcement trong gói đang dùng. |
| Có approval nhưng merge vẫn bị chặn | Pipeline fail, unresolved tasks, branch restriction hoặc checks khác | Đọc trạng thái PR và giải quyết điều kiện thật, không bypass. |
| Không mời Security khi sửa secret/runner | Chỉ dùng danh sách mặc định repo | Thực hiện checklist reviewer theo rủi ro và chính sách bổ sung. |
| Người nghỉ việc vẫn được mời review | Chưa bảo trì project/repo settings và PR cũ | Cập nhật cấu hình, quyền và danh sách PR tồn đọng. |
| PR từ fork có reviewer khác dự kiến | Source/destination repo hoặc quyền khác | Kiểm tra repository đích và môi trường fork, xác minh trực tiếp. |

### Quy trình chẩn đoán ngắn

1. Kiểm tra **PR đích**: repository nào, project nào, branch nào?
2. Kiểm tra cài đặt default reviewers ở **project và repository** mà bạn được phép xem.
3. Kiểm tra tài khoản được mời còn hoạt động và có quyền review.
4. Tạo PR **mới** trong sandbox để quan sát danh sách do hệ thống thêm.
5. Kiểm tra trạng thái merge checks/branch restrictions **độc lập** với danh sách reviewers.
6. Cập nhật cấu hình tại đúng cấp, kiểm tra lại và ghi bằng chứng.

## 13. Bài thực hành: xây dựng chính sách default reviewers

**Bối cảnh:** Workspace giả định `devops-lab` có project `SHOP` và hai repository private:

- `order-api`: dịch vụ nhận và xử lý đơn hàng.
- `storefront-web`: giao diện web bán hàng.

Người học được giao thiết kế cấu hình review. Nếu có Bitbucket sandbox và quyền admin hợp lệ, có thể thực hiện; nếu không, lập bảng mô phỏng mà không thay đổi tài nguyên thật.

### Phần A — Thiết kế

1. Đề xuất **hai reviewer chung cho project**, gồm một người chính và một người dự phòng.
2. Đề xuất **reviewer kỹ thuật riêng** cho `order-api` và `storefront-web`.
3. Giải thích vì sao maintainer API không nên tự động được coi là người tốt nhất cho mọi thay đổi UI.
4. Đưa ra quy tắc bổ sung reviewer khi PR thay đổi `bitbucket-pipelines.yml`, webhook, runner, quyền triển khai hoặc dữ liệu nhạy cảm.
5. Tách nội dung **ai nên được mời** và **điều kiện cần đạt để merge**.

### Phần B — Kiểm tra cấu hình (nếu được cấp quyền)

1. Mở `SHOP` trong workspace sandbox, kiểm tra có cấu hình project-level default reviewers hay không.
2. Nếu hỗ trợ, đặt người chung được phê duyệt ở cấp project.
3. Vào `order-api` và `storefront-web`, đặt reviewer riêng cho từng repo.
4. Tạo hai PR nhỏ khác nhau hướng vào `main` ở hai repo; ghi danh sách reviewer thực tế.
5. Kiểm tra reviewer có thể mở PR bằng tài khoản của mình, và xác minh điều kiện merge có được chặn khi chưa đủ approval/test không.
6. Không merge PR test vào `main` hoặc chỉnh merge checks nếu bài lab không cấp phép.

### Phần C — Xử lý thay đổi nhân sự

Giả sử reviewer chính của `order-api` nghỉ phép hai tuần:

1. Nêu ai sẽ là người review dự phòng và cách thông báo.
2. Xác định cần sửa **repo settings**, **project settings**, **PR đang mở** hay cả ba.
3. Đề xuất tiêu chí xác minh sau khi chuyển reviewer.
4. Ghi rõ cách khôi phục cấu hình sau kỳ nghỉ mà không bỏ sót PR tồn đọng.

### Phần D — Kịch bản review có rủi ro

Một PR sửa `bitbucket-pipelines.yml` để thay đổi runner và tham chiếu secret triển khai. Hãy liệt kê:

- Reviewer mặc định nào sẽ được mời ở project/repo (theo cấu hình thực tế hoặc mô phỏng có ghi chú)?
- Người chuyên môn bổ sung nào cần được tham gia?
- Những điểm nào của pipeline, quyền triển khai và secret phải được xem?
- Bằng chứng test/CI nào cần xuất hiện trước khi merge?
- Merge checks nào cần được kiểm tra xem có thật sự cưỡng chế?

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Phạm vi đúng** | Phân biệt reviewer chung ở project và chuyên môn ở repository. |
| **Không suy diễn tính năng** | Ghi rõ nếu project-level default reviewers không hiển thị hoặc không được hỗ trợ. |
| **Người dự phòng** | Có người thay thế khi owner chính nghỉ/vắng. |
| **Phân biệt review và merge** | Không coi default reviewers = required approvals. |
| **Kiểm thử thực tế** | Có PR mới trong sandbox và danh sách reviewer quan sát được, hoặc ghi rõ chỉ mô phỏng. |
| **Bảo mật và DevOps** | Có reviewer theo rủi ro cho Pipelines, webhook, runner, secret và deployment. |
| **Bàn giao** | Có bước cập nhật cấu hình, quyền, PR tồn đọng và người chịu trách nhiệm. |

## 14. Câu hỏi tự kiểm tra

**1. Vì sao phải cấu hình default reviewers?**  
Để PR mới có sẵn người phù hợp được mời/gợi ý review, giảm rủi ro tác giả quên mời và giảm thời gian điều phối ban đầu.

**2. Khi nào nên đặt reviewer ở project?**  
Khi nhiều repo cùng cần người review chung và tính năng project-level thực sự được hỗ trợ tại môi trường đang dùng; vẫn cần xem tác động thông báo/quá tải.

**3. Khi nào nên đặt reviewer ở repository?**  
Khi repo có chuyên môn và ownership riêng như Checkout API, Catalog UI hoặc CI templates.

**4. Nếu project và repo cùng có cấu hình, cấp nào chắc chắn “thắng”?**  
Không nên giả định một quy tắc ưu tiên chung. Cần kiểm tra giao diện/tài liệu sản phẩm áp dụng và mở PR mới để xác minh reviewer thực sự được thêm.

**5. Có hai default reviewers nghĩa là bắt buộc cần hai approval để merge?**  
Không. Danh sách người được mời khác điều kiện merge checks; yêu cầu approval và mức cưỡng chế phải được cấu hình/kiểm chứng riêng.

**6. Vì sao reviewer được thêm nhưng vẫn không thể đọc PR?**  
Họ có thể thiếu quyền với repository private, tài khoản không còn hoạt động hoặc được chọn sai danh tính. Cần sửa quyền hợp lệ hoặc thay reviewer.

**7. Sau khi đổi default reviewers, PR đang mở có tự cập nhật không?**  
Không được mặc định. Cần rà soát riêng các PR đang mở và cập nhật danh sách nếu cần.

**8. Với PR sửa Pipelines và runner, chỉ có maintainer nghiệp vụ review đã đủ chưa?**  
Chưa chắc. Có thể cần CI/CD owner, Platform và Security kiểm tra quyền, secret, runner và tác động deployment theo chính sách tổ chức.

**9. Vì sao phải kiểm tra quyền reviewer trước khi thêm mặc định?**  
Người không có quyền xem/đánh giá repository không thể thực hiện review có trách nhiệm, dù tên họ được hiển thị trên danh sách.

**10. Khi reviewer nghỉ việc, cần cập nhật những đâu?**  
Ownership record, default reviewers ở các cấp đang dùng, quyền truy cập liên quan và danh sách reviewer trên các PR còn mở.

**11. Reviewer được mời và pipeline xanh có bảo đảm PR không có lỗi không?**  
Không. Reviewer cần xem logic, thiết kế, test và tác động; Pipelines chỉ xác nhận các bước kiểm tra được cấu hình đã đạt theo run cụ thể.

**12. Cách xác minh cấu hình đáng tin nhất là gì?**  
Ghi nhận cài đặt ở đúng project/repo, tạo PR **mới trong sandbox**, quan sát danh sách reviewer bằng tài khoản hợp lệ và kiểm tra các điều kiện merge độc lập.

## Tóm tắt

**Default reviewers** giúp Bitbucket đề xuất hoặc thêm những người phù hợp khi tạo pull request. Cấu hình ở **project** phù hợp cho vai trò review chung nếu môi trường hỗ trợ; cấu hình ở **repository** phù hợp cho owner chuyên môn từng kho mã. Hai cấp có thể cùng tồn tại, nhưng cách chúng được áp dụng phải được kiểm chứng bằng PR mới thay vì suy đoán. Danh sách người được mời **không đồng nghĩa** có approval hay điều kiện merge bắt buộc; merge checks, branch restrictions, Bitbucket Pipelines và quyền truy cập vẫn phải được cấu hình và kiểm tra riêng. Việc có reviewer dự phòng, bảo trì danh sách khi nhân sự thay đổi và bổ sung người chuyên môn cho thay đổi nhạy cảm giúp quy trình code review đáng tin cậy và phát hành DevOps an toàn hơn.
