# Phân biệt bình luận chung và bình luận theo dòng

Khi review một pull request (PR) trong Bitbucket, người kiểm tra mã thường có hai loại phản hồi rất khác nhau. Họ có thể muốn hỏi **“Lần thay đổi này có ảnh hưởng API client không?”** — một vấn đề áp dụng cho toàn PR. Hoặc họ có thể muốn chỉ vào một điều kiện `if` cụ thể để hỏi **“Giá trị bằng 0 có bị bỏ sót tại dòng này không?”** — một vấn đề gắn với đoạn mã. Đặt phản hồi vào đúng vị trí giúp tác giả hiểu nhanh, người review theo dõi được cách xử lý và nhóm lưu lại lý do của quyết định kỹ thuật.

Bài thuộc chương **Rà soát mã** của mô-đun **COLLABORATION_BITBUCKET**. Trong quy trình cộng tác qua workspace, repository Git, phân quyền, branch, pull request, code review và merge checks, Bitbucket cung cấp công cụ thảo luận ở nhiều cấp. Nội dung sau tập trung vào **Bitbucket Cloud**; Bitbucket Data Center có các khả năng tương tự nhưng tên và vị trí thao tác phụ thuộc phiên bản và cấu hình.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **bình luận toàn PR**, **bình luận ở cấp tệp** và **bình luận theo dòng hoặc dải dòng mã**.
2. Chọn vị trí bình luận theo phạm vi vấn đề và mục đích phản hồi.
3. Tạo, trả lời, giải quyết, mở lại và tìm bình luận trong giao diện PR của Bitbucket Cloud.
4. Hiểu vì sao bình luận theo dòng có thể trở thành **outdated** khi nhánh nguồn thay đổi.
5. Phân biệt **comment**, **comment thread**, **task**, **approval**, **changes requested** và **merge check**.
6. Viết phản hồi code review cụ thể, tôn trọng, có thể kiểm chứng và lưu được ngữ cảnh.
7. Áp dụng hai kiểu bình luận trong một tình huống PR có tác giả, reviewer và kiểm thử.

## 2. Các cấp bình luận trên một pull request

Bitbucket Cloud hỗ trợ **ba cấp bình luận** trên PR, không chỉ hai:

| Cấp | Vị trí trong giao diện | Phù hợp khi | Ngữ cảnh được gắn |
| --- | --- | --- | --- |
| **Bình luận chung của PR** (*pull request-level/general comment*) | **Overview → Activity** của PR. | Hỏi về thiết kế, phạm vi, kế hoạch kiểm thử, API contract, vận hành hoặc quyết định ảnh hưởng nhiều tệp. | Toàn bộ đề xuất thay đổi, không neo vào một dòng tệp. |
| **Bình luận ở cấp tệp** (*file-level comment*) | Header của tệp trên **Files changed → Add comment**. | Cần nhận xét toàn bộ một tệp nhưng không có một dòng đại diện, ví dụ cấu trúc test suite hoặc trách nhiệm module. | Một tệp trong diff. |
| **Bình luận theo dòng/dải dòng** (*inline/code-level comment*) | Bấm dấu **+** cạnh dòng trong diff; kéo chọn nếu cần nhiều dòng. | Chỉ ra lỗi hoặc đề xuất sửa cụ thể tại điều kiện, đoạn xử lý hoặc test. | Một hoặc nhiều dòng tại một phiên bản của diff. |

Điểm chung: cả ba đều là **comment trong PR** và người dùng có thể trả lời/đối thoại. Điểm khác: **phạm vi neo bình luận** và khả năng tìm lại bối cảnh mã. Khi người review nói “bình luận chung” trong bài này, ta hiểu là bình luận **ở cấp toàn PR**, không phải “bất kỳ bình luận nào”.

```mermaid
flowchart TD
    PR["PR #42<br/>PAY-184: Validate cart quantity"]
    GEN["Bình luận chung<br/>Ảnh hưởng API client?"]
    FILE["Bình luận cấp tệp<br/>Test suite thiếu nhóm test biên?"]
    LINE["Bình luận theo dòng<br/>quantity = 0 bị bỏ sót?"]
    DIFF["Files changed<br/>test/checkout.spec.ts"]
    CODE["Dòng kiểm tra trong diff<br/>if quantity < 0"]
    PR --> GEN
    PR --> DIFF
    DIFF --> FILE
    DIFF --> CODE
    CODE --> LINE
```

Sơ đồ chỉ mô tả **ngữ cảnh đặt comment**, không phải các quyền hay trạng thái được kế thừa. Một bình luận cấp PR có thể nói về đoạn mã cụ thể, nhưng sẽ kém chính xác hơn inline comment nếu không kèm đường dẫn và số dòng.

### 2.1. Ví dụ chọn cấp bình luận

| Điều muốn nói | Cấp nên dùng | Lý do |
| --- | --- | --- |
| “Thay đổi này có cần cập nhật tài liệu API không?” | **Chung của PR** | Cần xem xét tác động xuyên nhiều tệp và hệ thống. |
| “Toàn bộ tệp test này nên dùng cùng một quy ước đặt tên case.” | **Cấp tệp** | Áp dụng cho tệp, không riêng một dòng. |
| “`quantity < 0` bỏ sót trường hợp `quantity = 0`; đề nghị sửa và thêm test.” | **Theo dòng** | Gắn trực tiếp với điều kiện sai. |
| “Đã chạy end-to-end test trên staging chưa?” | **Chung của PR** | Hỏi về chứng cứ kiểm thử của cả thay đổi. |
| “Biến `total` đang dùng đơn vị đồng hay xu?” | **Theo dòng** | Bối cảnh là phép tính hoặc tên biến cụ thể. |
| “Tệp này chứa cả logic validate và truy cập database, có nên tách module không?” | **Cấp tệp**, hoặc chung nếu ảnh hưởng kiến trúc nhiều tệp | Nhận xét về trách nhiệm module, không chỉ một biểu thức. |
| “Sau khi sửa logic lỗi, vui lòng ghi chú migration và kế hoạch rollback.” | **Chung của PR** | Liên quan quy trình triển khai, không có dòng mã duy nhất. |

**Nguyên tắc chọn:** Bình luận tại **phạm vi nhỏ nhất vẫn chứa đủ ngữ cảnh cho người đọc**. Nếu vấn đề trải qua nhiều tệp, dùng bình luận chung hoặc bình luận tệp kèm liên kết tới các đoạn liên quan. Nếu vấn đề thực sự nằm ở một dòng, ưu tiên inline comment.

## 3. Chuẩn bị xem PR trên Bitbucket Cloud

Giả sử nhóm Payments có repository private `acme-eng/checkout-api`. An tạo PR giả định **#42**, đưa nhánh `feature/PAY-184-cart-validation` vào `main`. Bình là người review, có quyền **Read** phù hợp với repository.

1. Đăng nhập **Bitbucket Cloud** và mở đúng repository.
2. Chọn **Pull requests**, mở PR cần xem; kiểm tra **title, source branch và destination branch** để không nhận xét nhầm đề xuất.
3. Mở tab **Overview** để đọc mô tả và dòng **Activity**: những bình luận ở cấp PR, phản hồi, task và các hoạt động liên quan.
4. Mở tab **Files changed** để xem cây tệp bên trái và diff của các tệp bị thay đổi.
5. Khi cần đối chiếu lịch sử, mở **Commits** và xem commit gần nhất; đừng giả định tất cả bình luận cũ còn đúng với commit mới.
6. Nếu PR có nhiều tệp, dùng **Filter files** để lọc tên tệp hoặc **Search changes** để tìm chuỗi trong các dòng thay đổi khi giao diện hỗ trợ.

Bitbucket Cloud cho người có quyền **Read hoặc cao hơn** bình luận vào PR. **Quyền bình luận không đồng nghĩa có thể push code, thay đổi cấu hình repository hoặc merge vào nhánh được bảo vệ.** Những hành động đó còn chịu quyền repository/project và branch restrictions.

## 4. Bình luận chung: thảo luận ở cấp toàn PR

### 4.1. Cách thêm bình luận chung

1. Mở PR và chuyển tới **Overview**.
2. Trong **Activity**, chọn vùng nhập **“What do you want to say?”** hoặc hộp bình luận tương đương.
3. Viết nội dung phản hồi. Dùng editor để định dạng, đề cập người liên quan bằng `@mention` khi cần và đảm bảo không đính kèm dữ liệu bí mật.
4. Gửi ngay bằng thao tác thêm comment, hoặc đưa nó vào lượt **Start review / Finish Review** nếu bạn muốn gom nhiều phản hồi.
5. Kiểm tra bình luận đã xuất hiện trong Activity và đúng PR; tác giả có thể **Reply** để tiếp tục trao đổi.

Giao diện có thể đổi nhãn hoặc vị trí theo phiên bản. Hãy tìm khu vực **Activity của PR**, không nhầm ô bình luận chung với editor đang gắn vào một dòng của diff.

### 4.2. Khi nào bình luận chung đặc biệt hữu ích?

- **Xác minh mục tiêu:** “Theo PAY-184, API phải từ chối cả số âm và số bằng 0, đúng không?”
- **Phạm vi:** “PR này đồng thời thay đổi quy tắc thuế và logic validate giỏ hàng; có thể tách phần thuế không?”
- **Phụ thuộc:** “Client mobile hiện chưa xử lý mã lỗi mới; dự kiến phối hợp phát hành thế nào?”
- **Bằng chứng:** “Bộ test nào đã chạy trên commit mới nhất? Có kiểm thử tương thích ngược không?”
- **Quyết định:** “Nhóm thống nhất giữ schema cũ trong đợt này, tạo issue riêng để thay đổi schema sau.”

Một bình luận chung có thể dẫn link tới tệp, PR khác hoặc Jira issue. Khi nêu một lỗi cụ thể ở một dòng, bạn nên **chuyển sang inline** để người xử lý không phải tự tìm kiếm.

### 4.3. Ví dụ bình luận chung tốt

> PR đã xử lý điều kiện quantity không hợp lệ. Nhờ tác giả làm rõ mã lỗi API trả về, tác động tới client hiện tại và kết quả test trên commit mới nhất trước khi merge.

Bình luận này đề cập **tiêu chí chấp nhận cho toàn thay đổi**. Nó không gắn với riêng một lệnh `if` nên đặt ở Overview hợp lý.

## 5. Bình luận theo dòng: phản hồi trực tiếp trên diff

### 5.1. Cách tạo inline comment

1. Mở PR → **Files changed**.
2. Từ cây tệp, chọn tệp có vấn đề, ví dụ `src/checkout/validate-cart.ts`.
3. Chọn đúng phiên bản diff cần review; quan sát dòng được thêm/xóa và ngữ cảnh xung quanh.
4. Bấm dấu **+** gắn với dòng muốn nhận xét. Nếu cần chọn nhiều dòng, bấm dấu **+** ở dòng đầu rồi kéo chọn vùng tương ứng theo thao tác giao diện.
5. Nhập nhận xét mô tả **vấn đề cụ thể**, **tình huống gây lỗi** và **đề nghị có thể kiểm tra**.
6. Chọn **Add comment** nếu muốn gửi ngay, hoặc **Start review** để thêm vào một lượt review và gửi cùng các nhận xét khác qua **Finish Review**.
7. Kiểm tra comment xuất hiện dưới đúng dòng/dải dòng, không nhầm phía code cũ và code mới.

Tùy chế độ xem diff **unified** hoặc **side-by-side**, vị trí hiển thị bình luận khác nhau. Với side-by-side, một cột thể hiện nội dung trước thay đổi và cột còn lại thể hiện nội dung mới. Cần ghi rõ bạn đang đề cập phần **bị xóa** hay phần **được thêm**.

### 5.2. Ví dụ: thiếu trường hợp bằng 0

Mã minh họa do tác giả đề xuất:

```typescript
export function validateQuantity(quantity: number): void {
  if (quantity < 0) {
    throw new Error("Quantity must be positive");
  }
}
```

Yêu cầu nghiệp vụ: số lượng phải **lớn hơn 0**. Reviewer nên bình luận ngay tại dòng `if (quantity < 0)`:

> Điều kiện này chưa từ chối quantity = 0, trong khi PAY-184 yêu cầu quantity > 0. Đề nghị dùng điều kiện bao gồm 0 và bổ sung test cho -1, 0, 1.

Một bản sửa minh họa:

```typescript
export function validateQuantity(quantity: number): void {
  if (quantity <= 0) {
    throw new Error("Quantity must be positive");
  }
}
```

Đây là **bài toán minh họa**. Trong dự án thật, còn cần quyết định cách xử lý `NaN`, số thập phân, kiểu dữ liệu đầu vào và mã lỗi API theo hợp đồng nghiệp vụ. Inline comment giúp chỉ đúng điều kiện cần sửa, còn thảo luận về toàn bộ contract API có thể được đặt ở bình luận chung.

### 5.3. Nếu cần bình luận trên nhiều dòng

Giả sử đoạn mã tính tiền gồm ba bước: đọc đơn giá, tính tổng và làm tròn. Khi vấn đề nằm ở cả ba dòng — chẳng hạn quy đổi đơn vị tiền không nhất quán — chọn **dải dòng** rồi mô tả quan hệ giữa các bước thay vì để lại ba comment trùng lặp.

Chỉ dùng multi-line comment nếu các dòng cùng tạo ra **một vấn đề**. Nếu một dòng là lỗi bảo mật, một dòng là lỗi hiệu năng thì nên tách thành hai thread để tác giả xử lý và resolve độc lập.

### 5.4. Khi dòng không xuất hiện trong phần diff

Mặc định, **Files changed** ưu tiên phần thay đổi. Nếu logic cần nhận xét nằm ngoài vài dòng được hiển thị:

1. Mở menu tùy chọn của tệp trong diff.
2. Chọn **View entire file** khi giao diện cung cấp để xem toàn bộ file và thêm bình luận trong ngữ cảnh PR.
3. Hoặc **Open in source** để đọc bản tệp đầy đủ rồi quay về PR chọn vị trí thích hợp để bình luận.
4. Nếu nhận xét áp dụng cho toàn file và không có một dòng đại diện, chọn **Add comment** tại header file.

Đừng neo comment vào một dòng không liên quan chỉ để “bình luận được”; như vậy người đọc sau này sẽ hiểu sai vị trí của vấn đề.

## 6. Bình luận ở cấp tệp: phương án giữa hai kiểu trên

**File-level comment** nằm giữa bình luận toàn PR và inline comment. Nó giúp nêu nhận xét gắn với **một tệp** mà không ép về một dòng cụ thể:

1. Mở **Files changed** và tìm tệp muốn nhận xét.
2. Trong header của tệp, chọn **More options (…) → Add comment** hoặc nút **Add comment** theo giao diện đang dùng.
3. Viết nhận xét về thiết kế, nội dung hoặc phạm vi **toàn tệp**.
4. Gửi ngay hoặc đưa vào một lượt review; kiểm tra thread thuộc đúng tệp.

**Ví dụ:** “Tệp `test/checkout.spec.ts` đang nhóm test cho validate và tính thuế vào cùng suite. Đề nghị tách các nhóm trường hợp để khi lỗi có thể xác định phần nghiệp vụ bị ảnh hưởng.”

Không nên dùng file-level comment cho câu hỏi “Ai sẽ triển khai tính năng này?” vì đó là vấn đề toàn PR; cũng không nên dùng nó cho lỗi `quantity < 0` nếu có dòng xác định rõ.

## 7. Chất lượng bình luận quan trọng hơn số lượng

Một bình luận review hiệu quả thường có **bối cảnh → quan sát → ảnh hưởng → đề nghị → cách xác nhận**. Không cần dài cho mọi lỗi nhỏ, nhưng nên đủ rõ để người khác không phải đoán.

| Bình luận khó xử lý | Bình luận có ích hơn | Vì sao |
| --- | --- | --- |
| “Code sai.” | “Điều kiện chỉ bắt quantity âm; với quantity = 0, API vẫn cho qua. Có thể bổ sung trường hợp bằng 0 và test?” | Có dữ kiện, vị trí và cách kiểm tra. |
| “Làm lại hết.” | “Mô tả PR chưa nêu thay đổi response API; bổ sung ví dụ trước/sau và impact tới client nhé.” | Đưa yêu cầu ở đúng phạm vi PR. |
| “Sửa tên đi.” | “`value` ở đây là số tiền theo cents hay VND? Tên `totalInCents` sẽ rõ đơn vị hơn.” | Chỉ ra vấn đề hiểu nghĩa, đề xuất cụ thể. |
| “Cách này dở.” | “Vòng lặp gọi database một lần cho mỗi item; với giỏ hàng lớn có nguy cơ N+1 query. Có thể batch hoặc đo số query?” | Phân tích rủi ro kỹ thuật thay vì đánh giá cá nhân. |
| “Done?” | “Tôi đã chạy lại test cho -1, 0, 1 trên commit mới và không còn lỗi; có thể resolve thread này.” | Gắn quyết định với bằng chứng. |

### 7.1. Phân loại mức độ ưu tiên bằng quy ước nhóm

Bitbucket không tự hiểu mọi nhãn `[blocking]` hay `[suggestion]` như một quyền hoặc merge check. Nhóm có thể thống nhất **quy ước trong nội dung comment**:

- **[blocking]** — Vấn đề cần sửa hoặc có quyết định rõ trước khi merge, ví dụ bypass kiểm tra phân quyền.
- **[question]** — Cần giải thích để reviewer hiểu, chưa mặc định yêu cầu sửa.
- **[suggestion]** — Cải tiến có lợi nhưng không nhất thiết chặn PR.
- **[nit]** — Chi tiết nhỏ về tên/định dạng, phù hợp với linter hoặc quy ước style.
- **[praise]** — Ghi nhận cách triển khai tốt để khuyến khích chia sẻ hiểu biết.

Các nhãn trên **chỉ là ví dụ quy ước giao tiếp**, không phải nhãn trạng thái bắt buộc do Bitbucket hỗ trợ. Nếu vấn đề cần theo dõi đến khi xử lý, **tạo task hoặc dùng review status** thay vì trông chờ chữ `[blocking]` tự ngăn merge.

### 7.2. Tránh bình luận vào con người

Ưu tiên nói về **hành vi mã và yêu cầu nghiệp vụ**, không nhận xét năng lực cá nhân. Ví dụ “Trường hợp giá trị null chưa được xử lý” tốt hơn “Bạn không hiểu validate”. Khi có nhiều giải pháp hợp lý, hỏi về đánh đổi và đưa dữ liệu đo hoặc tài liệu thay vì ép một sở thích thành tiêu chuẩn.

Nếu cuộc thảo luận dài hoặc vượt khỏi PR, nhóm có thể tạo Jira work item hoặc tài liệu quyết định kiến trúc rồi liên kết trong **bình luận chung** để giữ hướng giải quyết rõ ràng.

## 8. Trả lời, giải quyết và tìm lại bình luận

Tạo comment không phải kết thúc review. Phần quan trọng là **vòng lặp trao đổi** giữa tác giả và reviewer:

```mermaid
flowchart TD
    A["Reviewer nêu comment"]
    B["Author trả lời và sửa mã nếu cần"]
    C["Push commit cập nhật PR"]
    D{"Reviewer xác minh đã xử lý?"}
    E["Resolve thread"]
    F["Reply thêm / Reopen / Tạo task"]
    A --> B --> C --> D
    D -->|"Có"| E
    D -->|"Chưa"| F --> B
```

### 8.1. Các thao tác trên comment thread

| Thao tác | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| **Reply** | Thêm câu trả lời trong cùng thread. | Giải thích, đưa commit SHA hoặc xin làm rõ. |
| **Resolve** | Đánh dấu thread đã được xử lý; thường thu gọn khỏi diff mặc định. | Vấn đề đã được giải quyết hoặc nhóm đã đạt quyết định. |
| **Reopen** | Mở lại thread đã resolve. | Cần làm tiếp, cách sửa chưa đạt hoặc phát sinh rủi ro mới liên quan. |
| **Edit** | Chỉnh nội dung comment của chính mình. | Sửa lỗi diễn đạt hoặc bổ sung ngữ cảnh; không sửa âm thầm làm thay đổi quyết định quan trọng. |
| **Delete** | Xóa comment và bỏ nó khỏi Activity. | Chỉ khi cần thiết và phù hợp chính sách; không coi dữ liệu PR bất biến. |
| **Like** | Thể hiện sự đồng tình/giao tiếp nhẹ. | Không thay thế review approval chính thức. |
| **Create task** | Biến việc cần làm thành đầu mục có thể theo dõi. | Yêu cầu sửa bắt buộc hoặc việc cần xác minh trước merge. |

**Resolve comment không tương đương sửa mã.** Một người có thể nhấn Resolve trước khi push bản sửa; kết quả chỉ là trạng thái thảo luận. Cần đối chiếu diff, test hoặc câu trả lời thì mới xác nhận vấn đề đã thực sự được xử lý.

### 8.2. Tìm comment chưa xử lý

Trong **Files changed**, sử dụng bộ chọn **Comments** để tìm và điều hướng tới thread **Unresolved**, **Resolved** hoặc **Outdated**. Bình luận chưa giải quyết thường được liệt kê trước. Với toàn bộ hoạt động, mở **Overview → Activity** và lọc theo All comments, My comments, Tasks hoặc những lựa chọn tương tự.

Đây là cách kiểm tra hiệu quả khi PR có nhiều tệp. Đừng chỉ cuộn phần diff đầu tiên và kết luận “không còn comment”.

### 8.3. Khi comment trở thành outdated

Một inline comment được neo vào **phiên bản mã tại thời điểm review**. Nếu tác giả push commit làm thay đổi hoặc xóa dòng liên quan, Bitbucket có thể đánh dấu comment đó là **outdated**. Comment không nhất thiết bị xóa; reviewer có thể xem thông qua danh sách Comments hoặc điều khiển hiển thị comment cũ ở đầu phần diff.

Ví dụ:

1. Ở commit `C1`, reviewer nhận xét dòng `if (quantity < 0)`.
2. Tác giả thay thành `if (quantity <= 0)` và push commit `C2`.
3. Thread neo vào mã cũ có thể chuyển sang outdated.
4. Reviewer mở phần comment outdated, xem lại ngữ cảnh trước đó và kiểm tra mã/test tại `C2`.
5. Nếu đã giải quyết, trao đổi hoặc resolve; nếu vẫn còn vấn đề, tạo/tiếp tục thread phù hợp với diff mới.

**Outdated không đồng nghĩa Resolved.** Nó chỉ cho biết **bối cảnh dòng mã cũ** không còn trùng với phiên bản hiện tại. Quyết định vấn đề đã được xử lý hay chưa vẫn cần kiểm tra.

### 8.4. Mark as viewed không phải approval

Trong Files changed, reviewer có thể chọn **Viewed** cho tệp đã kiểm tra; tệp có thể được thu gọn ở những lần mở lại. Khi commit mới làm thay đổi tệp đó, Bitbucket có thể reset trạng thái Viewed để nhắc xem lại. Đây là **tiện ích theo dõi tiến độ đọc diff**, không phải chứng nhận “code đã đúng” hay thao tác **Approve PR**.

## 9. Bình luận, task và review status là ba việc khác

Để tránh hiểu nhầm, phân biệt các thành phần:

| Thành phần | Vai trò | Có tự động chặn merge? |
| --- | --- | --- |
| **General/inline/file comment** | Trao đổi, đặt câu hỏi, đề nghị thay đổi. | Không chỉ vì tồn tại comment. |
| **Unresolved comment thread** | Một cuộc thảo luận chưa được đánh dấu hoàn tất. | Không mặc nhiên là merge check. |
| **Task** | Công việc cụ thể cần xử lý, có trạng thái theo dõi. | Chỉ khi có **merge check về unresolved tasks** được cấu hình và cưỡng chế phù hợp. |
| **Approve** | Reviewer thể hiện đồng ý với PR theo cơ chế review. | Có thể là điều kiện số approval nếu nhóm bật check. |
| **Changes requested** | Reviewer yêu cầu chỉnh sửa. | Tùy merge checks và gói/cấu hình. |
| **CI/build status** | Kết quả kiểm thử/build gắn với commit. | Tùy chính sách build checks. |

Atlassian cho phép tạo task từ comment, hoặc tạo task ở khu vực Task của PR; task xuất hiện trong danh sách riêng và có thể được đánh dấu hoàn thành. Một comment chứa câu “phải sửa lỗi này” **chưa chắc tự tạo task**. Reviewer nên dùng **Create task** khi cần một đầu việc mà nhóm phải theo dõi trước merge.

Trong **Bitbucket Cloud**, merge checks như **No unresolved pull request tasks**, approval tối thiểu và build thành công có thể được cấu hình để đề nghị hoặc yêu cầu. Ở các gói không có tính năng cưỡng chế, một check chưa đạt có thể chỉ **hiển thị cảnh báo**; để chặn merge với unresolved merge checks cần tính năng Premium và bật lựa chọn **Prevent a merge with unresolved merge checks**. Vì thế, không dùng số lượng comment làm thước đo thay thế cho policy.

## 10. Gom nhiều bình luận trong một lượt review

Khi một PR có mười tệp, gửi từng comment ngay lập tức có thể tạo rất nhiều thông báo và khiến tác giả sửa khi reviewer vẫn chưa đọc xong. Bitbucket Cloud cho phép **gom các comment/task vào một lượt review**:

1. Bắt đầu xem PR trong **Files changed** hoặc **Overview**.
2. Thêm comment/task và chọn **Start review** để giữ những phản hồi đang soạn trong lượt review.
3. Tiếp tục duyệt các tệp; chọn **Add comment** để bổ sung những nhận xét vào lượt review đang thực hiện theo giao diện hiện hành.
4. Mở **View all pending comments and tasks** để xem lại trước khi gửi.
5. Chọn **Finish Review**, xác định review status phù hợp và gửi các phản hồi cùng lúc.
6. Sau khi tác giả cập nhật branch, quay lại **Files changed** để xem những tệp/commit mới thay đổi và phản hồi tiếp nếu cần.

Ưu điểm: người nhận thường nhận **một lượt thông báo** thay vì một thông báo cho từng comment; reviewer có thể đánh giá toàn bộ trước khi đưa ra quyết định. Khi đang review **vấn đề bảo mật nghiêm trọng**, nên thông báo qua kênh xử lý sự cố an toàn của nhóm thay vì chờ kết thúc lượt review nếu việc trì hoãn tạo rủi ro.

**Lưu ý:** Đừng nhầm **Finish Review** với **Merge**. Finish Review chỉ nộp nhận xét/trạng thái đánh giá; merge còn phụ thuộc quyền và các điều kiện của nhánh đích.

## 11. Code suggestion: mở rộng từ inline comment

Bitbucket Cloud có thể hỗ trợ **Suggest code** ngay từ inline comment. Khi cần một thay đổi nhỏ, cụ thể, reviewer có thể dùng chức năng này thay vì chỉ mô tả bằng lời:

1. Trong **Files changed**, chọn **+** bên cạnh dòng hoặc chọn dải dòng.
2. Trong editor bình luận, chọn **Suggest code** (hoặc lệnh nhanh `/suggestcode` khi được hỗ trợ).
3. Nhập đoạn code đề xuất; thêm giải thích **vì sao** nếu sửa đổi không hiển nhiên.
4. Gửi như comment hoặc đưa vào lượt review.
5. Tác giả hoặc người có quyền **Write** có thể chọn **Apply suggestion** và tạo commit theo giao diện.
6. Kiểm tra diff và test sau khi áp dụng; suggestion không tự bảo đảm đúng về nghiệp vụ.

Phù hợp: thay một điều kiện nhỏ, sửa tên biến hoặc thay biểu thức dễ kiểm chứng. Không phù hợp: refactor lớn, thay schema có migration hoặc quyết định kiến trúc cần nhiều bước — những việc đó nên thảo luận ở cấp tệp/PR và thực hiện trong IDE theo quy trình riêng.

## 12. Tình huống thực hành: PR PAY-184

### 12.1. Bối cảnh

Repository giả định `acme-eng/checkout-api` có PR **#42** từ `feature/PAY-184-cart-validation` vào `main`. Tác giả **An** sửa xác thực số lượng giỏ hàng. Reviewer **Bình** kiểm tra logic và test. Maintainer **Chi** xác nhận các điều kiện merge khi review xong.

Các dữ kiện:

- Yêu cầu `PAY-184`: quantity phải là số nguyên dương; giá trị 0 và số âm không hợp lệ.
- Tệp mã `src/checkout/validate-cart.ts` có điều kiện `if (quantity < 0)`.
- Tệp `test/checkout.spec.ts` chỉ kiểm tra `quantity = -1` và `quantity = 1`.
- PR có thay đổi API error response cần client xử lý.

### 12.2. Ba bình luận ở ba cấp

**Bình luận chung tại Overview → Activity:**

> [question] PR này thay đổi mã lỗi trả về cho client mobile không? Nhờ mô tả response trước/sau và kết quả test tương thích ngược trước khi merge.

**Bình luận cấp tệp tại header `test/checkout.spec.ts`:**

> [suggestion] Các test về quantity đang nằm rải rác trong suite. Có thể gom thành nhóm “quantity validation” để dễ nhìn đủ trường hợp biên?

**Inline comment tại dòng `if (quantity < 0)`:**

> [blocking] Điều kiện hiện tại cho quantity = 0 đi qua. Theo PAY-184, giá trị này phải bị từ chối. Vui lòng sửa điều kiện và bổ sung test cho -1, 0, 1.

Ba nhận xét **không trùng nhau**: cấp PR bàn về hợp đồng API, cấp tệp bàn về bố cục test, cấp dòng chỉ ra lỗi logic.

### 12.3. Cách tác giả và reviewer phối hợp

1. Bình dùng **Start review** và gom cả ba comment trước khi **Finish Review**.
2. Với lỗi quantity = 0, Bình có thể tạo **task** để theo dõi điều kiện cần sửa trước khi chấp thuận.
3. An trả lời thread chung bằng giải thích contract API và cập nhật mô tả PR.
4. An sửa điều kiện, thêm test cho 0, commit và push lên cùng source branch.
5. An trả lời inline thread: “Đã sửa và bổ sung test trong commit `C2`; nhờ kiểm tra lại.” Ký hiệu `C2` chỉ là placeholder; trên PR thật phải dùng **SHA thực tế**.
6. Bình mở bản diff mới, xem status CI trên commit mới nhất; tìm comment cũ nếu nó đã **outdated**.
7. Bình xác nhận lỗi được xử lý, resolve thread/task tương ứng; với đề nghị bố cục test, hai người thống nhất sửa ngay hoặc ghi nhận thành công việc sau nếu không chặn merge.
8. Chi kiểm tra quyền merge, branch restrictions, approval, CI và merge checks rồi mới quyết định merge.

Không nên chọn **Resolve All** chỉ để PR “sạch” mà chưa đọc kết quả sửa đổi. Ngược lại, không cần giữ một thread mở mãi khi đã có giải thích và kiểm chứng hợp lý.

### 12.4. Ma trận kết quả mong đợi

| Tình huống | Vị trí phản hồi | Bằng chứng giải quyết |
| --- | --- | --- |
| API trả mã lỗi mới và ảnh hưởng client | Bình luận chung | Mô tả PR, test tích hợp, xác nhận contract. |
| Tổ chức test file chưa rõ | Bình luận cấp tệp | Bố cục test đã cải thiện hoặc ghi quyết định hợp lý. |
| Điều kiện bỏ qua quantity = 0 | Bình luận theo dòng + task nếu cần | Commit sửa điều kiện, test ba trường hợp, review lại. |
| PR có commit mới sau review | Xem Files changed, Comments, Commits | SHA mới, build status phù hợp, trạng thái Viewed/approval cập nhật. |
| Quyết định merge | Review status và merge checks | Thỏa các điều kiện được nhóm cấu hình, có quyền merge. |

## 13. Sự cố và hiểu nhầm thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Muốn comment một dòng nhưng lại xuất hiện ở Overview. | Đã nhập ở vùng Activity toàn PR. | Mở **Files changed**, bấm **+** tại dòng trong diff. |
| Muốn hỏi về toàn PR nhưng comment gắn vào một dòng bất kỳ. | Chọn sai phạm vi thảo luận. | Đưa câu hỏi vào **Overview → Activity**; dẫn link tệp nếu cần. |
| Không thấy biểu tượng thêm comment tại tệp. | Đang ở Source thay vì diff PR, hoặc thiếu quyền. | Mở PR → **Files changed**, kiểm tra quyền Read. |
| Không còn thấy comment đã tạo khi xem diff mới. | Dòng neo comment đã thay đổi/xóa; thread có thể outdated hoặc resolved. | Mở **Comments dropdown** và tìm danh sách **Outdated/Resolved**. |
| Số lượng comment unresolved là 0 nhưng vẫn còn task chưa xong. | Thread resolution và task là hai trạng thái khác nhau. | Kiểm tra riêng **Tasks** và merge checks. |
| Reviewer nhấn Approve dù còn comment trao đổi. | Bình luận không tự động quyết định approval. | Thống nhất rõ vấn đề nào blocking; tạo task và cấu hình check nếu cần. |
| Đã Resolve comment nhưng vẫn bị chặn merge. | Còn task, review requested changes, build hoặc điều kiện khác. | Xem checklist và các merge checks trên PR. |
| Đã có đủ comment nhưng tác giả nhận quá nhiều email. | Gửi từng comment ngay thay vì gom lượt review. | Dùng **Start review → Finish Review** khi phù hợp. |
| Comment có link tới mã nhưng người nhận không xem được. | Repository private, người nhận thiếu quyền. | Cấp quyền Read đúng phạm vi, không sao chép mã ra nơi công khai để lách quyền. |
| Sau push, tệp từng Viewed chuyển thành chưa xem. | Commit mới làm thay đổi tệp đó. | Review lại tệp và đối chiếu commit mới nhất. |
| Comment chứa token hoặc thông tin khách hàng. | Chia sẻ bí mật trong nội dung PR. | Xử lý theo quy trình bảo mật; không tiếp tục nhân bản secret sang comment khác. |

### 13.1. Cách điều tra khi reviewer không thấy phản hồi

1. Kiểm tra đúng repository, PR ID, branch nguồn và nhánh đích.
2. Tìm trong **Overview → Activity** nếu là bình luận chung.
3. Mở **Files changed → Comments** nếu là bình luận cấp tệp hoặc theo dòng.
4. Bật hiển thị comment **Resolved/Outdated** khi cần.
5. Kiểm tra lượt review đã **Finish Review** chưa; nhận xét đang pending có thể chưa được gửi.
6. Xem quyền repository và thông báo; quyền xem PR, việc watch/unwatch và notification là những cơ chế khác nhau.

## 14. Bảo mật và truy vết trong code review

Comment giúp lưu lại thảo luận kỹ thuật nhưng **không phải nơi lưu dữ liệu bí mật hoặc audit bất biến**:

- **Không dán API token, mật khẩu, private key, dữ liệu khách hàng hay thông tin môi trường production** vào comment PR. Reviewer có thể có quyền Read rộng và nội dung PR có thể được liên kết tới các hệ thống thông báo.
- Nếu nhận xét về lỗ hổng bảo mật có thể bị khai thác, tuân thủ quy trình báo cáo bảo mật riêng của tổ chức; hạn chế công bố chi tiết khai thác trong kênh nhiều người đọc.
- Bình luận có thể được **edit hoặc delete** theo quyền; không coi toàn bộ Activity là chứng cứ bất biến. Khi cần kiểm toán chính thức, ghi nhận commit SHA, PR ID, issue, CI run, người quyết định và chính sách lưu giữ phù hợp.
- Bình luận không thay thế **branch restrictions, merge checks, approval hoặc CI**. Nhất là với merge checks không được cưỡng chế, người có quyền vẫn có thể merge dù còn cảnh báo.
- Nếu dùng **@mention** hoặc tạo Jira work item từ comment, chỉ thêm người liên quan và dữ liệu cần thiết. Việc tạo Jira work item từ comment phụ thuộc tích hợp Jira và quyền tạo công việc.
- Webhook hoặc bot có thể xử lý sự kiện comment trên PR, nhưng phải bảo vệ token, kiểm tra nguồn sự kiện và tránh gửi nguyên nội dung comment nhạy cảm sang hệ thống không tin cậy.

## 15. Checklist thực hành trước khi kết thúc review

- [ ] Tôi đã đọc title, description, source/destination và commit mới nhất.
- [ ] Câu hỏi xuyên nhiều tệp được đặt trong **bình luận chung**.
- [ ] Nhận xét về toàn bộ một tệp được đặt ở **cấp tệp**.
- [ ] Lỗi hoặc đề nghị sửa cụ thể được neo vào **đúng dòng/dải dòng** trong diff.
- [ ] Mỗi comment nêu đủ lý do, ảnh hưởng và cách xác minh khi cần.
- [ ] Vấn đề blocking đã được chuyển thành **task/review status** theo quy trình nhóm thay vì chỉ viết nhãn trong comment.
- [ ] Comment đã được gửi; không còn pending review bị bỏ quên.
- [ ] Tôi đã kiểm tra **Unresolved, Resolved và Outdated** khi PR có nhiều lượt cập nhật.
- [ ] Tôi đã xem lại những tệp thay đổi sau commit mới; kết quả CI phù hợp với SHA hiện tại.
- [ ] Không có secret/dữ liệu nhạy cảm trong comment hoặc code suggestion.
- [ ] Tôi không nhầm **Resolve thread** với **Approve PR** hoặc **Merge PR**.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Reviewer muốn hỏi liệu thay đổi ở PR có yêu cầu client mobile cập nhật API hay không. Nên đặt bình luận ở đâu?  
**Đáp án:** **Overview → Activity**, dưới dạng bình luận chung của PR, vì tác động có thể trải rộng nhiều tệp.

**Câu 2.** Reviewer phát hiện `if (quantity < 0)` bỏ sót `quantity = 0`. Nên đặt comment ở đâu?  
**Đáp án:** **Inline comment** tại đúng dòng điều kiện trong **Files changed**; nêu trường hợp lỗi và test cần thêm.

**Câu 3.** Muốn nhận xét toàn bộ tệp test nhưng không có dòng nào đại diện, nên làm gì?  
**Đáp án:** Chọn **Add comment** tại header tệp trong Files changed để tạo **file-level comment**.

**Câu 4.** Bình luận theo dòng biến mất khỏi phần diff sau khi tác giả push commit mới. Có thể đã bị xóa không?  
**Đáp án:** Có thể nhưng không chắc. Hãy kiểm tra **Comments → Outdated** hoặc comment của phiên bản cũ; dòng neo bình luận có thể đã bị thay đổi/xóa.

**Câu 5.** Reviewer nhấn Resolve một thread. Có nghĩa tác giả đã sửa code và mọi merge check đã đạt chưa?  
**Đáp án:** **Không.** Resolve là trạng thái của thread; còn phải kiểm tra diff, task, approval, CI và các điều kiện khác.

**Câu 6.** Một bình luận có chữ `[blocking]` có tự động chặn nút Merge không?  
**Đáp án:** Không. Đây chỉ là quy ước văn bản. Muốn theo dõi việc bắt buộc, tạo task và dùng merge checks/branch restrictions phù hợp.

**Câu 7.** Lượt review có 8 inline comments. Làm gì để gửi phản hồi gọn, tránh nhiều email?  
**Đáp án:** Dùng **Start review**, gom comments/tasks, kiểm tra pending, rồi **Finish Review** để gửi cùng một lượt.

**Câu 8.** Comment và task khác nhau ở điểm nào?  
**Đáp án:** Comment là trao đổi; **task** là đầu việc có thể theo dõi trạng thái hoàn thành. Task có thể là đối tượng của merge check `No unresolved pull request tasks`.

**Câu 9.** Ai có thể comment trong PR private Bitbucket Cloud?  
**Đáp án:** Người có **Read hoặc quyền cao hơn** trên repository. Được comment không tự cấp Write, Admin hay quyền merge.

**Câu 10.** Đã mark tệp là Viewed và sau đó tác giả push commit sửa tệp này. Có cần xem lại không?  
**Đáp án:** Có. Bitbucket có thể reset Viewed khi tệp thay đổi, báo reviewer cần rà soát các chỉnh sửa mới.

**Câu 11.** Một đề xuất sửa một dòng được reviewer gửi qua Suggest code. Ai có thể Apply suggestion?  
**Đáp án:** Tác giả PR hoặc người có quyền **Write** phù hợp; việc apply tạo thay đổi/commit nên vẫn cần xem lại và kiểm thử.

**Câu 12.** PR có comment đã Resolve và CI xanh ở commit cũ, nhưng commit mới vừa được push. Có thể kết luận sẵn sàng merge không?  
**Đáp án:** Chưa. Cần kiểm tra diff mới, review status, tasks và build status của **commit phù hợp mới nhất**, cũng như các merge checks/branch restrictions của nhánh đích.

## 17. Ghi nhớ

**Bình luận chung** dùng cho câu hỏi, rủi ro hoặc quyết định của **toàn PR**. **Bình luận cấp tệp** dùng cho vấn đề áp dụng cho **một tệp**. **Bình luận theo dòng** dùng khi có **vị trí mã chính xác** cần xem và sửa. Để review hiệu quả, hãy chọn cấp nhỏ nhất đủ ngữ cảnh, viết phản hồi có thể hành động, dùng task cho việc cần theo dõi, kiểm tra comment outdated sau commit mới và phân biệt **Resolve → Approve → Merge**. Những bước này giúp nhóm sử dụng Bitbucket để cộng tác an toàn và truy vết thay đổi một cách rõ ràng.

### Tài liệu tham khảo chính thức

- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): ba cấp comment, Files changed, Activity, Start/Finish Review, outdated/resolve, task, code suggestion và Viewed.
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): phản hồi trên PR, file và dòng; thao tác Approve/Decline.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): vai trò người viết và người review trong luồng cộng tác.
- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): khuyến nghị quy mô PR, @mention và tạo task cho vấn đề cần sửa.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): task, review status, build và điều kiện cưỡng chế Premium.
- [Atlassian — Markup comments](https://support.atlassian.com/bitbucket-cloud/docs/markup-comments): định dạng, tham chiếu và đề cập người dùng trong comment.
- [Atlassian — Create Jira work items from Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/create-a-jira-issue-within-a-pull-request/): tạo Jira work item từ comment khi đã tích hợp và có quyền.
