# Áp dụng hạn chế theo tên nhánh hoặc mẫu tên

Trong Bitbucket, nhóm phát triển thường dùng nhiều loại branch: `main` để tích hợp mã, `develop` để gom thay đổi, `release/2026.12` để chuẩn bị phát hành, `hotfix/INC-42` để sửa lỗi khẩn cấp và `feature/PAY-142-refund` cho công việc hằng ngày. Mỗi loại có mức rủi ro khác nhau. Nếu mọi thành viên có quyền `write` đều được sửa hoặc hợp nhất vào tất cả các branch, một lần push nhầm có thể bỏ qua pull request (PR), kiểm thử và code review. **Branch restrictions** giúp áp dụng giới hạn đối với **tên branch cụ thể** hoặc **một nhóm branch khớp mẫu tên**, từ đó tổ chức luồng thay đổi có kiểm soát.

Bài học thuộc chương **Quy tắc hợp nhất** của mô-đun **`COLLABORATION_BITBUCKET`**. Người học sẽ biết cách chọn phạm vi branch, đặt quy tắc cho việc ghi/merge, phối hợp với quyền repository và merge checks, rồi kiểm tra cấu hình thực tế. Kỹ năng này gắn với mục tiêu cộng tác qua workspace, repository Git, phân quyền, PR, code review, Bitbucket Pipelines, webhook, runner và quy trình phát hành an toàn.

> **Phạm vi sản phẩm:** Ví dụ dựa trên khái niệm và luồng quản trị **Bitbucket Cloud**. Tên thao tác, lựa chọn loại hạn chế, cách diễn giải mẫu wildcard, kế thừa quyền và mức cưỡng chế merge checks có thể khác theo phiên bản/gói dịch vụ. **Bitbucket Data Center** có giao diện và cơ chế branch permissions riêng. Khi áp dụng thực tế, hãy xem danh sách tùy chọn và phép khớp được chính môi trường của bạn hỗ trợ; không coi mọi mẫu minh họa ở đây là một cú pháp bất biến.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **quy tắc theo tên branch chính xác** và **quy tắc theo mẫu tên (pattern)**.
2. Chọn loại hạn chế phù hợp cho `main`, `develop`, `release/*` và `hotfix/*`.
3. Giải thích quan hệ giữa quyền đọc/ghi repository, branch restrictions, quyền merge và merge checks.
4. Cấu hình, đọc lại và kiểm thử tác dụng của quy tắc bằng những tài khoản/nhóm đại diện.
5. Nhận diện trường hợp mẫu tên không khớp, quy tắc chồng lấp, bot được cấp quyền rộng hoặc CI/CD phụ thuộc sai vào branch name.
6. Lập quy trình thay đổi và xử lý ngoại lệ không làm mất khả năng truy vết.

## 2. Ba lớp kiểm soát khác nhau

Để quyết định một người có được đưa mã vào branch đích hay không, cần xem ít nhất ba lớp:

| Lớp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Quyền repository** | Tài khoản/nhóm được đọc, ghi hay quản trị repository ở mức cơ bản? | `PAY Developers` có quyền `write` vào `payments-api`. |
| **Branch restrictions** | Người có quyền ghi có bị giới hạn **trên những branch được chọn** không? | Chỉ nhóm phụ trách release được cập nhật `release/*`. |
| **Merge checks và quy trình PR** | PR vào branch đích có đáp ứng approval, task và CI/build yêu cầu không? | PR vào `main` cần review độc lập và build thành công. |

Không có lớp nào thay thế tất cả các lớp còn lại. Ví dụ, An có quyền `write` trên repository nhưng không được push trực tiếp vào `main`; An vẫn có thể tạo branch `feature/...` và mở PR theo chính sách. PR của An được hai reviewer chấp thuận nhưng người thao tác chưa có quyền merge vào `main` hoặc build còn lỗi thì vẫn không nên được tích hợp.

**Phân biệt tiếp:** Cấm push trực tiếp vào một branch **không có nghĩa** PR vào branch đó tự động yêu cầu reviewer; yêu cầu review được cấu hình ở lớp PR/merge checks. Ngược lại, có merge checks không bảo đảm mọi đường ghi trực tiếp lên branch đều bị cấm. Cần kiểm tra đồng thời cả hai.

## 3. Tên branch chính xác và mẫu tên

### 3.1. Quy tắc theo tên chính xác

Quy tắc cho một tên branch cụ thể phù hợp với những nhánh có ý nghĩa ổn định, ví dụ:

- `main`: nhánh tích hợp chính, thường tạo artifact hoặc kích hoạt phát hành.
- `develop`: nhánh tích hợp của đội nếu dự án có sử dụng.
- `production`: nhánh riêng do một dự án đặt tên để điều phối phát hành.
- `support-lts`: nhánh dài hạn cần kiểm soát khác các nhánh làm việc.

Nếu chỉ muốn bảo vệ `main`, một lựa chọn khớp **chính xác tên `main`** sẽ dễ hiểu và dễ kiểm tra hơn mẫu rộng. Không tự dùng mẫu có thể vô tình bắt cả `main-old` hoặc `main-backup`.

### 3.2. Quy tắc theo mẫu tên

Mẫu tên giúp áp dụng chính sách cho **nhiều branch có quy ước chung**, thay vì tạo một quy tắc mới sau mỗi lần phát hành.

| Mẫu minh họa | Branch dự kiến thuộc nhóm | Ý nghĩa quản trị |
| --- | --- | --- |
| `release/*` | `release/2026.12`, `release/2.5` | Bảo vệ họ nhánh phát hành. |
| `hotfix/*` | `hotfix/INC-42`, `hotfix/security-patch` | Giới hạn thay đổi khẩn cấp cho nhóm được ủy quyền. |
| `feature/*` | `feature/PAY-142-refund` | Có thể áp dụng chính sách cho nhánh tính năng khi cần. |
| `bugfix/*` | `bugfix/PAY-189` | Gom những nhánh sửa lỗi thường ngày. |
| `*` | Tập branch rộng mà kiểu mẫu của môi trường cho phép. | Chỉ dùng khi hiểu rõ phạm vi; dễ tác động ngoài dự kiến. |

Các ví dụ này thể hiện **ý định đặt tên**; việc `*` khớp những ký tự nào (đặc biệt dấu `/`), hỗ trợ các wildcard khác hay xử lý chữ hoa/chữ thường ra sao phải kiểm tra trong phiên bản Bitbucket đang dùng. **Không mặc định pattern là regular expression (regex)**. Những ký hiệu như `^release/.*$` chỉ có ý nghĩa nếu chính tính năng hỗ trợ regex; không nên dán vào một trường chỉ nhận mẫu wildcard.

### 3.3. Bảng kiểm tra phạm vi trước khi tạo quy tắc

Trước khi cấu hình mẫu `release/*`, đội cần có danh sách **dự kiến khớp** và **không được khớp**:

| Branch thử | Mong muốn với mẫu `release/*` | Hành động xác minh |
| --- | --- | --- |
| `release/2026.12` | **Khớp** | Kiểm thử hoặc kiểm tra quy tắc hiệu lực. |
| `release/2027.01` | **Khớp** | Kiểm thử với branch tương lai. |
| `release/fix-critical` | **Khớp** nếu quy ước cho phép | Quyết định có thực sự muốn bao gồm nhánh này. |
| `main` | **Không khớp** | Đảm bảo chỉ quy tắc `main` áp dụng. |
| `feature/release-notes` | **Không khớp** | Tránh bắt nhầm nhánh tính năng. |
| `releases/2026.12` | **Không khớp** | Tránh hiểu lẫn `release` và `releases`. |
| `release` | Cần làm rõ | Nếu muốn bảo vệ cả branch gốc tên `release`, bổ sung quy tắc phù hợp. |
| `Release/2026.12` | Cần làm rõ | Quy ước viết thường và kiểm tra thực tế. |

**Nguyên tắc:** Không dựa vào cách nhìn tên branch để khẳng định một quy tắc đã có hiệu lực. Trường chọn nhánh và phần mô tả của Bitbucket là nguồn để thiết lập; kiểm tra bằng hành vi được phép/bị từ chối là bước xác nhận cuối.

## 4. Thiết kế ma trận hạn chế theo rủi ro

Ví dụ workspace `acme-engineering` có project `PAY`, repository `payments-api` và ba nhóm: `PAY Developers`, `PAY Maintainers`, `Release Operators`. Tên nhóm là ví dụ chính sách, **không** phải nhóm mặc định của Bitbucket.

| Branch/nhóm branch | Ai thường tạo thay đổi? | Hướng bảo vệ đề xuất | Cách đưa mã vào |
| --- | --- | --- | --- |
| `main` | Mọi nhóm sản phẩm | Hạn chế direct push, thay đổi lịch sử và xóa nhánh; kiểm soát người merge. | PR với review và build phù hợp. |
| `develop` | Nhóm phát triển | Hạn chế push trực tiếp nếu đây là nhánh tích hợp chung. | PR từ `feature/*` hoặc `bugfix/*`. |
| `release/*` | Người phụ trách phát hành | Chỉ nhóm đã được duyệt cập nhật/merge, không tùy tiện force push hoặc xóa. | PR hoặc quy trình release có dấu vết. |
| `hotfix/*` | Nhóm ứng cứu sự cố | Giới hạn người sửa; có cơ chế ngoại lệ khẩn cấp, nhưng không bỏ qua bằng chứng kiểm thử. | PR/hotfix workflow được ghi nhận. |
| `feature/*` | Developer được phân công | Cho phép tạo và cập nhật branch tính năng theo quyền repository; có thể đặt chuẩn riêng khi cần. | PR vào branch tích hợp được bảo vệ. |

Đây là **mẫu chính sách để thảo luận**, không phải một bảng cho phép copy nguyên xi vào giao diện. Nếu đội không dùng `develop`, không cần tạo nhánh chỉ để đáp ứng bảng. Nếu tên release theo dạng `release-2026-12` thay vì `release/2026.12`, mẫu `release/*` sẽ không phản ánh đúng chính sách; sửa quy ước hoặc mẫu trước khi cấp quyền.

### 4.1. Tách người viết mã, reviewer và người merge

Ví dụ:

- **Developer:** có quyền `write` để push nhánh tính năng, nhưng không push trực tiếp `main`.
- **Reviewer:** có thể xem PR và đưa ý kiến; approval không tự cấp quyền thay đổi quy tắc nhánh.
- **Repository maintainer:** cấu hình các hạn chế và checks được ủy quyền, nhưng vẫn tuân thủ quy trình thay đổi chính sách.
- **Release operator:** được phép thực hiện merge/phát hành trong phạm vi release; không cần quản trị toàn workspace.
- **Bot CI:** chỉ có credential đủ đọc source và cập nhật trạng thái build nếu cần; không được cấp quyền phá bảo vệ nhánh theo mặc định.

Một người có thể giữ nhiều trách nhiệm, nhưng nên duy trì kiểm soát phê duyệt độc lập cho thay đổi nhạy cảm. Việc có quyền quản trị kho không đồng nghĩa về mặt quy trình được phép tự tắt hạn chế để merge PR của chính mình.

## 5. Thiết lập quy tắc trong Bitbucket Cloud

Người thực hiện phải có quyền quản lý branch restrictions của repository tương ứng. Đường dẫn giao diện thường theo hướng:

**Repository → Repository settings → Branch restrictions → Add a branch restriction**.

Tên mục có thể thay đổi theo giao diện. Nếu thiếu quyền, hãy chuyển yêu cầu cho người quản trị repository; không nâng quyền workspace cho thành viên chỉ vì người đó cần bảo vệ một nhánh.

### 5.1. Ví dụ cấu hình cho `main`

1. Mở đúng workspace và repository, ví dụ `acme-engineering/payments-api`.
2. Vào **Repository settings** và phần **Branch restrictions** hoặc mục tương đương.
3. Chọn thêm hạn chế; trong bộ chọn phạm vi, chọn **tên nhánh cụ thể** `main`.
4. Chọn loại hạn chế mong muốn: kiểm soát **ai có thể ghi/push** hoặc **ai có thể merge** nếu phiên bản cung cấp; xem các lựa chọn bảo vệ xóa nhánh/viết lại lịch sử khi được hỗ trợ.
5. Chỉ định đúng người/nhóm được phép trong từng loại hạn chế, nếu có lựa chọn. Tránh cho toàn bộ nhóm phát triển vào danh sách ngoại lệ direct push.
6. Lưu rồi **mở lại** cấu hình để xác nhận tên branch, loại hạn chế và danh sách đối tượng áp dụng.
7. Xem **Merge checks** của cùng repository/nhánh đích và cấu hình approval, task hoặc build theo chính sách được hỗ trợ.
8. Thử bằng tài khoản đại diện trên repository **thử nghiệm** hoặc branch test được thiết kế để mô phỏng chính sách.

Đừng giả định một màn hình duy nhất có tất cả loại hạn chế hoặc cùng hành vi trên mọi gói. Nếu lựa chọn bảo vệ xóa nhánh hoặc force push không có, ghi nhận thiếu hụt và cân nhắc biện pháp kiểm soát khác do đội quản trị phê duyệt.

### 5.2. Ví dụ cấu hình cho `release/*`

1. Thống nhất **quy ước tên**: `release/<version>`; ví dụ `release/2026.12`.
2. Tạo hạn chế mới và chọn trường **branch name or pattern** hoặc cơ chế tương đương.
3. Nhập `release/*` nếu cách khớp đã được xác minh trên phiên bản đang dùng.
4. Chọn loại hạn chế phù hợp: ai được ghi, ai được merge, và bảo vệ nhánh khỏi thao tác phá hủy nếu có.
5. Chỉ định nhóm `Release Operators` hoặc `PAY Maintainers` theo đúng trách nhiệm; tránh dùng một tài khoản bot toàn quyền.
6. Lưu và kiểm tra **cả nhánh release hiện tại lẫn nhánh dự kiến tạo sau này**.
7. Kiểm tra thêm quy tắc chung và ngoại lệ áp dụng cùng tên nhánh trước khi coi cấu hình đã an toàn.

Mẫu tên có thể được sử dụng cho các release tiếp theo mà không phải sửa cấu hình mỗi lần, **nếu** các nhánh mới tuân theo quy ước và thực sự được pattern khớp. Đây chính là lợi ích của hạn chế theo mẫu.

### 5.3. Bảng mô tả chính sách trước khi nhập giao diện

Một tài liệu chuẩn hóa có thể mô tả ý định như sau:

~~~yaml
# Ví dụ tài liệu CHÍNH SÁCH, không phải YAML có thể import vào Bitbucket.
repository: acme-engineering/payments-api
rules:
  - match_type: exact
    branch: main
    direct_push: restricted
    merge_group: PAY-Maintainers
    prevent_history_rewrite: desired
    prevent_delete: desired
    pull_request_checks:
      - independent_review
      - passing_build
      - review_tasks_resolved
  - match_type: pattern
    branch: "release/*"
    direct_push: restricted
    merge_group: Release-Operators
    prevent_history_rewrite: desired
    prevent_delete: desired
notes:
  - "Kiểm tra thực tế khả năng cưỡng chế trong gói Bitbucket đang dùng."
  - "Không lưu secret hoặc danh sách tài khoản cá nhân nhạy cảm tại đây."
~~~

Không nhầm tài liệu mô tả này với file `bitbucket-pipelines.yml` hoặc cấu hình được Bitbucket tự động đọc. Người quản trị phải nhập các lựa chọn **thực sự được hỗ trợ**, kiểm tra và ghi nhận kết quả.

## 6. Kiểm tra mẫu và quy tắc hiệu lực

Một cấu hình chưa được xác minh có thể khiến người quản trị **tưởng đã bảo vệ nhánh** nhưng thực tế mẫu không khớp hoặc có ngoại lệ rộng.

### 6.1. Kiểm tra từ giao diện

Sau khi lưu, kiểm tra:
- Branch name hoặc pattern đã nhập có đúng không?
- Quy tắc này thuộc **đúng repository** hay người quản trị đang mở nhầm kho?
- Loại hạn chế là **write/push**, **merge**, **delete/history rewrite** hay một loại khác?
- Danh sách người/nhóm được phép có đúng mục đích, không chứa thành viên cũ hoặc bot quyền rộng?
- Có quy tắc khác cùng áp dụng cho `main` hoặc `release/2026.12`?
- Phần **merge checks** có được cấu hình độc lập và có thực sự được cưỡng chế không?
- Branch sau này có bắt buộc theo chuẩn tên không, hay thành viên có thể đặt `rel/2027.01` và vô tình né mẫu `release/*`?

**Trường hợp quy tắc chồng lấp:** Nếu cùng một branch khớp `release/*`, `*` và một quy tắc chính xác riêng, đừng tự suy đoán quy tắc nào “thắng”. Hãy đọc hành vi kết hợp theo tài liệu của phiên bản đang chạy và kiểm thử với người dùng không nằm trong danh sách ngoại lệ. Thiết kế chính sách ít chồng lấp thường dễ kiểm toán hơn.

### 6.2. Kiểm tra bằng các danh tính khác nhau

Thiết lập **repository thử nghiệm** có người quản trị và ít nhất hai tài khoản hoặc nhóm đại diện. Tạo nhánh `main` và `release/test-policy` chứa dữ liệu giả, rồi kiểm tra:

| Ca thử | Danh tính | Hành động cần kiểm tra | Kỳ vọng |
| --- | --- | --- | --- |
| A | Developer thông thường | Push trực tiếp vào nhánh được bảo vệ | **Bị chặn** theo chính sách đã cấu hình. |
| B | Developer thông thường | Push nhánh `feature/test-policy` | **Được phép** nếu có quyền write và không bị hạn chế khác. |
| C | Developer thông thường | Tạo PR từ `feature/test-policy` vào `main` | **Được phép đề xuất**, không đồng nghĩa được merge. |
| D | Reviewer/maintainer | Xem và review PR vào `main` | Hoạt động theo quyền và quy trình review. |
| E | Người có quyền merge | Merge PR chưa đạt check | **Bị chặn** nếu checks tương ứng được cấu hình và cưỡng chế. |
| F | Người có quyền merge | Merge PR đã đạt checks | **Được phép** nếu có đủ quyền, branch không conflict. |
| G | Developer thông thường | Push vào `release/test-policy` | **Bị chặn** nếu mẫu `release/*` được áp dụng đúng. |
| H | Release operator | Thao tác trên `release/test-policy` | Chỉ **được phép** những hành động đã ủy quyền; những check khác vẫn áp dụng. |

**Chỉ thử các hành động ghi/phá hủy trên kho hoặc nhánh thử nghiệm có kiểm soát**, không đẩy commit giả, force push hoặc xóa `main` của sản phẩm thật để “kiểm tra”. Có thể ghi nhận kết quả từ giao diện và thông báo server trên môi trường test. Một lệnh `git push --dry-run` riêng lẻ không đủ chứng minh tất cả hạn chế phía server sẽ được thực thi trong lần ghi thật.

### 6.3. Lệnh Git chỉ đọc hỗ trợ kiểm tra tên nhánh

~~~bash
# Xác nhận remote trước khi thao tác.
git remote -v

# Lấy danh sách branch thực tế phía server.
git ls-remote --heads origin

# Cập nhật remote-tracking refs và xem các branch có tên release.
git fetch origin
git branch -r --list 'origin/release/*'

# Kiểm tra một tên branch là tên ref hợp lệ trong Git.
git check-ref-format --branch release/2026.12
~~~

Các lệnh này giúp phát hiện **sai quy ước tên và remote**, nhưng **không kiểm tra hay chứng minh chính sách Bitbucket đang được áp dụng**. Thực tế một tên branch hợp lệ trong Git vẫn có thể không được Bitbucket cho phép tạo hoặc push do quyền và branch restrictions.

Nếu Git thông báo `remote rejected` hoặc `pre-receive hook declined` khi push, kiểm tra thông báo cụ thể, quyền tài khoản và hạn chế nhánh. Không mặc nhiên kết luận chỉ vì nhánh có `release/` trong tên là phải được quyền release.

## 7. Quy tắc hợp nhất kết hợp với PR và merge checks

Branch restrictions chủ yếu kiểm soát **ai có thể làm gì trên branch đích**; PR và merge checks kiểm soát **các điều kiện trước khi đưa thay đổi vào branch đó**.

~~~mermaid
flowchart TD
    A["Developer push feature/PAY-142"] --> B["Tạo PR vào main"]
    B --> C{"Có quyền xem/tạo PR phù hợp?"}
    C -->|"Không"| X["Điều chỉnh quyền repository đúng phạm vi"]
    C -->|"Có"| D["Reviewer đọc diff và task"]
    D --> E["CI chạy test trên revision được yêu cầu"]
    E --> F{"Approval, tasks, build có đạt?"}
    F -->|"Không"| G["Sửa mã hoặc bổ sung bằng chứng"]
    G --> D
    F -->|"Có"| H{"Người thực hiện có quyền merge vào main?"}
    H -->|"Không"| Y["Chuyển cho maintainer/release operator"]
    H -->|"Có"| I["Merge theo chính sách đã cấu hình"]
~~~

Lưu ý **merge check có thể chỉ là gợi ý hoặc có mức cưỡng chế tùy gói/cấu hình**. Trước khi dựa vào đó như rào chắn bảo mật, người quản trị phải thử một PR **không đủ điều kiện** trong môi trường test để xem hệ thống có chặn được không.

### 7.1. Vì sao cấm direct push không đủ?

Một PR có thể:
- Chưa được reviewer có chuyên môn xem.
- Vẫn còn task bảo mật chưa giải quyết.
- Có pipeline thất bại hoặc chưa chạy trên commit cuối.
- Đang chứa thay đổi secret hoặc cấu hình runner có mức rủi ro cao.
- Gặp conflict với branch đích.

Nếu nhóm chỉ cấm direct push mà không thiết lập quy trình review, một maintainer có thể merge PR thiếu chất lượng vào `main`. Ngược lại, nếu chỉ yêu cầu review nhưng không hạn chế direct push, người có quyền write vẫn có thể đưa mã qua đường push trực tiếp (nếu policy không chặn). Cần kết hợp các lớp.

### 7.2. Branch nguồn và branch đích

Một lỗi phổ biến là đặt hạn chế cho `feature/*` vì PR được tạo **từ** nhánh `feature/*`, trong khi ý định thực tế là bảo vệ `main` nơi PR sẽ **merge vào**. Hãy chọn theo mục tiêu:

- Muốn **bảo vệ mã trong `main`**: chọn quy tắc áp dụng cho `main`.
- Muốn **ngăn developer push vào mọi `release/*`**: chọn mẫu khớp nhánh release.
- Muốn **giới hạn việc tạo hoặc sửa nhánh tính năng**: chỉ áp dụng quy tắc riêng cho `feature/*` nếu có yêu cầu rõ; tránh làm cản trở mọi hoạt động phát triển thông thường.

Một PR từ **fork** cũng phải tuân theo quy tắc của **repository đích** khi merge. Quyền push lên fork không trao quyền merge vào repository gốc, và merge checks vẫn cần được đánh giá.

## 8. Bảo vệ Pipelines, webhook và runner theo branch

Tên branch thường được dùng trong điều kiện CI/CD; vì vậy quyết định tên nhánh và branch restrictions có liên quan trực tiếp đến độ an toàn của phát hành.

Ví dụ cách chọn pipeline theo nhánh trong `bitbucket-pipelines.yml`:

~~~yaml
# Minh họa cú pháp chọn branch của Bitbucket Pipelines.
# Script và các bước triển khai thực tế cần thay theo dự án.
pipelines:
  branches:
    main:
      - step:
          name: Test main
          script:
            - ./scripts/test.sh
    'release/*':
      - step:
          name: Validate release
          script:
            - ./scripts/test-release.sh
~~~

Đây là **điều kiện chọn pipeline**, **không phải branch restriction** và không tự tạo quyền merge. Mẫu ở cấu hình Pipelines có thể có quy tắc khớp riêng với tính năng branch restrictions; đừng giả định chúng luôn đồng nhất. Trước khi dùng cho production, cần kiểm tra thực tế pipeline nào được kích hoạt bởi nhánh nào.

Đối với bước triển khai:
- **Tách credential theo môi trường**: biến test, staging, production không nên cùng phạm vi.
- **Kiểm soát ai chỉnh được pipeline**: nếu người có quyền ghi `release/*` có thể sửa file pipeline, họ có thể cố thay đổi cách runner xử lý secret.
- **Giới hạn quyền runner**: hệ điều hành, network, cloud IAM và container runtime có thể rộng hơn quyền Git; branch restrictions không giảm được quyền đó.
- **Kiểm tra deployment permissions** khi gói Bitbucket Cloud hỗ trợ; branch name không tự chứng minh người yêu cầu đã được phê duyệt triển khai.
- **Xác minh webhook**: một event push/merge có thể kích hoạt downstream deployment. Receiver nên kiểm tra chữ ký, nguồn repository, loại sự kiện, commit và quyền release trước khi thực hiện hành động nhạy cảm.

**Điểm mấu chốt:** Không chỉ đổi tên một nhánh thành `release/prod` rồi coi đó là sự chấp thuận phát hành. Chỉ tên nhánh không đủ làm tín hiệu ủy quyền; cần kết hợp branch restrictions, quản lý secret, quyền triển khai, PR/CI và bằng chứng audit.

## 9. Thay đổi, ngoại lệ và khôi phục quy tắc

### 9.1. Thay đổi quy tắc trong quy trình có kiểm soát

Khi nhóm đổi chiến lược branch (ví dụ từ `release/2026.12` sang `stable/2027.01`), hãy:
1. Kiểm kê những nhánh đang tồn tại và những mẫu đang được áp dụng.
2. Mô tả chính sách dự kiến, danh sách người/nhóm được phép và tác động tới CI/CD.
3. Yêu cầu người có thẩm quyền duyệt thay đổi.
4. Thử mẫu mới trong repository test; bảo đảm không có **khoảng trống** trước khi bỏ quy tắc cũ.
5. Cập nhật cấu hình trên đúng repository, ghi người thực hiện và thời điểm.
6. Kiểm tra lại push/PR/merge, Pipelines, webhook và quyền phát hành.
7. Cập nhật tài liệu nhóm, checklist và thông báo cho người chịu trách nhiệm.

Không xóa quy tắc `release/*` trước khi xác minh `stable/*` đã được thiết lập và có hiệu lực, nếu trong giai đoạn chuyển đổi vẫn còn nhánh release cần bảo vệ.

### 9.2. Hotfix khẩn cấp và quyền ngoại lệ

Khi production gặp sự cố nghiêm trọng, tốc độ xử lý quan trọng nhưng bỏ qua mọi kiểm soát có thể tạo sự cố tiếp theo. Một quy trình hotfix tốt:

- Tạo branch hotfix theo chuẩn tên và từ đúng commit/release base.
- Giới hạn danh sách người có quyền thay đổi, thực hiện review rút gọn nhưng có chuyên môn.
- Chạy tập kiểm thử tối thiểu nhưng liên quan đến lỗi và rủi ro bảo mật.
- Nếu cần quyền tạm thời, phải có phê duyệt, phạm vi chính xác, thời hạn và dấu vết.
- Sau khi khắc phục, thu hồi ngoại lệ, đồng bộ sửa lỗi về nhánh phát triển và rà soát hậu kiểm.

Không khuyên tắt toàn bộ branch restrictions rồi bật lại tùy ý. Nếu bắt buộc có quy trình khẩn cấp đặc biệt, tổ chức phải xác định rõ **ai** được dùng, **khi nào**, **bằng chứng gì** và **khi nào thu hồi**.

### 9.3. Ghi nhận cấu hình và kiểm toán

Lưu một bản mô tả chính sách dễ kiểm tra:
- Workspace, project, repository, nhánh/mẫu tên.
- Loại hạn chế và danh sách nhóm/tài khoản được phép.
- Yêu cầu PR, reviewer, task, CI/merge checks.
- Người đề xuất, người duyệt, thời điểm thay đổi và lý do.
- Bằng chứng kiểm thử quy tắc có hiệu lực.
- Các ngoại lệ và ngày hết hạn.
- Chủ sở hữu quy trình theo dõi kiểm tra định kỳ.

Bằng chứng có thể là bản ghi cấu hình, issue thay đổi, kết quả kiểm thử trên repo thử nghiệm hoặc hệ thống audit có sẵn. Không ghi token, private key hay giá trị bí mật vào tài liệu kiểm toán.

## 10. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Developer vẫn push trực tiếp được `main`. | Quy tắc thiếu/không áp dụng, danh sách ngoại lệ quá rộng hoặc đang thao tác trên repo khác. | Xác nhận repository, branch exact, loại hạn chế và quyền hiệu lực của tài khoản. |
| `release/2026.12` không bị giới hạn như dự kiến. | Mẫu nhập sai, kiểu khớp khác tưởng tượng hoặc chính sách chỉ hạn chế merge chứ không hạn chế write. | Kiểm tra pattern và loại hạn chế; thử lại với danh tính không có ngoại lệ. |
| Một số nhánh release bị chặn, nhánh khác không. | Tên nhánh không nhất quán như `release-*`/`releases/*` hoặc khác chữ hoa. | Liệt kê tên branch thật, thống nhất naming convention và thử bảng match. |
| Không thể push nhánh `feature/...`. | Có quy tắc wildcard quá rộng, quyền write thiếu hoặc branch bị hạn chế ngoài dự kiến. | Xem tất cả quy tắc và danh tính, thu hẹp mẫu không cần thiết. |
| Đã được approve nhưng nút Merge vẫn vô hiệu. | Thiếu quyền merge, task chưa xong, build fail, conflict hoặc check chưa đạt. | Xem PR status và từng điều kiện thay vì xóa quy tắc. |
| Người có quyền quản trị vẫn không thực hiện được thao tác. | Quyền hiệu lực, chính sách nhánh hoặc tính năng khác với giả định. | Kiểm tra phạm vi admin, nhóm, cài đặt và tài liệu phiên bản; không giả định bypass. |
| Merge thành công nhưng pipeline production không chạy. | Điều kiện kích hoạt branch không khớp, config bị thay đổi hoặc runner lỗi. | Kiểm tra file pipeline, revision, branch selector và trạng thái runner. |
| Bot bị từ chối push/tag. | Credential chỉ đọc, thiếu scope, thao tác không được phép trên branch hoặc tag. | Tách quyền token với branch restriction; cấp đúng phạm vi nếu thật sự cần. |
| Người lạ có quyền vào nhánh bảo vệ. | Còn quyền qua nhóm, token, access key hoặc tài khoản dịch vụ. | Rà soát tất cả định danh và quyền của repository; thu hồi credential không còn cần. |
| Sau đổi tên quy ước, nhánh mới không được bảo vệ. | Chưa cập nhật mẫu tên hoặc chưa kiểm tra phạm vi. | Thiết kế/kiểm thử mẫu mới trước khi đổi cách tạo branch. |

Khi chẩn đoán, nên làm theo thứ tự: **đúng workspace/repository → đúng tên branch → pattern có khớp → loại hạn chế → quyền tài khoản/nhóm → merge checks → CI/CD**. Cách này tránh nhầm lỗi Git local với lỗi phân quyền hoặc vô tình mở rộng quyền để “chữa” một mẫu tên sai.

## 11. Thực hành: bảo vệ nhánh phát hành của Payments

### 11.1. Bối cảnh

Repository thử nghiệm `acme-engineering/payments-api` có các nhánh:
- `main`: nhánh tích hợp ổn định.
- `feature/PAY-142-refund`: nhánh công việc.
- `release/2026.12`: nhánh phục vụ kế hoạch phát hành.
- `hotfix/INC-42`: nhánh sửa sự cố.

Nhóm `PAY Developers` được phép làm việc trên nhánh tính năng; `PAY Maintainers` phụ trách review và merge `main`; `Release Operators` được ủy quyền thao tác release. Mục tiêu là **ngăn direct push vào nhánh quan trọng** nhưng **không ngăn developer gửi PR**.

### 11.2. Bài tập

1. **Phân loại nhánh:** Ghi mục đích, owner, người được phép sửa và quy trình merge cho từng nhóm nhánh.
2. **Chọn tên và mẫu:** Tạo quy tắc exact cho `main`; chọn pattern phù hợp với `release/2026.12` và `hotfix/INC-42` dựa trên cơ chế wildcard thực tế.
3. **Cấu hình hạn chế:** Dùng chức năng quản lý trong Repository settings. Giới hạn quyền push/merge và những hành động phá hủy ở phạm vi được hỗ trợ.
4. **Cấu hình PR/merge checks:** Đặt yêu cầu review và CI cho nhánh cần bảo vệ theo chính sách và gói đang dùng.
5. **Thử danh tính Developer:** Trong repo thử nghiệm, xác nhận được push branch `feature/...` nhưng bị từ chối push trực tiếp lên nhánh bảo vệ.
6. **Thử danh tính Maintainer:** Xác nhận việc review/merge PR vào `main` chỉ thành công khi quyền và checks thực sự đạt.
7. **Thử release pattern:** Tạo `release/test-policy` và kiểm tra giới hạn áp dụng; đồng thời xác minh `feature/release-notes` không bị bắt nhầm.
8. **Thử CI/CD:** Xem pipeline của `main` và `release/*` có kích hoạt theo ý định không; không đưa credential production vào job test.
9. **Ghi bằng chứng:** Lưu kết quả kiểm tra, cấu hình tương ứng, điểm hạn chế của phiên bản/gói và người chịu trách nhiệm.
10. **Rà soát ngoại lệ:** Mô tả cách đội xử lý hotfix khẩn cấp mà không bỏ qua truy vết hoặc để lại quyền tạm sau sự cố.

### 11.3. Tiêu chí hoàn thành

| Tiêu chí | Kết quả mong đợi |
| --- | --- |
| **Phạm vi branch** | Exact `main` và pattern release/hotfix được xác định rõ và đã thử. |
| **Quyền Git** | Developer có thể push nhánh tính năng nhưng bị chặn ở nhánh quan trọng. |
| **Quyền merge** | Chỉ đối tượng được ủy quyền merge vào branch đích theo chính sách. |
| **Chất lượng PR** | PR còn thiếu review/test bị giữ lại khi check được cấu hình và cưỡng chế. |
| **Tác động ngoài dự kiến** | Mẫu wildcard không gây chặn nhầm nhánh khác. |
| **Phát hành** | Pipelines/runner và deployment được kiểm tra riêng, không suy ra an toàn từ tên branch. |
| **Khả năng kiểm toán** | Có bản mô tả chính sách, bằng chứng kiểm thử và owner. |

## 12. Checklist áp dụng branch restrictions

**Thiết kế**
- [ ] Có danh sách nhánh và quy ước tên được nhóm thống nhất.
- [ ] Đã phân biệt nhánh dài hạn với nhánh ngắn hạn.
- [ ] Đã quyết định rõ hạn chế push/write, merge và thao tác xóa/viết lại lịch sử theo tính năng hỗ trợ.
- [ ] Mẫu wildcard được thử trên cả trường hợp **cần khớp** và **không được khớp**.
- [ ] Đã kiểm tra quy tắc chồng lấp và ngoại lệ.
- [ ] Người/nhóm được cấp quyền theo nguyên tắc ít quyền nhất.

**Triển khai**
- [ ] Mở đúng workspace và repository.
- [ ] Quy tắc exact/pattern có tên chính xác và loại hạn chế đúng mục đích.
- [ ] Đã lưu và đọc lại cấu hình thay vì chỉ tin thao tác bấm Save.
- [ ] Đã kiểm tra merge checks, review tasks, build và branch restrictions như các lớp riêng.
- [ ] Đã thử hiệu lực bằng tài khoản Developer/Reviewer/Maintainer trên môi trường test.
- [ ] Không dùng force push, xóa branch production hoặc vô hiệu hóa bảo vệ để kiểm thử.

**Vận hành**
- [ ] Đã kiểm tra Pipelines, runner, webhook và quyền triển khai liên quan branch.
- [ ] Có quy trình thay đổi quy ước branch không làm xuất hiện khoảng trống bảo vệ.
- [ ] Có chủ sở hữu, người phê duyệt và cách ghi nhận ngoại lệ khẩn cấp.
- [ ] Đã rà soát nhóm, bot/token và những đối tượng được cấp quyền theo định kỳ.
- [ ] Có phương án thu hồi quyền tạm và kiểm tra sau sự cố.

## 13. Ghi nhớ

Hạn chế theo **tên branch chính xác** giúp bảo vệ những nhánh quan trọng như `main`; hạn chế theo **mẫu tên** cho phép áp dụng cùng chính sách cho họ nhánh như `release/*` và `hotfix/*`. Quy tắc chỉ có giá trị khi **mẫu khớp đúng, loại hạn chế đúng và quyền hiệu lực đã được kiểm chứng**. Không nhầm quyền repository, branch restrictions và merge checks; cần kết hợp các lớp để đảm bảo thay đổi được review, kiểm thử và merge bởi người được phép. Đồng thời kiểm soát Pipelines, runner, webhook, secret và quyền triển khai, vì **tên branch không phải một cơ chế ủy quyền phát hành độc lập**.
