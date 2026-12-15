# Đặt câu hỏi, phản hồi và xử lý chuỗi thảo luận khi code review trên Bitbucket Cloud

Trong **code review**, chất lượng không chỉ đến từ việc phát hiện lỗi, mà còn từ cách reviewer và tác giả pull request (PR) trao đổi để đi đến một quyết định có thể kiểm chứng. Một câu hỏi đặt đúng dòng mã giúp tác giả hiểu điều cần làm; một phản hồi kèm commit hoặc kết quả kiểm thử giúp reviewer xác nhận vấn đề đã được xử lý; một **chuỗi thảo luận (comment thread)** được kết thúc đúng cách giúp nhóm giữ lịch sử quyết định rõ ràng.

Bài thuộc chương **Rà soát mã** của mô-đun **COLLABORATION_BITBUCKET**. Trong quy trình cộng tác Bitbucket, thành viên làm việc với workspace, repository Git, branch và PR; các bình luận/review liên quan tới **merge checks**, kết quả **Bitbucket Pipelines** và việc đưa thay đổi vào bản phát hành. Bài tập trung vào **đặt câu hỏi, trả lời, theo dõi và xử lý thảo luận** trong **Bitbucket Cloud**, không đi sâu vào cấu hình runner hoặc webhook.

> **Phạm vi:** Tên nút và vị trí thao tác được mô tả theo giao diện Bitbucket Cloud. Giao diện có thể thay đổi theo thời điểm và quyền của người dùng. Ví dụ mã, tài khoản và repository đều là giả định; không cần truy cập tài nguyên thực của người khác để thực hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **comment ở cấp PR**, **comment cấp tệp**, **inline comment theo dòng mã** và **task cần xử lý**.
2. Đặt câu hỏi nêu rõ vị trí, nhận xét, tác động và điều cần xác nhận, thay vì đưa phản hồi mơ hồ.
3. Phản hồi có dẫn chứng bằng mã, commit, test hoặc quyết định thiết kế; biết khi nào nên sửa mã và khi nào cần thảo luận.
4. Sử dụng **Reply → Resolve / Reopen** để quản lý vòng đời một chuỗi thảo luận.
5. Phân biệt **resolved thread**, **completed task**, **approval/review status** và **merge checks**.
6. Tìm lại bình luận chưa giải quyết hoặc đã lỗi thời khi PR được cập nhật.
7. Hoàn tất một vòng review có thể truy vết và hạn chế hiểu lầm khi cộng tác theo nhóm.

## 2. Các khái niệm cơ bản

### Comment, thread và task

| Khái niệm | Vai trò | Ví dụ thực tế |
| --- | --- | --- |
| **PR-level comment** | Thảo luận phạm vi, yêu cầu nghiệp vụ hoặc quyết định áp dụng cho toàn PR. | “PR này có thay đổi hợp đồng API cho ứng dụng mobile không?” |
| **File-level comment** | Thảo luận về cấu trúc, mục đích hoặc chất lượng của một tệp, không cần chỉ ra dòng cụ thể. | “Có thể tách phần mapping và validation trong tệp này không?” |
| **Inline comment** | Gắn trực tiếp vào một hoặc nhiều dòng trong **diff**; thích hợp cho câu hỏi và lỗi có vị trí cụ thể. | “Nếu `quantity` âm, hàm ở đây sẽ trả về giá trị nào?” |
| **Reply** | Phản hồi trong cùng chuỗi thảo luận để giữ ngữ cảnh của một vấn đề. | “Đã bổ sung kiểm tra đầu vào trong commit `abc1234`.” |
| **Comment thread** | Chuỗi comment gốc và các reply liên quan; có thể ở trạng thái chưa xử lý hoặc đã đánh dấu giải quyết. | Câu hỏi về giá trị rỗng → phản hồi → sửa mã → reviewer xác nhận. |
| **Task** | Đầu việc cụ thể được tạo từ bình luận hoặc bảng task của PR, có trạng thái hoàn thành riêng. | “Bổ sung test cho đơn hàng không có sản phẩm.” |
| **Review status / Approval** | Đánh giá của reviewer đối với PR; được hệ thống ghi nhận riêng với trạng thái comment/task. | Approve hoặc yêu cầu thay đổi theo tùy chọn mà giao diện cung cấp. |

**Điểm quan trọng:** Bình luận là phương tiện trao đổi; task là đầu việc có thể theo dõi. **Resolve một comment thread không tự động hoàn thành task, không tự động Approve PR và không bảo đảm merge checks đã đạt.**

Trong Bitbucket Cloud, người có quyền **Read** trở lên với repository có thể thêm comment trên PR; muốn sửa mã, push hoặc merge vẫn cần quyền phù hợp. Việc ai được thực hiện các hành động quản trị và merge còn phụ thuộc quy định của repository và workspace.

### Sơ đồ vòng đời thảo luận

```mermaid
flowchart TD
    A["Reviewer đọc diff và phát hiện điểm cần xác nhận"] --> B["Đặt câu hỏi / bình luận có ngữ cảnh"]
    B --> C{"Có hành động bắt buộc?"}
    C -->|"Có"| D["Tạo task cụ thể"]
    C -->|"Chưa rõ hoặc chỉ trao đổi"| E["Tiếp tục trong comment thread"]
    D --> E
    E --> F["Tác giả phản hồi, giải thích hoặc push commit"]
    F --> G["Reviewer kiểm tra code mới, test và phản hồi"]
    G --> H{"Đã giải quyết đủ?"}
    H -->|"Chưa"| E
    H -->|"Rồi"| I["Resolve thread; hoàn thành task tương ứng nếu có"]
    I --> J["Kiểm tra review status và merge checks"]
    J --> K["Xét Approve / Merge theo quy trình nhóm"]
```

Đường đi có thể lặp lại nhiều vòng. Người tạo PR và reviewer có thể bất đồng hợp lý về giải pháp; điều quan trọng là ghi rõ **quyết định, lý do và bằng chứng**, thay vì đóng thread chỉ để giảm số lượng bình luận.

## 3. Nên đặt bình luận ở đâu trong Bitbucket?

### 3.1. Comment ở cấp toàn PR

Mở repository → **Pull requests** → chọn PR → tab **Overview**, vào phần **Activity** và nhập vào ô bình luận (ví dụ “What do you want to say?”). Chọn kiểu này khi nội dung liên quan nhiều tệp hoặc ảnh hưởng đến yêu cầu chung.

Ví dụ:

> API mới thay đổi kiểu dữ liệu trả về. Phía mobile đang dùng phiên bản hợp đồng nào? Nhờ bổ sung ví dụ response và ghi rõ cách giữ tương thích ngược trước khi merge.

### 3.2. Comment ở cấp tệp

Trong tab **Files changed**, mở tệp liên quan rồi sử dụng **Add comment** ở phần đầu tệp (nếu giao diện hiển thị). Phù hợp khi nhận xét về tổ chức mã, mức độ phức tạp của cả tệp hoặc cách đặt tên module.

Ví dụ:

> Tệp này đang chứa cả xử lý truy cập dữ liệu và định dạng HTTP response. Có thể giải thích lý do giữ chung hai trách nhiệm, hoặc cân nhắc tách chúng để dễ kiểm thử không?

### 3.3. Inline comment trên dòng hoặc vùng diff

Trong **Files changed**, di chuyển tới dòng muốn trao đổi rồi chọn biểu tượng **+** cạnh dòng; có thể chọn phạm vi nhiều dòng khi giao diện hỗ trợ. Thêm câu hỏi gắn với đoạn code cụ thể.

Ví dụ:

> Ở phép nhân này, có kiểm tra `quantity >= 1` trước khi gọi hàm không? Nếu dữ liệu đến từ request chưa được xác thực, tổng tiền có thể âm.

**Chọn mức gắn comment nhỏ nhất nhưng vẫn đủ ngữ cảnh.** Nếu góp ý về cả quyết định nghiệp vụ, hãy để ở PR-level thay vì gắn ngẫu nhiên vào một dòng. Nếu chỉ một biểu thức gây nghi ngờ, inline comment giúp tác giả tìm đúng vị trí mà không cần suy đoán.

### 3.4. Review nhiều vị trí rồi gửi phản hồi cùng lúc

Bitbucket Cloud có luồng **Start review → Add comment / tạo task ở các vị trí → Finish Review**. Dùng luồng này khi cần xem nhiều tệp, tổng hợp ý kiến và phát hành một lượt review; bạn có thể xem lại các bình luận đang chờ trước khi gửi. Khi hoàn tất review, giao diện có thể yêu cầu bạn chọn trạng thái đánh giá.

Nếu chỉ có một câu hỏi nhanh, bạn có thể gửi bình luận trực tiếp. Với PR lớn, nên kiểm tra toàn bộ diff và gom các nhận xét có liên quan để người nhận không bị phân tán bởi nhiều thông báo.

## 4. Viết câu hỏi code review rõ ràng, có thể xử lý

Một bình luận hữu ích thường có bốn thành phần:

1. **Ngữ cảnh:** đang nói về dòng/tệp/hành vi nào?
2. **Quan sát:** bạn thấy điều gì trong mã hoặc kết quả kiểm thử?
3. **Tác động:** điều đó có thể làm sai nghiệp vụ, gây lỗi, giảm hiệu năng hoặc khó bảo trì ra sao?
4. **Câu hỏi / đề nghị:** bạn muốn tác giả giải thích, bổ sung test hay sửa điều gì?

Mẫu diễn đạt dễ áp dụng:

> Ở `OrderService.calculateTotal()`, `quantity` được nhân trực tiếp với `unitPrice`. Nếu request có `quantity = -1`, tổng tiền có thể bị trừ. Đầu vào đã được validate ở lớp nào? Nếu chưa có, nhờ thêm kiểm tra và một test cho trường hợp này.

### So sánh phản hồi mơ hồ và phản hồi có ngữ cảnh

| Chưa tốt | Tốt hơn | Vì sao |
| --- | --- | --- |
| “Code sai.” | “Điều kiện này trả `true` khi danh sách trống; yêu cầu nghiệp vụ có cho phép không? Nhờ thêm test cho đầu vào rỗng.” | Chỉ rõ điều kiện và tình huống cần kiểm chứng. |
| “Đổi tên biến.” | “`data` ở đây là danh sách hóa đơn đã lọc. Có thể đặt `eligibleInvoices` để người đọc phân biệt với danh sách đầu vào không?” | Nêu lý do dễ đọc, có đề xuất cụ thể. |
| “Chỗ này chậm.” | “Hàm gọi DB trong vòng lặp theo từng item. Với 500 item sẽ có tối đa 500 truy vấn; mình có thể batch query không?” | Gắn hiệu năng với tải và hướng cải thiện; cần đo lại khi áp dụng. |
| “Không thích cách này.” | “Cách này phụ thuộc vào giờ hệ thống. Mình đang cần timezone nào theo yêu cầu? Có thể truyền timezone rõ ràng qua tham số không?” | Chuyển sở thích cá nhân thành thảo luận kỹ thuật. |
| “Thêm test.” | “Nhờ bổ sung test khi `quantity < 0` để bảo đảm API trả lỗi xác thực đầu vào thay vì giá trị tổng âm.” | Task có tiêu chí hoàn thành cụ thể. |

### Phân biệt câu hỏi, đề xuất và yêu cầu bắt buộc

| Loại phản hồi | Dấu hiệu | Cách diễn đạt |
| --- | --- | --- |
| **Hỏi để hiểu** | Chưa chắc có lỗi; thiếu bối cảnh. | “Bạn có thể giải thích vì sao chọn cách này?” |
| **Gợi ý cải thiện** | Có nhiều cách đúng, ảnh hưởng nhỏ. | “Có thể cân nhắc ... để dễ đọc hơn; không bắt buộc nếu đã có lý do khác.” |
| **Yêu cầu sửa trước khi merge** | Lỗi chức năng, bảo mật, mất dữ liệu hoặc tiêu chí acceptance chưa đạt. | “Cần bổ sung kiểm tra quyền ở endpoint này trước khi merge; hiện người dùng chưa đăng nhập có thể đọc dữ liệu.” |
| **Đầu việc có thể kiểm chứng** | Cần người theo dõi và xác nhận kết quả. | Tạo **task** với hành động rõ ràng và tiêu chí hoàn thành. |

Nhóm có thể dùng tiền tố nội bộ như `question:`, `suggestion:`, `blocking:` để phân loại trong văn bản; đó là **quy ước giao tiếp của nhóm**, không tự tạo trạng thái hoặc merge check trong Bitbucket. Nếu một nhận xét là yêu cầu bắt buộc, cần theo dõi bằng task và review status theo quy trình thực tế.

## 5. Ví dụ xuyên suốt: thảo luận về lỗi giá trị âm

Giả sử PR `#42` của An sửa logic tính tổng tiền trong repository `acme-dev/orders-api`. Đây là phần code hiện có:

```ts
type OrderLine = {
  unitPrice: number;
  quantity: number;
};

export function calculateTotal(lines: OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  );
}
```

Reviewer Bình nhận thấy `quantity` có thể đến từ HTTP request và không thấy kiểm tra đầu vào trong diff. Một cuộc trao đổi có ích diễn ra như sau.

**Bình — inline comment trên phép nhân:**

> Mình thấy `quantity` được dùng trực tiếp. Nếu API nhận `quantity = -2`, hàm sẽ trừ tiền khỏi tổng. Validation hiện nằm ở controller hay lớp khác? Nếu chưa có, nhờ bổ sung kiểm tra trước khi tính tổng và test cho trường hợp số lượng âm.

**An — Reply:**

> Cảm ơn Bình. Trước đây controller có kiểm tra nhưng luồng import mới gọi service trực tiếp nên chưa được bảo vệ. Mình sẽ đặt validation ở ranh giới nghiệp vụ để cả hai luồng dùng chung, đồng thời thêm test.

An sửa mã và push commit lên nhánh nguồn. Mã minh họa sau thay đổi:

```ts
export function calculateTotal(lines: OrderLine[]): number {
  for (const line of lines) {
    if (!Number.isInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (!Number.isFinite(line.unitPrice) || line.unitPrice < 0) {
      throw new Error("Invalid unit price");
    }
  }

  return lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  );
}
```

Mã minh họa này chỉ tập trung vào validation; hệ thống tính tiền thật còn cần chính sách đơn vị tiền, làm tròn, giới hạn kích thước/giá trị và xử lý lỗi theo hợp đồng API. Không nên sao chép ví dụ như một thư viện tính tiền hoàn chỉnh.

**An — Reply sau khi push:**

> Mình đã thêm validation trong commit `a1b2c3d` và test cho `quantity = -2`, `quantity = 0`, `unitPrice = -1`. Pipeline của PR hiện báo pass. Nhờ bạn kiểm tra lại cách trả lỗi trong service.

**Bình — Reply sau khi kiểm tra:**

> Mình đã xem diff mới và các test được thêm. Trường hợp số lượng âm đã được chặn trước phép tính. Mình sẽ resolve thread này. Phần mapping lỗi ra HTTP status đã có test ở controller, nên không còn yêu cầu ở PR này.

Ở đây, việc Bình **Resolve** hợp lý vì có bằng chứng về mã và test mới, kèm quyết định rõ ràng. Nếu An chỉ trả lời “Đã sửa” mà không chỉ ra ở đâu, Bình nên yêu cầu đường dẫn commit/diff hoặc kiểm tra lại trước khi resolve.

### Nếu hai bên không đồng ý?

Giả sử An cho rằng validator đã bảo vệ đường đi vào service, còn Bình nghi có một luồng import gọi trực tiếp. Reviewer có thể hỏi:

> Đường gọi của import có đi qua validator đó không? Mình tìm thấy `ImportJob.handle()` gọi service trực tiếp. Nhờ bạn chỉ ra chỗ validation hoặc cho phép mình bổ sung test chứng minh giả định này.

Tác giả có thể đáp:

> Đúng là import bỏ qua controller. Mình sẽ dùng chung một hàm validate ở service. Nếu cần giữ controller validation vì lỗi HTTP, mình sẽ tách hai trách nhiệm.

Phản hồi tập trung vào dữ kiện và giải pháp. Nếu nhóm còn bất đồng về thiết kế, mời người phụ trách module hoặc kiến trúc tham gia thread để đưa ra quyết định có thể ghi nhận.

## 6. Reply, Resolve và Reopen trong Bitbucket Cloud

### 6.1. Reply để giữ một vấn đề trong một chuỗi

Tại bình luận liên quan, chọn **Reply**, ghi nhận lời giải thích hoặc kết quả sửa đổi. Tránh tạo comment mới ở PR-level cho mỗi lần cập nhật cùng vấn đề; điều đó làm mất mối liên hệ với dòng code gốc.

Một reply tốt của tác giả có thể là:

> Đã sửa trong `a1b2c3d`: thêm kiểm tra đầu vào ở service và test `rejectsNegativeQuantity`. Nhờ xem lại diff mới và xác nhận còn thiếu trường hợp nào.

Một reply tốt của reviewer:

> Đã kiểm tra commit mới; test bao phủ số âm nhưng chưa có giá trị `0`. Theo yêu cầu, số lượng phải lớn hơn 0. Nhờ bổ sung trường hợp này rồi mình xác nhận lại.

### 6.2. Resolve chỉ khi thảo luận đã có kết quả

Chọn **Resolve** trên thread khi:

- Câu hỏi đã được giải thích đủ và mọi người thống nhất không cần sửa;
- Lỗi đã được sửa, có bằng chứng về diff/commit hoặc test, và reviewer đã xác nhận;
- Quyết định thiết kế đã được ghi nhận, không còn hành động cần thực hiện trong phạm vi PR.

Bitbucket có thể **thu gọn thread đã resolved** trên diff. Điều đó không xóa lịch sử trao đổi. Chỉ số “không còn unresolved comments” không thể thay thế việc đọc code, kiểm tra test, approval và task.

### 6.3. Reopen khi vấn đề xuất hiện lại

Chọn **Reopen** nếu thay đổi mới làm vấn đề quay lại hoặc câu trả lời trước đó chưa còn đúng. Khi mở lại, nêu **vì sao**:

> Reopen vì commit mới chuyển validation ra controller, nhưng đường import vẫn gọi service trực tiếp. Cần kiểm tra lại luồng import trước khi resolve.

Thao tác này giúp giữ lịch sử quyết định trong một thread. Đối với comment đã trở thành **outdated** do diff thay đổi, Bitbucket có thể hiển thị comment trong danh sách bình luận cũ; hãy tìm lại trước khi kết luận comment đã bị mất.

### 6.4. Những thao tác khác

| Thao tác | Công dụng | Chú ý |
| --- | --- | --- |
| **Reply** | Phản hồi trong cùng thread. | Duy trì ngữ cảnh giữa các vòng sửa. |
| **Resolve** | Đánh dấu thảo luận đã giải quyết. | Không tự hoàn thành task hoặc approve PR. |
| **Reopen** | Mở lại thread đã được giải quyết. | Nêu điều gì thay đổi hoặc còn thiếu. |
| **Edit** | Sửa bình luận do chính mình viết. | Nên tránh thay nội dung quan trọng đã được người khác phản hồi mà không báo rõ. |
| **Delete** | Xóa comment nếu có quyền và thật sự cần. | Việc xóa làm mất thông tin trong lịch sử thảo luận; ưu tiên reply để đính chính. |
| **Like** | Ghi nhận phản hồi. | Không thay thế cho việc chấp thuận thay đổi. |
| **@mention** | Nhắc người cần cung cấp ngữ cảnh hoặc tham gia quyết định. | Chỉ nhắc người liên quan để tránh gây nhiễu thông báo. |

## 7. Tạo task khi cần đầu việc phải hoàn tất

Không phải mọi câu hỏi đều cần task. **Task** phù hợp khi có việc cụ thể cần làm và dễ kiểm chứng, ví dụ bổ sung test, sửa lỗi validation hoặc cập nhật tài liệu API. Trong Bitbucket Cloud, có thể chọn **Create task** từ comment (đôi khi bằng cách chọn đoạn văn bản) hoặc từ khu vực **Tasks** của PR. Task được liệt kê trong bảng Tasks và có thể liên kết tới comment gốc.

Một task tốt gồm **động từ hành động, vị trí, điều kiện hoàn thành**:

| Task mơ hồ | Task rõ ràng |
| --- | --- |
| “Fix validation” | “Trong `OrderService.calculateTotal`, từ chối `quantity <= 0` và bổ sung test cho `0`, `-1`.” |
| “Update docs” | “Cập nhật ví dụ `POST /orders` trong README và tài liệu API để mô tả lỗi khi số lượng không hợp lệ.” |
| “Check pipeline” | “Xác nhận step unit test của PR chạy thành công trên commit HEAD mới nhất; ghi lại link build nếu thất bại.” |

### Thread resolved khác task completed như thế nào?

| Trạng thái | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **Thread unresolved** | Trao đổi chưa được đánh dấu hoàn tất. | Không chắc có lỗi bắt buộc sửa; có thể chỉ là câu hỏi mở. |
| **Thread resolved** | Một người đã đánh dấu cuộc trao đổi được giải quyết. | Không chứng minh code đúng, task đã xong hay PR được approve. |
| **Task open** | Đầu việc được theo dõi vẫn chưa hoàn thành. | Không nhất thiết là chặn merge nếu chưa cấu hình kiểm tra bắt buộc. |
| **Task resolved** | Đầu việc đã được đánh dấu hoàn tất. | Cần đối chiếu với diff/test thực tế, đặc biệt sau commit mới. |
| **Approve / trạng thái review** | Reviewer thể hiện đánh giá đối với PR. | Không thay thế task, Pipeline hay các kiểm tra chất lượng khác. |

**Merge checks** của Bitbucket Cloud có thể kiểm tra **không còn task chưa hoàn tất**, số approval, trạng thái “changes requested” và build. Mức **khuyến nghị** hay **ngăn merge thực sự** phụ thuộc gói dịch vụ và cấu hình (ví dụ cơ chế cưỡng chế merge checks trong Premium). Không nên nói “cứ còn comment chưa resolve là Bitbucket luôn chặn merge”: điều đó phụ thuộc chính sách và loại kiểm tra đang áp dụng.

Nếu thảo luận phát sinh một thay đổi ngoài phạm vi PR, nên tạo issue/Jira work item khi nhóm sử dụng hệ thống theo dõi công việc, rồi ghi link trong thread. Chỉ đánh dấu resolved khi các bên thống nhất việc chuyển phạm vi và không còn yêu cầu chặn PR hiện tại; không dùng cách này để bỏ qua lỗi nghiêm trọng.

## 8. Comment trở thành outdated khi PR được cập nhật

Trong quá trình review, tác giả có thể push commit mới, rebase hoặc chỉnh sửa những dòng được bình luận. Khi dòng cũ biến mất khỏi diff hiện tại, bình luận có thể trở thành **outdated** và không còn hiển thị ngay bên cạnh dòng mới.

Để tìm lại thảo luận:

1. Mở PR → **Files changed**.
2. Tìm bộ chọn **Comments** phía trên diff.
3. Xem nhóm **Unresolved**, **Resolved** và các bình luận có nhãn **Outdated**.
4. Chọn bình luận để nhảy đến vị trí, hoặc xem trong **Overview → Activity**.
5. Nếu dòng mã đã đổi, so sánh với phiên bản mới rồi phản hồi hoặc reopen theo ngữ cảnh.

Bitbucket Cloud có thể cho phép lọc tệp **changes since last review** hoặc chọn commit từ tab **Commits** để tập trung vào phần mới. Trạng thái **Viewed** của một tệp có thể được reset nếu commit mới sửa chính tệp đó, giúp reviewer biết cần kiểm tra lại.

**Đừng tự động coi outdated = resolved.** Outdated chỉ mô tả việc vị trí/phiên bản mã đã thay đổi. Một lỗi có thể vẫn tồn tại ở vị trí khác hoặc quay lại sau khi rebase. Reviewer cần xem lại mã mới và ghi kết luận.

## 9. Giao tiếp khi review: rõ ràng, tôn trọng và có bằng chứng

### Đối với reviewer

- Bắt đầu bằng việc hiểu yêu cầu và phạm vi PR: source/destination, mô tả nghiệp vụ, test và các thay đổi có liên quan.
- Đặt câu hỏi trước khi khẳng định điều chưa chắc; tránh nhận xét về năng lực hoặc động cơ cá nhân.
- Chỉ rõ cái gì là **blocking** theo yêu cầu chất lượng, cái gì là **gợi ý tùy chọn**.
- Nếu đề xuất giải pháp, giải thích trade-off, ví dụ hiệu năng, độ dễ đọc, khả năng kiểm thử hoặc rủi ro bảo mật.
- Khi tác giả đã cập nhật, xem lại **diff mới và kết quả kiểm thử**, rồi trả lời trước khi resolve.

### Đối với tác giả PR

- Xác nhận mình đã hiểu câu hỏi; nếu chưa rõ, hỏi lại trường hợp cần kiểm chứng.
- Dẫn tới commit, đoạn code, test hoặc tài liệu liên quan thay vì chỉ nói “đã fix”.
- Khi không đồng ý, giải thích ràng buộc hoặc đưa bằng chứng; có thể mời người phụ trách quyết định.
- Nếu vấn đề còn mở, ghi rõ kế hoạch/hướng xử lý và cập nhật thread khi push commit.
- Trước khi nhờ review lại, kiểm tra các task, comments chưa xử lý và trạng thái Pipeline.

### Khi nào cần trao đổi ngoài thread?

Nếu hai bên thảo luận quá lâu về kiến trúc hoặc quy tắc nghiệp vụ, có thể tổ chức một cuộc trao đổi ngắn với người phụ trách. Sau đó **ghi lại quyết định trong PR**:

> Nhóm đã thống nhất giữ validation ở service để bảo vệ cả HTTP và import. Mình cập nhật mã theo hướng này trong commit `b3c4d5e` và thêm test cho hai luồng; nhờ xác nhận trước khi resolve.

Việc ghi lại kết quả giúp người đến sau hiểu *vì sao* mã được thiết kế như vậy, kể cả khi cuộc trao đổi chi tiết diễn ra qua họp hoặc chat.

## 10. Quy trình hoàn tất một vòng review

| Bước | Reviewer | Tác giả PR |
| --- | --- | --- |
| **1. Đọc phạm vi** | Xem title, description, diff, commit và mục tiêu kiểm thử. | Viết PR đủ bối cảnh, tự kiểm tra diff và liên kết issue. |
| **2. Đặt câu hỏi** | Chọn vị trí comment phù hợp, nêu rủi ro và điều cần làm rõ. | Đọc, xác nhận ngữ cảnh và phản hồi nếu câu hỏi chưa rõ. |
| **3. Theo dõi việc cần sửa** | Tạo task cho mục bắt buộc, chỉ rõ tiêu chí hoàn thành. | Sửa mã trên source branch, push commit và cập nhật test. |
| **4. Phản hồi** | Theo dõi reply, có thể đề nghị trường hợp kiểm tra bổ sung. | Trả lời trong đúng thread, dẫn commit/diff/Pipeline và giải thích lựa chọn. |
| **5. Xác minh** | Review phần thay đổi mới, xác nhận logic và tình trạng task. | Chạy test phù hợp và kiểm tra ảnh hưởng tới các phần khác. |
| **6. Đóng vòng trao đổi** | Resolve hoặc Reopen thread; kiểm tra task và review status. | Làm rõ các điểm còn mở; không tự xem phản hồi là approval. |
| **7. Chuẩn bị merge** | Approve khi thỏa điều kiện; xem merge checks. | Chỉ merge khi có quyền, đủ approval, task/build/branch checks theo quy trình. |

### Checklist cho reviewer trước khi Approve

- [ ] Tôi hiểu mục đích và phạm vi của PR, đã đọc các phần mã ảnh hưởng.
- [ ] Các câu hỏi có tác động lớn đã được giải thích hoặc sửa và kiểm tra lại.
- [ ] Các task cần sửa trước merge đã được xử lý và có kết quả kiểm chứng.
- [ ] Tôi đã tìm lại những comment **unresolved/outdated** sau khi mã thay đổi.
- [ ] Tôi đã kiểm tra các test/Pipelines có liên quan tới thay đổi mới nhất.
- [ ] Nếu còn đề xuất tùy chọn, tôi đã ghi rõ đó là đề xuất, không ngụ ý blocking.
- [ ] Trạng thái review của tôi phản ánh đánh giá hiện tại; tôi không chỉ dựa vào số thread đã resolve.

### Checklist cho tác giả trước khi yêu cầu review lại

- [ ] Mọi yêu cầu blocking có phản hồi cụ thể hoặc commit sửa tương ứng.
- [ ] Các câu hỏi còn chưa rõ đã được hỏi lại trong chính thread.
- [ ] Tôi đã kiểm tra task list và liên kết issue ngoài PR nếu có.
- [ ] Tôi đã push đầy đủ commit cần review lên đúng source branch.
- [ ] Mô tả PR/test được cập nhật khi phạm vi thay đổi.
- [ ] Không có secret, dữ liệu khách hàng, log nhạy cảm trong bình luận, diff hoặc ảnh chụp.
- [ ] Reviewer được thông báo về phần mới cần xem, không yêu cầu họ đoán commit đã thay.

## 11. Những sai lầm thường gặp và cách sửa

| Vấn đề | Hệ quả | Cách xử lý |
| --- | --- | --- |
| “Fix đi”, “Sai rồi” mà không nêu trường hợp cụ thể. | Tác giả không biết cần sửa gì; nhiều vòng hỏi lại. | Nêu vị trí, đầu vào, kết quả mong đợi và tác động. |
| Trả lời comment bằng một comment PR-level mới không có liên kết. | Mất mạch trao đổi của lỗi cụ thể. | Dùng **Reply** trong thread gốc, dẫn commit nếu có. |
| Resolve ngay sau câu “Đã sửa” mà chưa xem diff mới. | Lỗi có thể vẫn còn hoặc test chưa đủ. | Xác minh bằng diff/test rồi mới resolve. |
| Coi thread resolved là task đã hoàn thành. | Task vẫn mở và merge check có thể chưa đạt. | Mở **Tasks** để xác nhận trạng thái riêng. |
| Coi task hoàn thành là PR tự được Approve. | Thiếu review status và/hoặc số approval theo quy định. | Reviewer tự kiểm tra và chọn trạng thái phù hợp. |
| Comment mất khỏi diff sau rebase, kết luận nó đã được giải quyết. | Bỏ sót lỗi còn tồn tại ở code mới. | Tìm **outdated comments**, xem diff hiện tại rồi quyết định. |
| Dùng @mention quá nhiều người. | Thông báo nhiễu và không rõ người chịu trách nhiệm. | Nhắc đúng người có thông tin hoặc quyền quyết định. |
| Tranh luận dài về sở thích đặt tên nhưng không có tiêu chí chung. | Tốn thời gian, thiếu tính nhất quán. | Thống nhất convention ở cấp nhóm, tự động hóa bằng lint nếu hợp lý. |
| Đưa token, API key hoặc thông tin khách hàng vào comment để minh họa. | Có thể lộ bí mật qua lịch sử PR và thông báo. | Dùng dữ liệu giả, che thông tin; nếu lộ, thu hồi secret và xử lý theo quy trình bảo mật. |
| Reviewer approve trước khi xem cập nhật quan trọng mới. | Approval không phản ánh diff mới nhất. | Kiểm tra commit mới, cấu hình reset approval và các merge checks đang áp dụng. |

## 12. Bài thực hành

**Bối cảnh:** Một nhóm có PR mẫu bổ sung hàm `calculateTotal` như ở phần 5. PR đã có một inline comment hỏi về `quantity` âm. Bạn lần lượt đóng vai reviewer và tác giả, chỉ làm trên repository mà bạn được cấp quyền thực hành.

### Phần A — Đóng vai reviewer

1. Mở PR → **Files changed**, tìm hàm `calculateTotal`.
2. Viết một **inline comment** chứa đủ ngữ cảnh, rủi ro và câu hỏi về `quantity <= 0`.
3. Viết một **PR-level comment** hỏi về yêu cầu tương thích với luồng import.
4. Nếu nhóm yêu cầu sửa trước merge, tạo **task** với nội dung “Bổ sung validation và test cho `quantity <= 0`”.
5. Nếu đang thực hiện review nhiều tệp, dùng luồng **Start review → Finish Review** để gửi phản hồi cùng lượt theo giao diện đang có.

### Phần B — Đóng vai tác giả

1. Trả lời ngay trong thread inline: nêu vị trí validation hiện tại và kế hoạch sửa.
2. Bổ sung validation và test trong một branch thực hành, push commit lên source branch.
3. Reply trong thread với hash commit, tên test và kết quả kiểm thử (nếu có).
4. Kiểm tra bảng **Tasks** và báo reviewer rằng task sẵn sàng được xác nhận; không coi việc đã push là tự động được approve.

### Phần C — Đóng vòng thảo luận

1. Reviewer xem diff mới và xác nhận logic đã chặn số lượng âm.
2. Nếu chưa đủ test cho `0`, **Reply** để yêu cầu bổ sung và giữ thread mở.
3. Khi đã đủ bằng chứng, **Resolve** thread và hoàn thành task tương ứng theo quyền/quy trình nhóm.
4. Xem lại **Unresolved / Resolved / Outdated comments**, approval và merge checks trước khi cân nhắc Approve/Merge.

**Nếu không có repository thực hành:** Soạn ba đoạn văn bản giả lập (comment reviewer, reply tác giả, xác nhận reviewer) và ghi rõ khi nào nên tạo task, resolve hoặc reopen. Không cần thực hiện một thao tác merge thật.

### Câu hỏi tự kiểm tra

1. Khi nhận xét một điều kiện sai trên một dòng code, bạn nên comment ở cấp PR, tệp hay inline? Vì sao?
2. Thread resolved có tự đánh dấu task completed hay PR approved không?
3. Một bình luận được gắn với dòng đã bị sửa hoặc xóa có thể được tìm ở đâu?
4. Khi nào cần tạo task thay vì chỉ để lại một câu hỏi mở?
5. Tác giả nên phản hồi thế nào để reviewer biết lỗi đã được sửa và kiểm chứng?
6. Vì sao “không còn unresolved comments” chưa đủ để kết luận PR được phép merge?
7. Nếu hai người không đồng ý về cách tổ chức validation, bạn sẽ làm gì để quyết định được lưu lại?

**Gợi ý trả lời:** (1) Inline vì có vị trí và ngữ cảnh cụ thể; (2) không, ba trạng thái riêng; (3) Comments dropdown, nhóm outdated hoặc Activity; (4) khi có hành động cụ thể cần hoàn thành; (5) Reply với commit/diff/test và lời giải thích; (6) vẫn cần approval, task, build, branch restrictions và merge checks; (7) thảo luận bằng dữ kiện, nhờ người phụ trách nếu cần rồi ghi quyết định vào PR.

## 13. Tài liệu tham khảo chính thức

- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): vị trí comment, Reply/Resolve/Reopen, comment outdated, tasks, code suggestions và các bước review.
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): quy trình reviewer đọc diff, phản hồi và Approve.
- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): chuẩn bị PR và phân biệt comment với task cần xử lý.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): cấu hình approval, task, build và điều kiện merge.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, default reviewers và các thiết lập review/merge.

## Tổng kết

Một vòng code review hiệu quả gồm **đặt câu hỏi đúng ngữ cảnh → phản hồi trong cùng thread → sửa hoặc giải thích bằng bằng chứng → kiểm tra lại → Resolve/Reopen đúng lúc**. Bitbucket Cloud cho phép theo dõi thảo luận ở cấp PR, tệp và dòng mã, đồng thời dùng **task** cho những đầu việc phải hoàn thành. Khi kết thúc review, hãy kiểm tra riêng **comment threads, tasks, approvals và merge checks**; như vậy nhóm vừa giữ được lịch sử quyết định, vừa giảm nguy cơ đưa thay đổi chưa đủ chất lượng vào nhánh phát hành.
