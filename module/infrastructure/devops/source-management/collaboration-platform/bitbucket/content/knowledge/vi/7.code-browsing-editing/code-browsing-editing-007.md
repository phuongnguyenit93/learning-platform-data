# Liên kết ổn định tới commit, tệp và dòng mã

Khi cộng tác phát triển trên Bitbucket, nhóm thường cần chỉ chính xác **đoạn mã nào** gây lỗi, thực hiện kiểm tra quyền hay giải thích một quyết định kỹ thuật. Câu “xem dòng 42 của `main`” có thể sai ngay sau lần merge kế tiếp: nhánh `main` đã chuyển đến commit khác, tệp có thêm dòng và vị trí mã thay đổi. Một **liên kết ổn định (permalink)** giúp người đọc quay lại **đúng phiên bản mã tại một commit xác định**, kể cả khi nhánh tiếp tục phát triển.

Bài học thuộc chương **Duyệt và sửa mã** trong mô-đun **`COLLABORATION_BITBUCKET`**. Kỹ thuật tạo liên kết tới commit, tệp và dòng mã giúp lập trình viên, reviewer, quản trị viên và nhóm vận hành trao đổi chính xác trong pull request (PR), báo cáo lỗi, tài liệu thiết kế, log Bitbucket Pipelines, webhook và quy trình phát hành. Bài học minh họa **Bitbucket Cloud**; giao diện và URL của **Bitbucket Data Center** có thể khác nên cần lấy URL thực tế trên hệ thống đang sử dụng.

## 1. Vì sao liên kết theo branch chưa đủ ổn định?

Một nhánh Git như `main` hay `feature/PAY-142-refund` chỉ là **tên tham chiếu** tới một commit. Sau `push`, merge hoặc rebase, tham chiếu có thể trỏ tới commit mới. Ngược lại, **commit ID (SHA)** nhận diện một đối tượng commit cụ thể có nội dung lịch sử xác định.

| Cách dẫn nguồn | Điều URL đang nhắm tới | Khi repository thay đổi | Cách dùng phù hợp |
| --- | --- | --- | --- |
| Nhánh `main` | Phiên bản hiện tại của `main`. | Nội dung có thể đổi sau merge. | Hướng dẫn “xem mã mới nhất”. |
| Nhánh tính năng | Commit hiện tại ở đầu nhánh. | Có thể đổi sau push/rebase/force push. | Theo dõi công việc đang phát triển. |
| Tag `v2.4.0` | Commit mà tag đang trỏ tới. | Thường được quản lý ổn định nhưng tag vẫn có thể bị thay đổi/xóa nếu không được bảo vệ. | Tài liệu cho một bản phát hành có chính sách tag. |
| **Commit SHA đầy đủ** | Đúng một đối tượng commit trong Git. | Không thay đổi nội dung của cùng SHA. | **Code review, điều tra lỗi, bằng chứng kiểm thử, tài liệu lâu dài.** |
| Liên kết đến một dòng trên commit SHA | Tệp và vị trí dòng trong snapshot của commit. | Dòng không tự “trôi” theo `main`; liên kết vẫn phụ thuộc quyền truy cập và việc đối tượng còn được lưu. | Giải thích một đoạn mã cụ thể. |

Một commit SHA không phải lời hứa rằng URL sẽ hoạt động **vĩnh viễn**. Nếu repository bị xóa, chuyển địa chỉ, quyền xem bị thu hồi hoặc commit không còn được lưu/khả dụng sau viết lại lịch sử và dọn dẹp, liên kết vẫn có thể hỏng. Tuy vậy, một SHA cố định vẫn bảo toàn **ý nghĩa phiên bản** tốt hơn tên nhánh đang di chuyển.

### 1.1. Minh họa nhánh di chuyển

```mermaid
flowchart LR
    A["Commit A: 72a…"] --> B["Commit B: 8cd…"]
    B --> C["Commit C: ef1…"]
    MAIN["main (trước merge)"] -.-> B
    MAIN2["main (sau merge)"] -.-> C
    LINK["Permalink /src/8cd…/"] -.-> B
```

Hôm nay đường dẫn `/src/main/...` có thể hiển thị nội dung từ B; sau merge, nó có thể hiển thị nội dung từ C. Đường dẫn `/src/<SHA-cua-B>/...` vẫn yêu cầu nội dung từ B nếu commit B còn truy cập được.

## 2. Phân biệt ba loại liên kết cần chia sẻ

Trong Bitbucket Cloud, một URL tham chiếu mã thường chứa workspace, repository, loại trang, revision và có thể thêm đường dẫn tệp hoặc neo dòng.

| Mục đích | Mẫu URL minh họa Bitbucket Cloud | Ý nghĩa |
| --- | --- | --- |
| **Trang commit** | `https://bitbucket.org/<workspace>/<repo>/commits/<full-sha>` | Mở thông tin commit và thay đổi liên quan. |
| **Tệp tại commit** | `https://bitbucket.org/<workspace>/<repo>/src/<full-sha>/<path/to/file>` | Mở phiên bản của tệp trong snapshot commit. |
| **Dòng tại commit** | `https://bitbucket.org/<workspace>/<repo>/src/<full-sha>/<path/to/file>#<filename>-<line>` | Mở cùng snapshot và nhắm tới một dòng; phần neo có thể do giao diện tạo. |
| **Tệp tại branch** | `https://bitbucket.org/<workspace>/<repo>/src/main/<path/to/file>` | Xem tệp ở trạng thái hiện tại của nhánh `main`. |

Các chuỗi trong dấu `<...>` là **chỗ cần thay thế**, không phải URL đã xác minh hay địa chỉ của repository thật. Ví dụ `<full-sha>` cần được thay bằng commit ID thực tế, `<workspace>` bằng ID workspace và `<repo>` bằng slug repository.

**Lưu ý về cú pháp dòng:** Tài liệu Atlassian cho Bitbucket Cloud minh họa neo như `#test_auth.py-29`, không phải mặc định `#L29` như một số nền tảng Git khác. Nếu chọn nhiều dòng, cách mã hóa URL có thể do giao diện quyết định; nên **chọn dòng trong giao diện rồi sao chép địa chỉ trình duyệt**, thay vì tự đoán cú pháp neo dải dòng.

Tài liệu chính thức: [Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/).

## 3. Tạo liên kết đến một commit

Một URL commit phù hợp khi bạn muốn giải thích **toàn bộ thay đổi**, chẳng hạn “commit nào thêm điều kiện xác thực?” hoặc “pipeline nào chạy cho bản đã phát hành?”.

### 3.1. Lấy trực tiếp từ giao diện

1. Mở đúng **workspace** và **repository** trong Bitbucket Cloud.
2. Mở mục **Commits**; nếu cần, chọn đúng branch hoặc tìm commit theo commit message/ID.
3. Mở commit cần tham chiếu, kiểm tra nội dung thay đổi và thông tin tác giả/ngày.
4. Sao chép URL trang commit từ trình duyệt hoặc tính năng chia sẻ có sẵn.
5. Kiểm tra URL chứa định danh commit thay vì một trang chỉ tới branch hiện tại.

Ví dụ cấu trúc:

```text
https://bitbucket.org/acme-engineering/payments-api/commits/<full-sha>
```

Trên Bitbucket Cloud, trang danh sách commit có thể hiển thị SHA viết tắt. Để chia sẻ bằng chứng chính xác hơn, mở **trang chi tiết commit**, nơi URL có thể chứa SHA đầy đủ. Không tự suy ra SHA chỉ từ tên branch.

### 3.2. Lấy SHA bằng Git

Trong bản sao repository đang làm việc:

```bash
# SHA của commit HEAD hiện tại.
git rev-parse HEAD

# Cập nhật remote-tracking refs rồi lấy SHA mà origin/main đang trỏ tới.
git fetch origin
git rev-parse origin/main

# Xem commit gần nhất đã chỉnh một tệp cụ thể.
git log -1 --format='%H %s' -- src/refunds/authorize.ts
```

Phân biệt:

- `git rev-parse HEAD` phản ánh **HEAD của máy hiện tại**, có thể chưa được push.
- `git rev-parse origin/main` phản ánh remote-tracking ref **sau lần fetch gần nhất**; trước khi fetch có thể đã cũ.
- `git log -1 -- <path>` lấy commit gần nhất **tác động tới tệp**, có thể khác SHA của phiên bản đang chạy hoặc của đầu nhánh.

Khi cần dẫn tới **đúng mã đã deploy**, lấy commit ID từ build/release/deployment tương ứng, không mặc nhiên lấy HEAD của `main` hiện tại.

## 4. Tạo liên kết ổn định tới một tệp

Một URL trỏ tới tệp chứa hai thông tin quan trọng: **đường dẫn tệp bên trong repository** và **revision cố định**.

Giả sử repository minh họa `acme-engineering/payments-api` chứa tệp `src/refunds/authorize.ts`. Hãy mở **Source**, chọn revision/commit muốn xem, đi qua thư mục tới tệp, rồi sao chép địa chỉ URL. Trước khi gửi link, kiểm tra đoạn `/src/<full-sha>/` là SHA cần dẫn.

```text
# Dạng theo branch: nội dung sẽ thay đổi khi main di chuyển.
https://bitbucket.org/acme-engineering/payments-api/src/main/src/refunds/authorize.ts

# Dạng cố định theo commit: thay <full-sha> bằng SHA đã kiểm tra.
https://bitbucket.org/acme-engineering/payments-api/src/<full-sha>/src/refunds/authorize.ts
```

Một số phiên bản giao diện có thể hiển thị thêm query parameter như `?fileviewer=file-view-default`; đây là cấu hình trình xem tệp, không thay đổi thực tế rằng **revision trong URL** mới quyết định snapshot.

### 4.1. Khi tệp đã bị đổi tên hoặc di chuyển

Đường dẫn tệp là đường dẫn **tại commit được chọn**. Nếu `src/refunds/authorize.ts` được chuyển thành `src/domain/refunds/policy.ts` ở commit sau, permalink tới commit cũ vẫn trỏ vào đường dẫn cũ của snapshot đó, nếu commit còn truy cập được.

Để truy vết tên tệp qua lịch sử Git khi cần:

```bash
git log --follow -- src/domain/refunds/policy.ts
```

`--follow` có thể giúp tìm lịch sử đổi tên cho **một tệp**, nhưng không đảm bảo phát hiện mọi trường hợp tách/gộp/chuyển mã phức tạp. Nếu người đọc đang ở nhánh mới và không tìm thấy tệp, hãy đối chiếu commit và đường dẫn của permalink trước khi kết luận liên kết sai.

## 5. Liên kết chính xác tới một dòng hoặc dải dòng

Link tới dòng phù hợp cho code review, thảo luận lỗi, giải thích điểm kiểm tra quyền hoặc dẫn chứng từ log sản xuất. **Chọn đúng commit trước rồi mới chọn dòng**, vì số dòng chỉ có ý nghĩa đối với phiên bản tệp cụ thể.

### 5.1. Thao tác trên Bitbucket Cloud

1. Mở repository, chuyển tới revision/commit đã xác định và mở tệp bằng trang **Source**.
2. Tìm hàm/điều kiện cần chỉ ra và kiểm tra ngữ cảnh lân cận.
3. Nhấp vào **số dòng** muốn dẫn.
4. Nếu muốn chọn nhiều dòng, dùng **Shift** hoặc **Ctrl** trên Windows; trên macOS dùng **Shift** hoặc **Command** theo cách mà giao diện cung cấp.
5. Sao chép URL trên thanh địa chỉ **sau khi chọn dòng**. Dán vào cửa sổ khác để kiểm tra đúng commit, tệp và dòng.

Ví dụ một dòng theo cấu trúc được tài liệu Atlassian mô tả:

```text
https://bitbucket.org/acme-engineering/payments-api/src/<full-sha>/src/refunds/authorize.ts#authorize.ts-42
```

Với dải dòng, **không ép** liên kết vào mẫu chỉ một dòng; sao chép URL do giao diện tạo sau khi chọn vùng. Cần lưu ý tùy kiểu tệp hoặc chế độ xem, trình xem có thể không hỗ trợ đánh dấu dòng giống tệp văn bản thường; lúc đó hãy gửi permalink tệp cùng chỉ dẫn dòng/hàm trong phần mô tả.

### 5.2. Dẫn một đoạn mã trong báo cáo lỗi

Một bình luận hữu ích nêu cả vị trí lẫn ý nghĩa:

> **Điểm nghi vấn:** `authorize.ts` tại commit `<full-sha>`, dòng 42–49: điều kiện hiện tại chỉ so `userId` từ request. Cần kiểm tra danh tính đã xác thực phía server và thêm test người dùng khác truy cập giao dịch.

Đính kèm URL tệp/dòng phù hợp và trường hợp tái hiện. Nhờ commit cố định, người xử lý có thể nhìn đúng phiên bản mã mà người báo lỗi đã đọc, kể cả khi nhóm đã sửa trên `main`.

### 5.3. Số dòng ở diff khác số dòng trong source

Trong tab **Files changed** của PR hoặc trang diff, số dòng có thể ứng với:

- **Bên cũ** (đoạn mã bị xóa/sửa trước thay đổi).
- **Bên mới** (mã sau thay đổi).
- Vùng *context* giữa hai commit.

Do đó, “dòng 42 của diff” chưa chắc là “dòng 42 của tệp ở HEAD của nhánh”. Khi cần bằng chứng tái lập lâu dài, mở **tệp ở commit cụ thể**, chọn đúng vị trí ở phiên bản đó rồi sao chép link. Bình luận gắn với diff vẫn hữu ích cho vòng review đang diễn ra, nhưng có thể bị đánh dấu *outdated* sau khi tác giả cập nhật PR.

## 6. Kiểm tra tính chính xác của permalink bằng Git

Khi phải đối chiếu một link với mã trên máy mà không phụ thuộc vào vị trí dòng ở giao diện, Git cung cấp những phép kiểm tra chỉ đọc:

```bash
# Xem thông tin commit chính xác.
git show --no-patch --format=fuller <full-sha>

# Xem toàn bộ nội dung tệp như nó tồn tại tại commit.
git show <full-sha>:src/refunds/authorize.ts

# Xem lịch sử commit của một tệp (có thể theo dõi rename).
git log --follow --oneline -- src/refunds/authorize.ts

# Ai đã thay đổi đoạn dòng ở snapshot đang xét?
git blame -L 40,49 <full-sha> -- src/refunds/authorize.ts
```

Chú ý:

- `git show <sha>:<path>` yêu cầu đường dẫn **tương đối từ gốc repository tại commit đó**; tệp phải tồn tại trong snapshot tương ứng.
- `git blame -L` giúp truy vết commit gốc liên quan đến các dòng đang xem; đó là tín hiệu điều tra, **không đồng nghĩa tác giả commit chịu toàn bộ trách nhiệm lỗi**.
- Nếu máy chưa có commit tương ứng, cần fetch từ remote có quyền truy cập; nếu commit đã bị dọn dẹp hoặc không còn trên remote, không thể chỉ dựa vào SHA để đọc lại.
- Git không có cú pháp “đi tới dòng” bằng URL; neo `#...` là tính năng trình xem web của Bitbucket.

Thử nghiệm đọc riêng tệp bằng `git show` không thay đổi worktree, hữu ích khi điều tra phiên bản production mà không muốn checkout commit cũ lên nhánh đang làm.

## 7. Chia sẻ permalink trong PR và code review

Người rà soát thường làm việc song song với tác giả. Một PR có thể nhận thêm commit nhiều lần trước khi merge. Nên chọn loại liên kết tùy mục tiêu:

| Trường hợp | Loại liên kết nên dùng | Lý do |
| --- | --- | --- |
| Yêu cầu sửa một dòng trong diff hiện tại. | Bình luận trực tiếp tại dòng trong **Files changed** của PR. | Giữ thảo luận và trạng thái task trong ngữ cảnh review. |
| Giải thích một quyết định dựa trên phiên bản mã đã kiểm tra. | Permalink tới **tệp/dòng tại commit SHA**. | Người đọc sau này thấy đúng mã đã được đánh giá. |
| Giải thích toàn bộ một lần sửa lỗi. | Link **commit** và PR tương ứng. | Có lịch sử thay đổi, thảo luận và kiểm tra liên quan. |
| Viết tài liệu “vị trí mã mới nhất”. | Link branch `main`, ghi rõ đây là vị trí động. | Người đọc cần mã hiện tại hơn là snapshot cũ. |
| Viết RCA/báo cáo sự cố bản phát hành. | Link **commit triển khai** + tệp/dòng + pipeline/deployment. | Liên kết bằng chứng lỗi với đúng bản đang chạy. |

Không nên chỉ gửi đường dẫn tới PR rồi viết “vấn đề ở dòng 63” nếu PR còn thay đổi; hãy ghi rõ **commit nào** và dùng comment trong PR hoặc permalink tương ứng.

### 7.1. Mẫu comment review ngắn

```text
Vấn đề: Điều kiện phân quyền chưa xử lý yêu cầu của người không sở hữu giao dịch.
Phiên bản: commit <full-sha> trên payments-api.
Vị trí: <URL tới authorize.ts ở đúng commit và dòng>.
Tác động: Có thể hoàn tiền giao dịch ngoài phạm vi được cấp.
Đề nghị: So danh tính đã xác thực với chủ sở hữu; bổ sung unit/integration test.
Theo dõi: PR #<id> và kết quả Bitbucket Pipelines cho cùng commit.
```

Một bình luận như vậy chỉ rõ phiên bản, vị trí, lý do và điều kiện xử lý. Reviewer có thể quay lại bằng chứng ban đầu ngay cả khi tác giả đã cập nhật nhiều commit sau đó.

## 8. Từ log, webhook và pipeline đến đúng đoạn mã

Trong môi trường CI/CD, điểm cần thiết nhất là **gắn artifact hoặc sự kiện với SHA của mã tạo ra chúng**. Nếu chỉ lưu tên nhánh, khi triage một lỗi xuất hiện vài tuần trước có thể không tái hiện được.

Bitbucket Pipelines cung cấp biến mặc định `BITBUCKET_COMMIT` chứa commit đã kích hoạt build. Có thể ghi nhận commit này trong metadata của artifact hoặc báo cáo kiểm thử (không cần in credential):

```yaml
# Đoạn cấu hình minh họa cho Bitbucket Pipelines (Linux shell).
pipelines:
  default:
    - step:
        name: Record source revision
        script:
          - echo "Building commit $BITBUCKET_COMMIT"
          - printf '%s\n' "$BITBUCKET_COMMIT" > build-commit.txt
        artifacts:
          - build-commit.txt
```

Khi nhận lỗi production, kết hợp các trường sau:

| Thông tin | Tại sao cần |
| --- | --- |
| **Workspace + repository slug** | Chọn đúng kho chứa mã, tránh nhầm các service tên giống nhau. |
| **Commit SHA của artifact/deployment** | Chọn đúng phiên bản đã chạy. |
| **Đường dẫn tệp** | Chọn đúng thành phần, ví dụ `src/refunds/authorize.ts`. |
| **Số dòng hoặc function** | Đưa người xử lý đến đoạn liên quan. |
| **Build/deployment ID** | Kiểm tra test, release, môi trường và thời gian phát hành. |

Webhook push/PR thường chứa metadata commit/revision và repository; hệ thống nhận có thể lưu những giá trị đó cùng sự kiện hoặc deployment. **Không** dựa vào webhook như nguồn xác thực độc lập cho hành động nhạy cảm nếu chưa xác minh nguồn webhook, quyền và tính toàn vẹn thông điệp.

### 8.1. Tạo URL từ metadata trong hệ thống nội bộ

Nếu tích hợp cần tạo liên kết tự động, sử dụng các trường đã **xác minh** (workspace, repo slug, full SHA, path, dòng) và URL template của Bitbucket Cloud:

```text
https://bitbucket.org/<workspace>/<repo>/src/<full-sha>/<repo-relative-path>
```

Nếu có số dòng, có thể dùng neo theo tài liệu chính thức hoặc ưu tiên URL đã được giao diện Bitbucket tạo và kiểm tra. Hãy mã hóa URL đúng chuẩn đối với tên thư mục/tệp có khoảng trắng hay ký tự đặc biệt; không nối chuỗi với input không được kiểm soát rồi dùng làm redirect/open link. Giữ nguyên chữ hoa/thường và path tại commit được tham chiếu.

**Tránh:** đưa access token, mật khẩu, email riêng tư hoặc dữ liệu khách hàng vào URL hay thông báo lỗi. Link tới repository private vẫn đòi quyền đọc; sở hữu một URL không tự cấp quyền truy cập. Người xem tài liệu Jira hoặc báo cáo giám sát cũng không mặc nhiên có quyền xem repo Bitbucket.

## 9. Giới hạn và những tình huống liên kết không còn mở được

“Ổn định” cần được hiểu là **ổn định về phiên bản mã được chọn**, không phải bảo đảm mọi đường dẫn web tồn tại bất kể thay đổi hạ tầng.

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Link mở đúng tệp nhưng nội dung khác hôm trước. | URL đang dùng `/src/main/` hoặc branch khác, không phải SHA. | Mở commit cụ thể và sao chép permalink theo SHA. |
| Link báo 404/không có quyền với người khác. | Repo private, thiếu quyền, đổi workspace/slug hoặc commit không còn khả dụng. | Kiểm tra quyền truy cập và địa chỉ repo; không công khai hóa kho chỉ để “sửa” link. |
| Link dòng không cuộn/đánh dấu đúng. | Neo dòng sai kiểu, tệp đã đổi hoặc URL được soạn thủ công. | Chọn lại dòng ở đúng commit trong giao diện và copy URL thật. |
| Tệp không tồn tại tại SHA. | Dẫn path của bản mới vào commit cũ; tệp đã được tạo/đổi tên sau đó. | Dùng đường dẫn theo snapshot commit đã chọn; tra lịch sử tệp. |
| SHA không tìm được sau force push/rebase. | Commit trở thành không được tham chiếu và bị dọn dẹp theo chính sách Git/server. | Tìm artifact, mirror hoặc bản sao còn commit; dùng release/tag quản lý được trong tương lai. |
| Link tới PR diff trở nên “outdated”. | Tác giả push thêm commit hoặc đổi context diff. | Dùng link snapshot theo commit cùng thảo luận trong PR. |
| URL Data Center không giống mẫu Cloud. | Khác phiên bản/nền tảng/URL base/định tuyến. | Mở trang commit/file tại hệ thống thực và dùng tính năng copy link/permalink của giao diện đó. |

### 9.1. Ảnh hưởng khi repository được chuyển chủ

Trong Bitbucket Cloud, chuyển repository sang workspace khác có thể làm thay đổi URL kho; người dùng và tích hợp có thể phải cập nhật link, clone URL hoặc quyền truy cập. Khi giữ liên kết cho tài liệu kiến trúc hoặc hậu kiểm lâu dài, tổ chức có thể duy trì một **chỉ mục nội bộ** ánh xạ kho/commit gốc sang vị trí hiện tại và bảo quản artifact nguồn theo chính sách lưu trữ.

Không nên xóa lịch sử Git hay di chuyển repo chỉ để làm một link “đẹp hơn”. Cần đánh giá tác động tới PR, CI/CD, webhook, quyền và tài liệu trước khi đổi địa chỉ repository.

## 10. Bài tập thực hành: báo cáo một lỗi phân quyền

Giả sử nhóm `Payments` có repo private `acme-engineering/payments-api`. Người rà soát muốn dẫn chính xác đến hàm `authorizeRefund` trong `src/refunds/authorize.ts`, rồi chia sẻ với người sửa và nhóm vận hành.

**Bước 1 — Tìm commit cần đánh giá.** Mở PR liên quan, vào danh sách commit và xác định SHA của phiên bản mà reviewer đang đọc. Không dùng HEAD của `main` nếu đây không phải mã đã đưa lên production hoặc đang nằm trong PR.

**Bước 2 — Mở tệp tại commit.** Từ Source/commit, tìm `src/refunds/authorize.ts`. Đối chiếu URL có `/src/<full-sha>/` và đúng path.

**Bước 3 — Chọn dòng.** Chọn dòng chứa điều kiện phân quyền (giả sử dòng 42), sau đó copy URL của trình duyệt. Nếu cần dẫn 42–49, chọn nhiều dòng trong giao diện trước khi copy.

**Bước 4 — Kiểm tra liên kết.** Mở link ở một tab mới và xác nhận tệp, commit, vùng dòng được chọn. Nếu người nhận có quyền truy cập khác nhau, nhờ người được cấp quyền kiểm tra thay vì thay đổi visibility của repo.

**Bước 5 — Viết comment.** Mô tả hành vi sai, cách tái hiện, URL theo SHA và đề nghị bổ sung test. Đánh dấu task/reviewer cần giải quyết theo quy trình của nhóm.

**Bước 6 — Đối chiếu bằng Git.** Trên bản clone có SHA tương ứng, dùng `git show <full-sha>:src/refunds/authorize.ts` để xem snapshot và `git blame -L 40,49 <full-sha> -- src/refunds/authorize.ts` để tìm lịch sử dòng khi cần.

**Bước 7 — Gắn với phát hành.** Nếu lỗi đã vào production, lấy commit từ metadata triển khai hoặc `BITBUCKET_COMMIT` của build tương ứng rồi tạo **permalink thứ hai** đến mã đã triển khai. Điều này phân biệt mã lỗi ở production với bản đã được sửa trong PR.

**Tiêu chí đạt:** Có ít nhất một link commit và một link tệp/dòng dùng SHA; người đọc xác nhận đúng snapshot; bình luận chứa bối cảnh và điều kiện xử lý; không xuất hiện secret hoặc liên kết giả định cấp quyền cho người không được phép.

## 11. Checklist trước khi chia sẻ liên kết mã

**Chọn revision**

- [ ] Đã xác định đúng workspace và repository.
- [ ] Đã phân biệt link nhánh “mã mới nhất” với link SHA “snapshot cụ thể”.
- [ ] SHA tương ứng với mã được review, test hoặc triển khai mà tài liệu đang đề cập.
- [ ] Nếu cần minh chứng dài hạn, đã ưu tiên SHA đầy đủ thay vì chỉ tên branch hoặc hash viết tắt.

**Chọn tệp và dòng**

- [ ] Path của tệp đúng với snapshot của commit được chọn.
- [ ] Đã chọn dòng/dải dòng trên trang Source hoặc viewer tương ứng.
- [ ] Đã sao chép URL từ giao diện và mở thử ở tab khác.
- [ ] Đã phân biệt số dòng bên cũ/bên mới trong diff với số dòng của tệp nguồn.
- [ ] Đã ghi thêm lý do, hành vi và bối cảnh, không chỉ dán URL trống.

**Cộng tác và vận hành**

- [ ] Link tới repo private chỉ chia sẻ trong phạm vi được phép, không lộ thông tin nhạy cảm.
- [ ] Người nhận có quyền truy cập repo và không bị nhầm quyền Jira với Bitbucket.
- [ ] Với lỗi sản xuất, đã đính kèm commit build/deployment và môi trường liên quan.
- [ ] Nếu repo đổi địa chỉ hoặc mã bị rewrite, đã cập nhật chỉ mục tài liệu phù hợp.
- [ ] Không đưa token/credential vào URL hoặc log của công cụ tạo permalink tự động.

## 12. Tài liệu tham khảo

- [Atlassian — Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/): cấu trúc URL `/src/<revision>/<path>`, neo dòng và cách chọn nhiều dòng trên Windows/macOS.
- [Atlassian — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/): duyệt Source, lịch sử, commit và thay đổi qua PR.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): biến mặc định `BITBUCKET_COMMIT` của Pipelines.
- [Atlassian — Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/): tác động của chuyển chủ repository tới URL và quyền.
- [Atlassian — Search in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/): cách tìm tệp và mã trong repository.

## 13. Ghi nhớ

Để liên kết tới **đúng phiên bản mã**, hãy xác định **workspace + repository + commit SHA + path + dòng**, rồi sao chép URL đã được kiểm tra từ Bitbucket. Liên kết theo branch tiện để xem mã mới nhất nhưng có thể thay đổi nội dung; liên kết theo SHA phù hợp với code review, báo cáo lỗi, tài liệu kỹ thuật và truy vết bản phát hành. Chọn dòng trên **snapshot của commit**, phân biệt với dòng trong PR diff, và luôn cung cấp bối cảnh về mục đích liên kết. Permalink chỉ giúp cố định phiên bản được tham chiếu; việc mở được trang còn phụ thuộc quyền repository, sự tồn tại của commit và địa chỉ kho mã.
