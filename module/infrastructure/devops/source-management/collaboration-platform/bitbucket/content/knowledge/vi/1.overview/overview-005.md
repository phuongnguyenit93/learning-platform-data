# Vai trò của lập trình viên, người rà soát và quản trị viên

Trong mô-đun **`COLLABORATION_BITBUCKET`**, Bitbucket được xem là nơi một nhóm phối hợp phát triển phần mềm: tổ chức thành viên theo *workspace*, lưu mã nguồn trong Git *repository*, quản lý nhánh (*branch*), đề xuất thay đổi bằng *pull request* (PR), rà soát mã và kiểm soát quá trình phát hành. Ba vai trò thường xuyên tham gia là **lập trình viên** (*developer*), **người rà soát** (*reviewer*) và **quản trị viên** (*administrator*). Hiểu đúng trách nhiệm và giới hạn quyền của từng vai trò giúp nhóm thay đổi mã nhanh mà vẫn có bằng chứng kiểm thử, phê duyệt và truy vết.

> **Điểm phân biệt quan trọng:** Đây trước hết là **vai trò trong quy trình làm việc của nhóm**, không nhất thiết là ba tên quyền cố định trong giao diện Bitbucket. Một người có thể kiêm nhiều vai trò; khả năng xem, đẩy mã, phê duyệt, merge hoặc thay đổi cấu hình phụ thuộc vào quyền thực tế trên workspace, project, repository, nhánh và chính sách merge. Ví dụ bên dưới chủ yếu dùng cách tổ chức của **Bitbucket Cloud**; tên tùy chọn, khả năng bắt buộc merge checks và cách tích hợp CI/CD có thể khác theo gói dịch vụ hoặc giữa Cloud và Data Center.

## 1. Mục tiêu và bức tranh cộng tác

Sau bài học, người học có thể:

- Phân biệt người **tạo thay đổi**, người **đánh giá thay đổi** và người **quản lý môi trường cộng tác**.
- Giải thích quan hệ giữa quyền truy cập repository, branch restrictions, reviewer, approval và merge checks.
- Thực hiện một quy trình mẫu từ tạo branch đến PR, review, kiểm thử bằng Bitbucket Pipelines và merge.
- Nhận diện tình huống cần lập trình viên sửa mã, reviewer yêu cầu bổ sung bằng chứng hay quản trị viên điều chỉnh chính sách.
- Áp dụng nguyên tắc ít quyền nhất, tách biệt nhiệm vụ và ghi nhận dấu vết khi phát hành theo nhóm.

Các thành phần chính cần phân biệt:

| Thành phần | Công dụng trong cộng tác | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Workspace** | Không gian làm việc quản lý người dùng, nhóm và các tài nguyên cộng tác. | Ai được tham gia và ai quản trị không gian này? |
| **Project** | Nhóm các repository liên quan đến sản phẩm hoặc hệ thống. | Những repository nào có cùng phạm vi quản lý? |
| **Git repository** | Lưu lịch sử commit, branch, tag và nguồn của PR. | Ai được đọc, ghi hoặc cấu hình kho mã? |
| **Branch** | Dòng phát triển riêng cho tính năng, sửa lỗi hoặc phát hành. | Ai được đẩy mã hay merge vào `main`? |
| **Pull request** | Nơi đề xuất, thảo luận và kiểm tra thay đổi giữa hai branch. | Ai đang chịu trách nhiệm sửa? Ai đã xem và chấp thuận? |
| **Pipelines, runner, webhook** | Thực thi kiểm thử/triển khai và thông báo sự kiện cho các hệ thống khác. | Kết quả tự động nào phải đạt trước khi tích hợp hoặc phát hành? |

Sơ đồ trách nhiệm điển hình:

```mermaid
flowchart TD
    A["Quản trị viên: cấp quyền và thiết lập chính sách"] --> B["Lập trình viên: tạo branch, commit và PR"]
    B --> C["CI: chạy kiểm thử và kiểm tra chất lượng"]
    C -->|"Không đạt"| B
    C -->|"Đạt"| D["Người rà soát: đọc, nhận xét và đánh giá rủi ro"]
    D -->|"Yêu cầu sửa"| B
    D -->|"Chấp thuận"| E["Kiểm tra quyền merge và merge checks"]
    E -->|"Chưa đủ điều kiện"| B
    E -->|"Đủ điều kiện"| F["Merge và ghi nhận thay đổi để phát hành"]
```

Quản trị viên tạo **điều kiện và rào chắn**, lập trình viên tạo **nội dung thay đổi**, reviewer tạo **đánh giá độc lập**. CI bổ sung tín hiệu kỹ thuật, nhưng không thay thế việc hiểu yêu cầu nghiệp vụ và tác động của mã.

## 2. Lập trình viên: tạo thay đổi có thể kiểm chứng

### 2.1. Phạm vi trách nhiệm

Lập trình viên chịu trách nhiệm từ khi nhận yêu cầu đến lúc thay đổi đủ thông tin để người khác đánh giá:

1. Hiểu yêu cầu và tiêu chí chấp nhận; tìm mã liên quan trước khi sửa.
2. Đồng bộ repository, tạo branch riêng có tên dễ truy vết, chẳng hạn `feature/PAY-142-validate-refund`.
3. Viết mã, bổ sung hoặc cập nhật test, chạy lint/kiểm thử phù hợp ở máy cá nhân.
4. Commit có nội dung rõ ràng, đẩy branch lên remote, tạo PR vào nhánh đích.
5. Mô tả mục đích, tác động, cách kiểm thử, rủi ro và đường lui nếu triển khai thất bại.
6. Theo dõi pipeline, trả lời comment, cập nhật commit khi reviewer yêu cầu sửa; yêu cầu review lại khi cần.
7. Chỉ merge khi bản thân có quyền, các điều kiện đã thỏa và quy trình nhóm cho phép; theo dõi kết quả sau tích hợp hoặc triển khai nếu được phân công.

Ví dụ với một repository giả định trong workspace của nhóm:

```bash
git clone git@bitbucket.org:team-demo/payments-api.git
cd payments-api
git switch -c feature/PAY-142-validate-refund

# Chỉnh sửa mã và bổ sung test bằng công cụ của dự án.
git add src/refunds tests/refunds
git commit -m "Validate refund ownership before processing"
git push -u origin feature/PAY-142-validate-refund
```

Đường dẫn và tên thư mục trên chỉ là ví dụ; chúng phải được thay bằng repository và cấu trúc thực tế. Sau khi push, lập trình viên tạo PR từ `feature/PAY-142-validate-refund` vào `main` trong Bitbucket. Không nên đẩy trực tiếp vào nhánh ổn định nếu quy trình yêu cầu PR.

Một PR có chất lượng nên trả lời đủ các câu hỏi:

| Mục trong PR | Nội dung ví dụ |
| --- | --- |
| **Vấn đề** | API hoàn tiền chưa kiểm tra người yêu cầu có quyền đối với giao dịch. |
| **Thay đổi** | Thêm kiểm tra quyền sở hữu giao dịch và phản hồi phù hợp khi không được phép. |
| **Cách kiểm chứng** | Unit test cho chủ sở hữu/không phải chủ sở hữu; integration test luồng hoàn tiền; kết quả pipeline. |
| **Tác động/rủi ro** | Có thể thay đổi mã lỗi ở client cũ; cần kiểm tra tài liệu API và log. |
| **Triển khai/hoàn tác** | Nêu thay đổi cấu hình, migration (nếu có) và phương án revert/hotfix theo quy trình. |

PR nên có phạm vi đủ nhỏ để review được. Nếu vừa sửa quyền truy cập vừa định dạng lại hàng trăm tệp không liên quan, reviewer khó xác định phần thực sự có rủi ro. Đừng đưa token, mật khẩu, thông tin cá nhân hoặc nội dung bí mật vào commit, log CI hay mô tả PR.

### 2.2. Ranh giới quyền của lập trình viên

Quyền **write** trên repository thường cho phép đóng góp mã theo phạm vi được cấp; nó **không đồng nghĩa** được thay đổi toàn bộ cấu hình quản trị, và cũng không bảo đảm được push trực tiếp hoặc merge vào nhánh được bảo vệ. Branch restrictions và merge checks có thể hạn chế thêm. Khi bị từ chối push lên `main`, hành động đúng thường là tạo branch/PR hoặc hỏi người quản trị về quy trình, không tìm cách né chính sách.

Nếu pipeline thất bại, tác giả PR có trách nhiệm điều tra thay đổi của mình, tái hiện lỗi khi có thể và đẩy bản sửa. Với lỗi hạ tầng CI, tác giả cung cấp log và bối cảnh cho người quản lý runner/pipeline, tránh kết luận rằng mọi lỗi đều do mã nguồn.

## 3. Người rà soát: đánh giá độc lập và đưa phản hồi có thể hành động

### 3.1. Reviewer kiểm tra những gì?

Reviewer đọc PR để giảm rủi ro khi hợp nhất mã. Người được mời rà soát có thể là đồng đội, chủ sở hữu một thành phần, chuyên gia bảo mật hoặc người hiểu nghiệp vụ. Cần đủ **quyền xem nội dung** để review; quyền nhận xét/phê duyệt và quyền merge là những khả năng riêng theo cấu hình hệ thống, không nên suy ra chỉ từ chức danh "reviewer".

Đánh giá tốt dựa trên bối cảnh của yêu cầu, không chỉ vào việc diff nhìn có gọn hay không:

| Góc nhìn | Câu hỏi gợi ý |
| --- | --- |
| **Đúng chức năng** | Mã đáp ứng tiêu chí chấp nhận chưa? Có bỏ sót trường hợp lỗi, dữ liệu rỗng, trùng yêu cầu, xử lý cạnh tranh không? |
| **Bảo mật** | Có kiểm tra xác thực/phân quyền ở server? Có lộ secret, log dữ liệu nhạy cảm, phụ thuộc thiếu kiểm soát không? |
| **Tính ổn định** | Có thay đổi hợp đồng API, khả năng tương thích, transaction, retry hoặc hiệu năng không? |
| **Kiểm thử** | Test có chứng minh đúng hành vi mới và trường hợp thất bại? Pipeline báo đạt có phù hợp với thay đổi không? |
| **Khả năng bảo trì** | Tên gọi, cấu trúc, tài liệu, thông báo lỗi và khả năng giám sát có rõ ràng không? |
| **Vận hành/phát hành** | Có migration, feature flag, thay đổi quyền, biến môi trường, cách rollback cần được xác nhận không? |

Ví dụ, với PR hoàn tiền, reviewer không chỉ xác nhận rằng test "người dùng A hoàn tiền của A" chạy thành công. Reviewer cần hỏi thêm: **người dùng B có thể gọi API để hoàn tiền giao dịch của A hay không?** Trường hợp phủ định này thường quan trọng hơn kiểm thử đường đi thuận lợi.

### 3.2. Phản hồi và quyết định

Một comment hữu ích chỉ rõ vị trí, rủi ro và điều kiện để giải quyết:

> "Hàm kiểm tra quyền đang dựa trên `userId` lấy từ request. Có thể dùng danh tính đã xác thực từ server và thêm test khi người dùng B truy cập giao dịch của A không?"

Reviewer có thể đặt câu hỏi, gợi ý cải thiện, yêu cầu sửa phần quan trọng hoặc thể hiện sự chấp thuận khi đã có đủ bằng chứng. Tên nút và trạng thái review có thể khác tùy phiên bản Bitbucket. Cần phân biệt:

- **Comment:** trao đổi hoặc ghi nhận quan sát; bản thân một comment chưa chắc chặn merge.
- **Yêu cầu sửa / task chưa giải quyết:** xác định việc cần làm; chỉ có hiệu lực chặn merge tự động nếu chính sách kiểm tra tương ứng được cấu hình và thực thi.
- **Approval:** reviewer cho biết mình chấp thuận phiên bản thay đổi đã xem; approval **không tự động merge**, không thay thế kiểm thử và có thể cần đánh giá lại khi commit thay đổi.

Khi phát hiện vấn đề nghiêm trọng, reviewer nên mô tả hậu quả cụ thể và đề nghị tác giả xử lý trước merge. Khi có bất đồng kỹ thuật, hai bên dựa vào yêu cầu, ví dụ tái hiện, dữ liệu hiệu năng, chuẩn mã nguồn hoặc ý kiến của chủ sở hữu thành phần; không biến review thành tranh luận về cá nhân.

### 3.3. Trách nhiệm không thuộc reviewer

Reviewer **không mặc nhiên** phải viết lại tính năng cho tác giả, quản trị quyền của repository hay chịu trách nhiệm vận hành pipeline. Reviewer cũng không nên bấm chấp thuận một PR mình chưa đọc chỉ vì tác giả nói "CI xanh". Ngược lại, reviewer không nên giữ PR vô thời hạn vì sở thích định dạng không được quy định thành tiêu chuẩn chung; nhận xét cần phân biệt lỗi bắt buộc sửa với đề xuất cải thiện.

## 4. Quản trị viên: bảo vệ không gian cộng tác và khả năng phát hành

### 4.1. Các tầng quản trị

Trong Bitbucket, phạm vi quản trị thường được chia theo nơi cấp quyền: **workspace**, **project** và **repository**. Tên vai trò và quyền cụ thể có thể khác giữa các phiên bản, nhưng nguyên tắc phân quyền là nhất quán:

| Phạm vi | Trách nhiệm tiêu biểu | Ví dụ quyết định |
| --- | --- | --- |
| **Workspace** | Quản lý thành viên/nhóm và cài đặt chung được phép trong không gian làm việc. | Nhóm nào được tham gia workspace phát triển? |
| **Project** | Áp dụng cách tổ chức, cấp quyền hoặc chính sách cho các repository trong phạm vi dự án, nếu tính năng hỗ trợ. | Nhóm dịch vụ thanh toán được truy cập những repository nào? |
| **Repository** | Quản lý quyền truy cập, branch restrictions, tích hợp, cấu hình PR/CI/CD trong phạm vi kho mã. | Ai có quyền merge vào `main`? Điều kiện chấp thuận là gì? |

Vì một cá nhân có thể được cấp quyền ở nhiều tầng, khi xử lý sự cố phải kiểm tra **quyền hiệu lực** cùng các giới hạn của nhánh đích. "Là admin ở một repository" không tự động có nghĩa là "quản trị mọi workspace".

### 4.2. Việc quản trị viên cần thiết lập

**Quyền và chính sách nhánh.** Cấp quyền theo nhóm/vai trò, thu hồi truy cập khi thành viên thay đổi nhiệm vụ; hạn chế quyền quản trị và quyền ghi vào repository quan trọng. Bảo vệ `main` và nhánh phát hành bằng branch restrictions phù hợp: giới hạn người được push/merge và định hướng thay đổi đi qua PR.

**Merge checks.** Xác định điều kiện hợp nhất: số lượt chấp thuận tối thiểu, các task review đã giải quyết, trạng thái build/kiểm thử, hoặc điều kiện khác mà gói dịch vụ hỗ trợ. Cần kiểm tra **mức độ được thực thi** của từng điều kiện trong cấu hình thực tế: có nơi điều kiện chỉ cảnh báo, có nơi chặn merge, có nơi khả năng cưỡng chế phụ thuộc gói/tùy chọn. Không giả định chỉ cần hiển thị một check là không ai có thể bỏ qua.

**Bitbucket Pipelines và runner.** Quản lý khả năng chạy CI/CD, quyền truy cập biến cấu hình/secret, runner tự quản nếu sử dụng, chính sách triển khai và quyền truy cập môi trường. Pipeline thường được mô tả trong `bitbucket-pipelines.yml` và chạy theo nhánh, PR hoặc sự kiện được cấu hình. Runner là môi trường thực thi tác vụ; quản trị viên phải chú ý giới hạn quyền hệ thống và vòng đời của nó. Một build thành công là bằng chứng hỗ trợ quyết định merge, không chứng minh toàn bộ hệ thống an toàn.

**Webhook và tích hợp.** Cấu hình sự kiện gửi tới hệ thống quản lý công việc, thông báo, kiểm thử hoặc triển khai. Dùng HTTPS, bí mật xác thực/chữ ký webhook nếu tích hợp hỗ trợ, giới hạn nơi nhận và theo dõi lỗi giao nhận. Không đặt token truy cập trong URL công khai, commit hay log.

**Bảo mật và khôi phục.** Áp dụng ít quyền nhất, xác thực nhiều yếu tố hoặc chính sách danh tính tổ chức khi có, quản lý access token và khóa SSH, rà soát quyền định kỳ, xem nhật ký hoạt động khả dụng và chuẩn bị cách xử lý khi lộ secret hoặc cần revert/hotfix. Khả năng audit, SSO và các kiểm soát nâng cao còn phụ thuộc nền tảng và gói triển khai.

Quản trị viên thiết lập cơ chế bảo vệ, nhưng không nên tự phê duyệt tính đúng đắn nghiệp vụ của mọi PR nếu chưa thực sự thực hiện review. Quyền kỹ thuật để thay đổi chính sách không tương đương với việc nhóm đã chấp thuận một ngoại lệ.

## 5. Phân biệt vai trò công việc với quyền hệ thống

Một lỗi phổ biến là nói "reviewer được merge" hoặc "developer không được merge" như thể đây là tính chất cố định của Bitbucket. Thực tế, nhóm phải thiết kế **cả phân công trách nhiệm lẫn quyền kỹ thuật**.

| Hành động | Lập trình viên | Người rà soát | Quản trị viên |
| --- | --- | --- | --- |
| Đọc mã và lịch sử | Cần quyền đọc để làm việc. | Cần quyền đọc để review. | Tùy phạm vi quyền được cấp. |
| Push lên branch tính năng | Thường làm khi có quyền ghi. | Có thể làm nếu cũng có quyền ghi và được phân công sửa. | Không phải nhiệm vụ mặc định. |
| Tạo PR | Thường là tác giả thay đổi. | Có thể tạo PR cho công việc của mình. | Có thể tạo PR khi tham gia phát triển. |
| Comment/phê duyệt PR | Có thể nhận xét PR khác nếu được phép; không nên tự chấp thuận thay đổi của mình theo quy tắc tách nhiệm vụ. | Nhiệm vụ chính: đọc, nhận xét, chấp thuận/yêu cầu sửa. | Chỉ làm khi thực sự tham gia review và có quyền phù hợp. |
| Merge vào nhánh bảo vệ | Chỉ khi có quyền và vượt qua các check bắt buộc. | Approval không mặc nhiên cấp quyền merge. | Phụ thuộc quyền và chính sách; ngoại lệ phải có kiểm soát. |
| Sửa quyền, branch restrictions, merge checks | Thường gửi yêu cầu cho người quản trị. | Đề xuất bổ sung kiểm soát khi phát hiện rủi ro. | Nhiệm vụ quản trị trong phạm vi được cấp. |
| Quản lý runner, webhook, secret CI/CD | Tham gia viết và khắc phục pipeline theo quyền được cấp. | Kiểm tra tác động của thay đổi pipeline. | Quản lý cấu hình và quyền truy cập hạ tầng/tích hợp theo phân công. |

Có thể thiết kế một nhóm nhỏ với cùng người vừa phát triển vừa quản trị repository. Tuy nhiên, với nhánh sản xuất hoặc thay đổi nhạy cảm, nên duy trì **người rà soát độc lập**, quy trình cấp ngoại lệ rõ ràng và nhật ký quyết định. Nếu tác giả được phép tự merge, đó là lựa chọn chính sách phải được chủ động cân nhắc, không phải điều mặc định nên làm.

## 6. Tình huống xuyên suốt: cập nhật API hoàn tiền

Giả sử nhóm `Payments` quản lý repository `payments-api` trên Bitbucket. Yêu cầu `PAY-142`: chặn hoàn tiền do người không sở hữu giao dịch thực hiện. Nhánh ổn định là `main`, nhóm chạy kiểm thử qua Bitbucket Pipelines, và PR cần được review trước khi merge.

**Bước 1 — Quản trị viên chuẩn bị quy trình.** Nhóm phát triển có quyền đóng góp lên branch tính năng; nhánh `main` được bảo vệ. Quản trị viên cấu hình quy tắc PR và merge checks phù hợp gói dịch vụ, ví dụ cần ít nhất một reviewer độc lập chấp thuận, xử lý xong task quan trọng và CI đạt. Quy tắc này được nhóm thống nhất trước khi có PR, tránh thay đổi tùy hứng để hợp thức hóa một lần merge.

**Bước 2 — Lập trình viên tạo PR.** Tác giả tạo branch, bổ sung kiểm tra quyền ở server, thêm test trường hợp người dùng B cố hoàn tiền giao dịch của A, đẩy code và mở PR. Mô tả PR nhắc đến thay đổi phản hồi API, kiểm thử đã chạy và cách theo dõi lỗi sau triển khai.

**Bước 3 — Hệ thống tự động chạy.** Pipeline có thể kiểm tra lint, unit test, integration test, kiểm tra phụ thuộc hoặc build. Nếu một test lỗi, tác giả xem log, xác định nguyên nhân và cập nhật branch. Nếu runner mất kết nối, nhóm phụ trách CI xử lý sự cố runner; reviewer không được coi build chưa chạy là build đã đạt.

**Bước 4 — Reviewer đánh giá.** Reviewer đọc diff và ngữ cảnh, kiểm tra trường hợp chưa được ủy quyền, race condition, phản hồi lỗi, mức độ đầy đủ của test. Nếu phát hiện thiếu test phủ định, reviewer để lại comment rõ hành vi cần chứng minh; tác giả bổ sung test rồi nhờ review lại. Reviewer chấp thuận khi rủi ro đã được xử lý.

**Bước 5 — Merge và phát hành.** Người có quyền merge kiểm tra trạng thái PR tại thời điểm merge: commit mới nhất đã được rà soát, CI phù hợp đã đạt và các điều kiện bắt buộc được đáp ứng. Sau merge, quy trình triển khai có thể tiếp tục qua Pipelines/runner hoặc hệ thống khác theo cấu hình. Nhóm theo dõi chỉ số lỗi, liên kết PR với yêu cầu và có phương án revert nếu phát hiện sự cố.

Ví dụ về **chính sách minh họa** (không phải tệp cấu hình có thể đưa thẳng vào Bitbucket):

```text
Repository: payments-api
Protected branch: main
Direct push: chỉ cho phép đối tượng được ủy quyền theo quy trình
Pull request: dùng để trao đổi và tích hợp thay đổi vào main
Review: tối thiểu 1 chấp thuận độc lập trước merge
Checks: các task bắt buộc đã xong; CI kiểm thử đạt
Deployment: secret chỉ được cung cấp cho môi trường/công việc cần dùng
Exception: người phụ trách xác nhận, ghi lý do và rà soát sau sự cố
```

Mỗi tổ chức cần đối chiếu chính sách mong muốn với quyền, trạng thái check và tính năng được thực thi **thực sự** trong bản Bitbucket đang sử dụng.

## 7. Khi quy trình gặp vấn đề, ai xử lý?

| Tình huống | Người xử lý chính | Cách xử lý phù hợp |
| --- | --- | --- |
| PR thiếu test cho nhánh xử lý lỗi. | Lập trình viên, với yêu cầu từ reviewer. | Thêm test, chạy lại CI, trả lời comment bằng bằng chứng. |
| Reviewer tìm thấy lỗi kiểm tra phân quyền. | Reviewer nêu rủi ro; lập trình viên sửa. | Chặn việc chấp thuận cho tới khi hành vi được khắc phục và kiểm chứng. |
| Tác giả push thẳng vào `main` dù nhóm yêu cầu PR. | Quản trị viên và nhóm phụ trách repository. | Xác minh quyền hiệu lực, thiết lập/điều chỉnh branch restrictions và xử lý commit theo quy trình. |
| Pipeline báo lỗi do runner không hoạt động. | Người phụ trách CI/runner, thường phối hợp với quản trị viên. | Kiểm tra kết nối, quyền, cấu hình và log runner; chạy lại khi môi trường ổn định. |
| Reviewer đã approve nhưng PR vẫn không merge được. | Tác giả hoặc người được phân quyền merge kiểm tra; admin hỗ trợ nếu là cấu hình. | Xem còn check chưa đạt, task chưa giải quyết, thiếu quyền hoặc thay đổi commit cần rà soát lại. |
| Secret vô tình xuất hiện trong commit/log. | Người phát hiện báo ngay; quản trị/bảo mật phối hợp với tác giả. | Thu hồi hoặc xoay vòng secret, hạn chế truy cập, xử lý lịch sử/log theo quy trình bảo mật; không chỉ xóa dòng trong commit mới. |
| Bản phát hành khẩn cấp cần vượt quy trình thông thường. | Người chịu trách nhiệm sự cố và người có thẩm quyền theo chính sách. | Dùng luồng hotfix/ngoại lệ được ghi nhận, giới hạn người thao tác, kiểm thử tối thiểu cần thiết và rà soát sau sự cố. |

## 8. Checklist thực hành cho từng vai trò

**Lập trình viên — trước khi đề nghị merge**

- [ ] Branch và PR gắn với yêu cầu, diff có phạm vi rõ ràng.
- [ ] Có test cho đường đi bình thường và trường hợp lỗi/rủi ro quan trọng.
- [ ] Không lộ secret, dữ liệu cá nhân hoặc cấu hình sản xuất trong commit/log.
- [ ] Mô tả tác động, kiểm thử và hướng xử lý khi triển khai thất bại.
- [ ] Đã phản hồi các comment cần hành động; pipeline cho commit cần merge có trạng thái phù hợp.

**Người rà soát — trước khi chấp thuận**

- [ ] Hiểu yêu cầu nghiệp vụ và đường đi dữ liệu của phần mã thay đổi.
- [ ] Xem cả trường hợp ngoại lệ, phân quyền, tương thích và an toàn dữ liệu.
- [ ] Đánh giá test và kết quả CI; không suy luận "CI xanh" đồng nghĩa không còn lỗi.
- [ ] Comment rõ ràng, có thể hành động; phân biệt lỗi chặn merge với góp ý tùy chọn.
- [ ] Chấp thuận đúng phiên bản thay đổi đã đọc; yêu cầu kiểm tra lại khi diff thay đổi đáng kể.

**Quản trị viên — kiểm tra định kỳ**

- [ ] Quyền được cấp theo nhu cầu thực tế; tài khoản rời nhóm đã được thu hồi quyền.
- [ ] Nhánh quan trọng có branch restrictions và merge checks phù hợp, được xác minh khả năng thực thi.
- [ ] Token, SSH key, secret pipeline, runner và webhook có người sở hữu, phạm vi quyền và cơ chế luân chuyển.
- [ ] Có cách xem lịch sử PR, build, merge, thay đổi cấu hình và xử lý ngoại lệ khi cần.
- [ ] Quy trình khôi phục, hotfix và ứng phó lộ thông tin đã được phân công và thử nghiệm ở mức phù hợp.

## 9. Ghi nhớ

**Lập trình viên** chịu trách nhiệm chất lượng và bằng chứng của thay đổi; **reviewer** phản biện độc lập để phát hiện vấn đề trước khi mã đi vào nhánh chung; **quản trị viên** cấp quyền, bảo vệ nhánh và duy trì công cụ cộng tác an toàn. Trong Bitbucket, vai trò công việc chỉ có hiệu lực đầy đủ khi đi cùng quyền repository đúng mức, branch restrictions, merge checks, Pipeline/runner đáng tin cậy và quy trình xử lý ngoại lệ có thể truy vết. Phân công rõ người **tạo**, người **xác nhận** và người **quản lý chính sách** là nền tảng để nhóm cộng tác và phát hành mã bền vững.
