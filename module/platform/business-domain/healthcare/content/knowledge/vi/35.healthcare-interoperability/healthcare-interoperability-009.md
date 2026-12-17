# Xử lý thông điệp đến sai thứ tự và mốc thời gian khác nhau

> **Trọng tâm:** Tách thứ tự quan sát thẻ, quan hệ kế thừa hành chính và quyết định công nhận, kể cả khi chúng không cùng một thứ tự. **Nguyên tắc cốt lõi:** Chỉ thay đổi bản đang được công nhận khi có đủ căn cứ trong đúng phạm vi và đúng thẩm quyền; phần chưa rõ được giữ chờ có lý do, không ghi đè lịch sử theo lần xuất hiện cuối.

## Mục tiêu học tập

- Phân biệt thứ tự quan sát với quan hệ kế thừa hành chính qua hai chuỗi được cung cấp riêng.
- Chỉ ra khi nào hai mốc tương đối không đủ cơ sở để so sánh trực tiếp.
- Giải thích vì sao nên giữ chờ một thẻ chưa đủ căn cứ thay vì cho phép ghi đè bản đang được công nhận.
- Lập một kết luận đối chiếu có thể giải thích lại: bản nào được công nhận, thẻ nào còn chờ và quyết định nào đã thay đổi.
- Kiểm chứng một biên bản giả lập bằng tiêu chí chấp nhận về phạm vi, quyền duyệt và lịch sử quyết định.

## 1. Phạm vi bài học

Trong chương **Liên thông dữ liệu**, việc một thông tin được nhìn thấy sau không đồng nghĩa với việc nó có quyền thay thế mọi thông tin đã được công nhận trước đó. Một quyết định hành chính cần dựa vào quan hệ kế thừa đã được xác nhận, không chỉ dựa vào thứ tự xuất hiện hoặc một mốc ghi nhận riêng lẻ.

Bài học thuộc phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, nhưng chỉ sử dụng một sổ đối chiếu hành chính hoàn toàn giả lập. Các “thông điệp” trong bài được thay bằng **thẻ sự kiện đóng kín**: người học chỉ gọi tên thẻ và xem thứ tự thẻ xuất hiện, không mở hoặc suy đoán nội dung bên trong. Quan hệ giữa các bản hành chính được cung cấp riêng như dữ kiện đã được người có thẩm quyền xác nhận.

Không sử dụng dữ liệu người bệnh, luồng chuyên môn y tế, thanh toán thật, giao thức, cấu trúc thông điệp hoặc thao tác kỹ thuật. Bài không hướng dẫn chẩn đoán hay điều trị. Các nhịp tương đối chỉ biểu diễn thứ tự trong một chuỗi giả lập, không phải thời gian vận hành thực tế.

## 2. Mô hình giả lập: thẻ đóng kín và sổ công nhận

### 2.1. Những gì được biết

Một ban quản trị hành chính hư cấu duy trì **sổ Sương**. Trong sổ có các bản hành chính mang tên **Đỏ**, **Lam** và **Trắng**. Đây chỉ là tên gọi để học về quan hệ kế thừa, không đại diện cho hồ sơ hay quyết định chuyên môn nào.

Ba thẻ **A**, **B**, **C** xuất hiện trong một buổi đối chiếu giả lập. Không có nội dung bên trong thẻ được sử dụng. Đề bài cung cấp riêng xác nhận hành chính:

> Trong cùng phạm vi của sổ Sương, Bản Lam kế thừa Bản Đỏ; Bản Trắng kế thừa Bản Lam. Các bản trước vẫn phải được lưu trong lịch sử.

Ta viết ngắn gọn quan hệ đó là:

**Đỏ → Lam → Trắng**

Mũi tên chỉ có nghĩa “được xác nhận là kế thừa trong cùng phạm vi”. Nó không biểu diễn đường truyền, cách trao đổi thông tin hoặc hướng thực hiện dịch vụ.

Trong tình huống này, thẻ A liên quan đến việc xem xét Bản Đỏ; thẻ B liên quan đến Bản Lam; thẻ C liên quan đến Bản Trắng. Sự liên hệ này là dữ kiện của đề bài, không phải thông tin mà người học phải tìm cách đọc trong thẻ.

### 2.2. Ba lớp cần tách biệt

| Lớp phân tích | Câu hỏi hành chính | Không được suy ra chỉ từ lớp này |
|---|---|---|
| Quan sát | Thẻ nào được nhìn thấy trước, thẻ nào được nhìn thấy sau? | Bản xuất hiện sau chắc chắn có quyền thay thế bản trước |
| Kế thừa | Bản nào được xác nhận kế thừa bản nào, trong phạm vi nào? | Thẻ tương ứng nhất thiết phải xuất hiện theo đúng thứ tự đó |
| Công nhận | Người có thẩm quyền đã cho phép dùng bản nào làm bản đang được công nhận? | Mọi thẻ đã quan sát đều đã được chấp thuận |

Một thẻ có thể đã được quan sát nhưng còn chờ xem xét. Một bản có thể đã được công nhận trong quá khứ nhưng không còn là bản đang được công nhận. Hai câu này không mâu thuẫn nếu sổ ghi rõ quyết định và lịch sử tương ứng.

### 2.3. Không trộn phạm vi đối tượng

Trong module y tế, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là các loại đối tượng khác nhau. Thứ tự xuất hiện của thông tin thuộc một loại không tự xác lập quan hệ kế thừa cho loại khác. Bài này không mô phỏng dữ liệu hoặc luồng xử lý của những đối tượng đó; nguyên tắc phân biệt được giữ ở mức ranh giới hành chính.

Ngay trong mô hình giả lập, một thẻ của **sổ Mây** không được dùng để đổi bản công nhận của **sổ Sương**, chỉ vì nó xuất hiện sau. Việc xác định đúng phạm vi phải có trước việc bàn đến trước hay sau.

## 3. Hai loại thứ tự không thay thế cho nhau

### 3.1. Thứ tự quan sát là điều đã nhìn thấy

Giả sử ở các nhịp quan sát kế tiếp nhau, người đối chiếu nhìn thấy:

**q1: A; q2: C; q3: B.**

Kết luận đúng là: A được quan sát trước C, C được quan sát trước B. Không có kết luận nào về quyền thay thế của B so với C chỉ từ chuỗi này.

Đặc biệt, câu “B đến cuối nên B là bản mới nhất” đã đánh đồng hai nghĩa của từ “mới”:

- Mới được nhìn thấy trong buổi đối chiếu.
- Được xác nhận là bản kế thừa mới hơn trong cùng dòng lịch sử.

Nên gọi riêng hai nghĩa đó khi viết yêu cầu hoặc biên bản. Cụm “thông tin mới nhất” đứng một mình thường không đủ rõ để nghiệm thu quyết định.

### 3.2. Quan hệ kế thừa là căn cứ có thẩm quyền

Với dữ kiện **Đỏ → Lam → Trắng**, Lam nằm trước Trắng trong dòng kế thừa, dù thẻ B được quan sát sau thẻ C.

Quan hệ này cũng không tự chứng minh rằng mọi điều kiện công nhận Trắng đều đã hoàn tất. Nếu quy tắc giả lập yêu cầu phải đối chiếu các bản trung gian, việc chưa xem xét Lam là lý do giữ C chờ. Không được tự tưởng tượng nội dung còn thiếu hoặc coi việc xuất hiện của C là đủ để bỏ qua bước xác nhận đó.

Ngược lại, một tổ chức giả lập có thể cho phép công nhận một bản kế thừa khi có quyết định riêng, dù chưa đối chiếu từng bản trung gian. Đó phải là quy tắc hoặc quyết định được nêu rõ. Người học không được mặc định lựa chọn này cho mọi trường hợp.

### 3.3. Có trường hợp không tồn tại một thứ tự chung

Hai thẻ liên quan đến hai phạm vi hành chính độc lập có thể không có quan hệ kế thừa với nhau. Nếu chỉ biết thẻ nào xuất hiện trước, ta vẫn không có cơ sở gọi một bản là “mới hơn” bản kia về mặt nghiệp vụ.

Trong phân tích, **chưa xác lập được quan hệ** là một kết luận hợp lệ. Nó khác với “bằng nhau”, “trùng nhau” hoặc “bản này thay thế bản kia”.

## 4. Đọc mốc thời gian khác nhau bằng nhịp tương đối

### 4.1. Một nhịp chỉ có nghĩa trong thước của nó

Bài dùng hai loại ký hiệu:

- **n1, n2, n3**: thứ tự tương đối trong một ghi nhận giả lập đã được cung cấp riêng.
- **q1, q2, q3**: thứ tự tương đối mà người đối chiếu nhìn thấy các thẻ.

Nếu đề bài nói n1 đứng trước n2, có thể kết luận thứ tự trong chính chuỗi n đó. Nếu q1 đứng trước q2, có thể kết luận thứ tự quan sát trong chuỗi q. Không vì cùng có chữ số 2 mà cho rằng n2 và q2 là cùng một thời điểm.

Không lấy hai ký hiệu ở hai thước khác nhau để tính chênh lệch; cũng không suy ra một khoảng chờ thực tế từ số thứ tự. Khoảng cách giữa các nhịp không mang đơn vị hay độ dài.

### 4.2. Khi nào hai mốc đủ để so sánh?

Trước một kết luận “bản này xảy ra sau bản kia”, người phân tích cần hỏi:

1. Hai mốc đang mô tả cùng một loại ghi nhận hay không?
2. Chúng có thuộc cùng một thước tương đối đã được đề bài xác nhận hay không?
3. Chúng có nằm trong cùng phạm vi hành chính đang xét hay không?
4. Kết luận cần đưa ra là thứ tự quan sát, quan hệ kế thừa hay quyền công nhận?

Nếu không trả lời được, nên ghi rõ giới hạn, chẳng hạn:

> Đã biết C được quan sát trước B trong buổi đối chiếu. Chưa dùng thông tin này để quyết định bản công nhận vì quan hệ kế thừa và điều kiện chấp thuận phải được kiểm tra riêng.

Đây không phải né tránh kết luận. Đó là tách một điều đã biết khỏi một điều chưa được chứng minh.

### 4.3. Các mốc nhìn có vẻ xung đột

Một ghi nhận giả lập có thể đặt B trước C trong chuỗi n, trong khi chuỗi q lại cho thấy C được nhìn thấy trước B. Hai chuỗi đang trả lời hai câu hỏi khác nhau nên chưa chắc có mâu thuẫn.

Chỉ khi hai phát biểu cùng mô tả một loại thứ tự, cùng phạm vi và cùng thước, nhưng đưa ra kết luận đối nghịch, mới cần xem xét như một bất nhất hành chính. Khi đó, không tự chọn phát biểu thuận tiện hơn để ghi đè sổ; giữ nguyên điều đã công nhận và chuyển phần chưa rõ sang diện chờ xác nhận.

## 5. Giữ chờ có kiểm soát thay vì ghi đè theo lần xuất hiện cuối

### 5.1. Giữ chờ là một kết luận tạm thời có lý do

**Giữ chờ** nghĩa là đã ghi nhận sự xuất hiện của thẻ nhưng chưa cho phép nó thay đổi bản đang được công nhận trong phạm vi đang xét.

Giữ chờ không có nghĩa là:

- Thẻ chắc chắn sai.
- Bản đang được công nhận chắc chắn là kết luận cuối cùng.
- Thẻ bị xóa hoặc bị coi như chưa từng xuất hiện.
- Toàn bộ hoạt động của tổ chức phải dừng lại.

Trong bài này, phạm vi giữ chờ chỉ là quyết định cập nhật **sổ hành chính giả lập**. Không suy rộng sang quyết định chuyên môn, hoạt động thực tế hoặc các quyền nghĩa vụ khác.

### 5.2. Mỗi lần giữ chờ cần trả lời được điều gì?

Một ghi chú hành chính ngắn cần nói rõ:

- Đang giữ chờ việc công nhận bản nào.
- Điều còn thiếu hoặc bất nhất là gì.
- Bản nào vẫn đang được công nhận trong lúc chờ.
- Vai trò nào có quyền giải quyết điểm chưa rõ.
- Căn cứ nào sẽ cho phép kết thúc trạng thái chờ.

Không cần kể lại nội dung thẻ. Ví dụ:

> C đã được quan sát. Việc công nhận Trắng còn chờ vì Lam chưa được đối chiếu theo quy tắc của bài. Đỏ vẫn là bản đang được công nhận. Người duyệt hành chính chỉ xem xét lại khi phần xác nhận Lam đã có kết luận.

Ví dụ này không tự đặt thời hạn, không tự cấp quyền và không khẳng định C đúng hay sai.

### 5.3. Khi chờ kết thúc

Nếu căn cứ còn thiếu đã được xác nhận, người có thẩm quyền có thể ra quyết định công nhận theo quy tắc của tình huống. Lịch sử phải cho thấy có thay đổi từ “chưa đủ căn cứ” sang “đủ căn cứ”, thay vì sửa lại quá khứ như thể thẻ luôn được công nhận ngay khi xuất hiện.

Nếu xuất hiện căn cứ trái ngược, người duyệt có thể tiếp tục giữ chờ hoặc kết luận không chấp thuận trong phạm vi đang xét. “Không chấp thuận” vẫn cần lý do và dấu vết quyết định, không phải xóa thẻ khỏi lịch sử.

### 5.4. Sơ đồ lập luận hành chính

```mermaid
flowchart TD
    A["Ghi nhận tên thẻ đóng kín và nhịp quan sát"] --> B["Xác định đúng sổ và phạm vi"]
    B --> C{"Đủ căn cứ kế thừa và điều kiện của ca?"}
    C -->|Chưa đủ| D["Giữ bản đang công nhận và ghi rõ phần chờ"]
    D --> E["Ghi căn cứ còn thiếu và vai trò được giải quyết"]
    E --> F["Có kết luận hành chính bổ sung"]
    F --> C
    C -->|Đủ| G["Người duyệt kết luận trong phạm vi được giao"]
    G --> H["Ghi quyết định mới cùng quan hệ với quyết định trước"]
    H --> I["Chỉ rõ bản đang công nhận và giữ nguyên lịch sử"]
```

Sơ đồ mô tả cách giải thích quyết định trong buổi học, không phải luồng vận hành hoặc trao đổi kỹ thuật. Nhánh chờ không tự đi đến công nhận: kết luận bổ sung có thể vẫn chưa đủ căn cứ, và chỉ người duyệt mới có quyền kết luận thay đổi.

## 6. Sản phẩm mẫu: thẻ C xuất hiện trước B

### 6.1. Dữ kiện và quy tắc riêng của ca

Tất cả dữ kiện dưới đây là giả lập và chỉ có hiệu lực trong bài:

- Sổ Sương có dòng kế thừa đã được xác nhận: **Đỏ → Lam → Trắng**.
- Trước buổi đối chiếu, Đỏ đã là bản đang được công nhận.
- A gắn với việc xem xét Đỏ; B gắn với Lam; C gắn với Trắng. Các thẻ vẫn đóng kín.
- Thứ tự quan sát: **q1 thấy A; q2 thấy C; q3 thấy B**.
- Quy tắc của ca: không công nhận một bản kế thừa khi việc đối chiếu bản trung gian còn bỏ ngỏ.
- Sau q3, ban duyệt xác nhận việc đối chiếu Lam đã hoàn tất và không còn điểm chưa rõ trong dòng kế thừa đang xét.
- Không có quy tắc tự động công nhận theo lần xuất hiện cuối. Mọi thay đổi bản công nhận đều cần kết luận của người duyệt hành chính.

### 6.2. Phân tích theo từng nhịp quan sát

| Nhịp tương đối | Điều quan sát được | Kết luận có thể bảo vệ bằng dữ kiện |
|---|---|---|
| q1 | A xuất hiện | Tiếp tục công nhận Đỏ theo quyết định đã có; việc nhìn thấy A không tự tạo một lần công nhận mới |
| q2 | C xuất hiện, chưa thấy B | Ghi nhận C, giữ chờ việc công nhận Trắng vì Lam chưa được đối chiếu; không thay Đỏ bằng Trắng chỉ dựa vào lần xuất hiện này |
| q3 | B xuất hiện | Ghi nhận B; chưa kết luận Lam được công nhận chỉ vì B đến cuối; chờ kết quả đối chiếu và quyết định có thẩm quyền |
| Sau q3 trong trình tự của ca | Đã có xác nhận đối chiếu và quyết định công nhận kế tiếp | Có thể lần lượt ghi quyết định công nhận Lam rồi Trắng theo quy tắc của ca; bản đang được công nhận cuối cùng là Trắng |

“Sau q3” chỉ là vị trí tương đối trong câu chuyện, không phải một khoảng thời gian vận hành. Bảng không mô tả quá trình trao đổi kỹ thuật.

### 6.3. Tại sao không dừng ở Lam?

B xuất hiện cuối nhưng Lam không phải điểm cuối của dòng kế thừa đã được xác nhận. Nếu sau khi đối chiếu đã đủ căn cứ công nhận Trắng, việc giữ Lam chỉ vì “thẻ B đến gần đây nhất” là sử dụng sai tiêu chí.

Ngược lại, cũng không được lấy kết quả cuối của ca để nói rằng công nhận Trắng ngay tại q2 luôn đúng. Tại q2, điều kiện riêng của tình huống vẫn chưa được đáp ứng. Cần đánh giá mỗi quyết định theo căn cứ có tại nhịp đó.

### 6.4. Lịch sử cần giải thích được điều gì?

Một người chỉ đọc sổ sau buổi đối chiếu phải hiểu được:

- Vì sao tại q2 vẫn giữ Đỏ.
- Vì sao C đã xuất hiện nhưng Trắng chưa được công nhận.
- Điều gì đã làm thay đổi kết luận sau khi B được xem xét.
- Ai đã công nhận Lam và Trắng trong phạm vi giả lập.
- Vì sao Đỏ và Lam còn trong lịch sử dù Trắng là bản đang được công nhận.

Chỉ ghi dòng cuối “Trắng” là chưa đủ để giải thích quá trình. Ngược lại, lưu toàn bộ lịch sử mà không phân biệt bản đang được công nhận cũng khiến người đọc hiểu sai.

### 6.5. Biên bản hoàn chỉnh chốt ca chính

**Phạm vi:** chỉ sổ Sương. **Đầu vào:** đúng các xác nhận và quy tắc tại mục 6.1; mọi thẻ tiếp tục đóng kín. Bảng sau làm rõ các quyết định đã nêu ở mục 6.2, không thêm một thước thời gian chung.

| Vị trí trong câu chuyện | Ghi nhận hoặc quyết định trong sổ | Bản đang công nhận | Phần còn chờ | Trách nhiệm và căn cứ |
|---|---|---|---|---|
| Trước buổi đối chiếu | Giữ quyết định công nhận Đỏ đã có | Đỏ | Chưa có phần chờ của ca này | Người duyệt chịu trách nhiệm về quyết định nền đã được đề bài xác nhận |
| q1 | Ghi đã thấy A; không lập thêm quyết định công nhận | Đỏ | Không phát sinh chỉ từ A | Người ghi nhận chỉ ghi quan sát |
| q2 | Ghi đã thấy C; lập ghi chú giữ chờ Trắng | Đỏ | Công nhận Trắng, do Lam chưa được đối chiếu | Người đối chiếu nêu thiếu căn cứ; người duyệt có quyền giải quyết khi có kết luận về Lam |
| q3 | Ghi đã thấy B; chưa tự thay bản công nhận | Đỏ | Trắng vẫn chờ kết luận về Lam và quyết định công nhận | Người ghi nhận không có quyền dùng việc B đến cuối để công nhận Lam |
| Kết luận về Lam sau q3 | Ghi xác nhận đối chiếu Lam đã hoàn tất và quyết định công nhận Lam kế thừa Đỏ | Lam | Trắng chờ quyết định công nhận riêng | Người duyệt dựa vào xác nhận dòng kế thừa và kết luận đối chiếu |
| Kết luận tiếp về Trắng | Ghi quyết định công nhận Trắng kế thừa Lam; kết thúc phần chờ Trắng | Trắng | Không còn phần chờ trong ca chính | Người duyệt xác nhận các điều kiện của ca đã đủ; giữ các quyết định về Đỏ, Lam và ghi chú q2 |

**Điểm phân tích thiết kế: xếp rõ căn cứ thay vì chọn thẻ thắng.**

1. **Tách quan sát khỏi quyết định:** hàng q3 vẫn ghi nhận B mà không tự công nhận Lam. Nhờ vậy, thẩm quyền không bị chuyển từ người duyệt sang người nhìn thấy thẻ.
2. **Chỉ rõ phạm vi và điều kiện:** tất cả kết luận thuộc sổ Sương và quy tắc đối chiếu trung gian của ca. Không dùng quyết định ở sổ khác hoặc tự mặc định một quy tắc chung cho mọi cơ sở.
3. **Tách bản hiện hành khỏi lịch sử:** Trắng là bản cuối đang được công nhận, nhưng Đỏ, Lam và việc giữ chờ tại q2 vẫn giải thích được. Đổi bản công nhận không làm cho quyết định tại q2 trở thành sai ở thời điểm lập luận đó.
4. **Có căn cứ kết thúc chờ:** việc thấy B chưa đủ. Biên bản chỉ kết thúc chờ khi đã có kết luận đối chiếu và quyết định công nhận của người duyệt.

### 6.6. Tiêu chí chấp nhận cho sản phẩm mẫu

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| CN-1 | Đỏ đang được công nhận, Lam chưa được đối chiếu | C được quan sát tại q2 | Ghi C đã xuất hiện, Trắng chờ có lý do, Đỏ vẫn được công nhận; không mở thẻ |
| CN-2 | Chỉ mới có quan sát B tại q3 | Người ghi nhận chốt phần quan sát | Không tự công nhận Lam hoặc kết thúc chờ Trắng; quyền duyệt không đổi |
| CN-3 | Đã đủ điều kiện đối chiếu và có các quyết định kế tiếp của người duyệt | Chốt ca chính | Trắng được công nhận sau Lam; giữ được quan hệ với Đỏ và ghi chú chờ tại q2 |
| CN-4 | Chỉ có n2 và q3, không có quy ước đối chiếu hai thước | Người đọc cần kết luận thứ tự chung | Ghi chưa đủ căn cứ so sánh; không tính khoảng chờ hay suy ra quyền kế thừa |
| CN-5 | Chưa có kết luận về Lam | Người đọc lập bản chốt cho nhánh ngoại lệ | Trắng tiếp tục chờ, Đỏ vẫn được công nhận; nêu căn cứ thiếu và vai trò cần giải quyết |

### 6.7. Nhánh ngoại lệ có đầu ra riêng

Nếu dừng câu chuyện ở lúc **chưa có kết luận về Lam**, không được sao chép hàng công nhận Trắng từ ca chính. Biên bản nhánh này ghi: “Đã quan sát C; Trắng còn chờ do điều kiện đối chiếu Lam chưa hoàn tất. Đỏ vẫn đang được công nhận. Người duyệt hành chính chỉ xem xét thay đổi khi có kết luận về Lam và đủ các điều kiện của ca. Giữ nguyên ghi chú quan sát và lý do chờ.” Đây là một nhánh độc lập, không phải kết luận cuối cộng thêm vào ca đã chốt Trắng.

## 7. Những nhánh cần tách khỏi ca chính

### 7.1. B chưa xuất hiện hoặc chưa có kết luận đối chiếu

C vẫn ở diện chờ. Không dựng thêm một bản Lam giả để lấp khoảng trống. Không tự nới quy tắc chỉ vì người đối chiếu muốn sớm có kết quả cuối.

Kết luận hành chính hợp lệ lúc này là: chưa đủ căn cứ để công nhận Trắng theo quy tắc của ca. Người chịu trách nhiệm cần xem xét điểm còn thiếu; bài không áp đặt thời hạn hay hành động thực tế.

### 7.2. Có một thẻ khác cũng được gọi là C

Tên gọi giống nhau hoặc thứ tự xuất hiện gần nhau chưa đủ chứng minh đó là cùng một thẻ đã được ghi nhận. Bài không sử dụng nội dung bên trong thẻ để phân biệt.

Nếu dữ kiện không xác nhận quan hệ giữa hai lần quan sát, chỉ kết luận **chưa xác định** và giữ chờ quyết định có liên quan. Nếu đề bài xác nhận đó là cùng thẻ cũ được nhìn thấy lần nữa, lần quan sát mới không tự tạo quyền thay thế hoặc một quyết định công nhận mới.

### 7.3. Có hai nhánh kế thừa khác nhau

Giả sử một xác nhận nói **Đỏ → Lam**, còn một xác nhận khác nói **Đỏ → Vàng**. Nếu chưa có quyết định giải thích quan hệ giữa Lam và Vàng, không xếp chúng theo thứ tự xuất hiện rồi chọn một bản thắng.

Đây là điểm cần quyết định của người có thẩm quyền về quan hệ hành chính, không phải bài toán sắp xếp đơn thuần. Giữ dấu vết của cả hai xác nhận và giữ chờ phần tranh chấp trong sổ giả lập.

### 7.4. Cần đính chính một quyết định đã công nhận

Một quyết định đính chính phải nói rõ nó thay đổi kết luận nào và để lại quan hệ với quyết định trước. Không xóa dấu vết quyết định cũ để tạo cảm giác lịch sử luôn nhất quán.

Bài chỉ xét việc công nhận trong sổ hành chính hư cấu. Một đính chính ở đây không được hiểu là cho phép tự đổi các đối tượng khác hoặc suy ra tác động chuyên môn, tài chính hay quyền truy cập trong hệ thống thật.

## 8. Trách nhiệm và quyền xem xét

Đối với tình huống giả lập, nên tách tối thiểu ba trách nhiệm:

| Vai trò trong buổi học | Trách nhiệm | Giới hạn |
|---|---|---|
| Người ghi nhận quan sát | Ghi đúng thứ tự nhìn thấy thẻ và giữ lại ghi chú trước đó | Không tự quyết định bản nào có quyền kế thừa |
| Người đối chiếu hành chính | Chỉ ra chỗ thiếu căn cứ, sai phạm vi hoặc quan hệ chưa rõ | Không biến suy đoán thành xác nhận đã có thẩm quyền |
| Người duyệt hành chính | Kết luận việc công nhận trong phạm vi được giao và nêu căn cứ | Không sửa lịch sử để che đi quyết định trước hoặc quyết định của vai trò khác |

Quyền được xem ghi chú và quyền được duyệt thay đổi là hai quyền khác nhau. Tất cả thẻ trong bài đều đóng kín; người học không cần và không được mở thẻ để hoàn thành phân tích.

Khi đưa yêu cầu vào tài liệu phân tích, tránh câu “ai thấy sau thì cập nhật lại”. Cần chỉ rõ ai được ghi nhận quan sát, ai được kết luận quan hệ và ai được thay đổi bản công nhận. Không cần mô tả cơ chế kỹ thuật cấp quyền để xác định ranh giới trách nhiệm này.

## 9. Viết yêu cầu và tiêu chí chấp nhận cho sổ giả lập

### Yêu cầu A: Không dùng thứ tự quan sát làm quyền ghi đè

**Phát biểu:** Thứ tự xuất hiện chỉ được dùng để mô tả quan sát. Thay đổi bản công nhận phải có căn cứ kế thừa và quyết định hợp lệ trong cùng phạm vi.

**Tiêu chí chấp nhận:** Với thứ tự A, C, B của ca chính, kết luận cuối không được dừng ở Lam chỉ vì B xuất hiện cuối. Người đánh giá phải chỉ ra được quyết định đưa Trắng thành bản đang được công nhận sau khi đủ điều kiện.

### Yêu cầu B: Giữ chờ có lý do và có điểm kết thúc

**Phát biểu:** Khi thiếu căn cứ theo quy tắc của ca, phần công nhận liên quan phải ở diện chờ; bản đã được công nhận trước đó không bị ghi đè chỉ do một thẻ mới xuất hiện.

**Tiêu chí chấp nhận:** Ở q2, người đọc xác định được C đã được quan sát, Trắng còn chờ vì Lam chưa được đối chiếu, và Đỏ vẫn đang được công nhận. Sau khi có đủ căn cứ, người đọc tìm được kết luận kết thúc việc chờ, thay vì chỉ thấy trạng thái biến mất.

### Yêu cầu C: Giữ lịch sử, phân biệt với bản đang được công nhận

**Phát biểu:** Mỗi thay đổi công nhận phải giải thích được mối liên hệ với quyết định trước. Việc đổi bản hiện hành không đồng nghĩa xóa bản trước.

**Tiêu chí chấp nhận:** Sau khi công nhận Trắng, vẫn giải thích được vai trò trước đây của Đỏ và Lam, cùng lý do Trắng chưa được công nhận tại q2.

### Yêu cầu D: Không so sánh mốc khác thước khi chưa có căn cứ

**Phát biểu:** Một kết luận trước/sau phải nêu rõ đang dựa vào chuỗi tương đối nào. Không suy ra thời lượng hoặc quan hệ kế thừa từ các nhịp thuộc hai thước khác nhau.

**Tiêu chí chấp nhận:** Nếu đề chỉ cho n2 và q3 mà không xác nhận khả năng đối chiếu hai thước, câu trả lời phải nêu là chưa đủ căn cứ để so sánh chúng như hai thời điểm chung.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong bài | Cách sửa lập luận |
|---|---|---|
| “Đến cuối thì đúng nhất” | Lam ghi đè Trắng chỉ vì B xuất hiện sau C | Tách nhật ký quan sát khỏi căn cứ kế thừa và quyết định công nhận |
| “Nhịp lớn hơn nghĩa là muộn hơn trong mọi chuỗi” | So sánh n và q như một thước duy nhất | Chỉ so sánh trong thước đã được xác nhận; ghi rõ khi chưa đủ căn cứ |
| “Đã thấy thẻ nghĩa là đã chấp thuận” | Bỏ qua diện chờ và quyền của người duyệt | Ghi riêng điều quan sát được và điều đã được công nhận |
| “Giữ chờ nghĩa là thẻ sai” | Kết luận loại bỏ trước khi có đủ căn cứ | Nêu điều chưa rõ; chỉ kết luận đúng phạm vi bằng chứng hiện có |
| “Bản hiện hành là lịch sử duy nhất cần giữ” | Không giải thích được quyết định tại q2 | Giữ quan hệ các quyết định trước và sau, không sửa ngược quá khứ |
| “Cùng tên thì là cùng thẻ” | Bỏ sót trường hợp chưa rõ quan hệ | Dùng đúng xác nhận của đề bài; không tự đồng nhất từ tên gọi |
| “Mọi thẻ phải nằm trên một hàng trước/sau” | Ép hai phạm vi độc lập hoặc hai nhánh chưa rõ vào một thứ tự giả | Chấp nhận kết luận chưa so sánh được và giữ chờ phần cần duyệt |

## Bài thực hành

### Bài tập 1: Thẻ cuối không phải bản kế thừa cuối

Một sổ giả lập khác có quan hệ đã xác nhận **Hồng → Tím → Bạc**. Hồng đang được công nhận. Thẻ D liên quan đến Hồng, E liên quan đến Tím, F liên quan đến Bạc. Chúng được quan sát theo thứ tự **q1: F; q2: D; q3: E**.

Quy tắc của bài tập yêu cầu đối chiếu đủ các bản trung gian trước khi công nhận bản kế thừa cuối. Sau q3, việc đối chiếu đã hoàn tất và người duyệt có đủ căn cứ công nhận lần lượt Tím, rồi Bạc.

Hãy giải thích:

1. Tại q1, bản nào vẫn đang được công nhận và vì sao?
2. Vì sao q3 không làm Tím trở thành kết luận cuối cùng?
3. Lịch sử cần giữ lại điều gì để giải thích việc chờ của F?

### Bài tập 2: Hai thước khác nhau

Một ghi nhận dùng nhịp **u1, u2**; một nhật ký quan sát dùng nhịp **v1, v2, v3**. Đề không cho quan hệ đối chiếu giữa hai thước. Một người kết luận: “u2 có số nhỏ hơn v3 nên việc ở u2 chắc chắn trước việc ở v3.”

Hãy chỉ ra phần kết luận vượt quá dữ kiện và viết lại thành một câu chỉ nêu điều có thể biết. Không thêm thời gian thực, không tự bổ sung quy ước nối hai thước.

### Bài tập 3: Hai nhánh chưa có quyết định

Bản Xanh đang được công nhận. Có hai xác nhận riêng **Xanh → Cam** và **Xanh → Nâu**. Chưa có quyết định về quan hệ giữa Cam và Nâu. Thẻ liên quan Cam được quan sát trước thẻ liên quan Nâu.

Hãy viết một ghi chú giữ chờ ngắn, trong đó tách rõ điều đã biết, điều chưa rõ, bản vẫn đang được công nhận và vai trò cần giải quyết. Không chọn Nâu chỉ vì thẻ liên quan xuất hiện sau.

### Bài tập 4: Đính chính ghi chú mà không sửa ngược lịch sử

Sổ Gió độc lập với các bài trên. Ngà đang được công nhận; quan hệ **Ngà → Ngọc** đã được xác nhận và ca này không yêu cầu bản trung gian. Tại q1, người ghi nhận thấy thẻ G liên quan Ngọc nhưng chưa có quyết định công nhận. Tại q2, người duyệt đã có đủ căn cứ và quyết định công nhận Ngọc. Tại q3, đề bài xác nhận người ghi nhận nhìn thấy **đúng thẻ G cũ** một lần nữa. Sau đó phát hiện một ghi chú sai: “Ngọc đã được công nhận ngay tại q1.”

Hãy lập bảng bốn dòng: q1, q2, q3 và ghi chú đính chính. Mỗi dòng nêu điều được biết, bản đang công nhận và căn cứ. Giữ lại quan hệ giữa ghi chú sai và đính chính, không xóa dấu vết. Viết thêm hai tiêu chí chấp nhận: một tiêu chí về việc thấy lại G, một tiêu chí về không biến q1 thành quyết định công nhận. Không thay đổi sổ khác hoặc suy ra tác động thực tế.

## Câu hỏi tự kiểm tra

1. Vì sao yêu cầu “chọn thông tin mới nhất” chưa đủ rõ nếu không định nghĩa chữ “mới”?
2. “Đã quan sát” và “đang được công nhận” trả lời hai câu hỏi khác nhau nào?
3. Quan hệ kế thừa đã được xác nhận có tự thay cho điều kiện công nhận và quyền duyệt không? Vì sao?
4. Vì sao phải xác định phạm vi của sổ trước khi bàn về quyền thay thế?
5. Giữ chờ khác gì với không chấp thuận và với xóa dấu vết?
6. Một quyết định đính chính cần giữ quan hệ với quyết định trước để người đọc giải thích được điều gì?

## Đáp án gợi ý

Nên hoàn thành phần trả lời trước khi đọc các gợi ý này.

<details>
<summary>Đáp án 4 bài thực hành</summary>

- **Bài 1:** Hồng vẫn đang được công nhận tại q1 vì điều kiện đối chiếu bản trung gian chưa hoàn tất. Sau khi đủ căn cứ và có quyết định, Bạc mới là bản đang được công nhận cuối cùng; E đến cuối không đưa Tím lên trên Bạc trong dòng kế thừa. Lịch sử phải cho thấy F từng chờ, lý do chờ và quyết định nào đã kết thúc việc chờ.
- **Bài 2:** Không được dùng số thứ tự của hai thước khác nhau để kết luận quan hệ chung. Có thể nói u1 đứng trước u2 trong chuỗi u và v1 đứng trước v2, v2 đứng trước v3 trong chuỗi v, nếu đó là quy ước thứ tự đã cho; chưa xác định được quan hệ giữa u2 và v3.
- **Bài 3:** Có thể ghi: “Đã quan sát các thẻ liên quan Cam và Nâu. Hai xác nhận cùng bắt đầu từ Xanh nhưng chưa có kết luận quan hệ giữa hai nhánh. Giữ chờ thay đổi bản công nhận; Xanh vẫn đang được công nhận. Người duyệt hành chính cần quyết định quan hệ hoặc phạm vi áp dụng trước khi thay đổi sổ.”
- **Bài 4:** Một bảng đạt yêu cầu có thể như sau:

| Dòng | Điều được biết và căn cứ | Bản đang công nhận |
|---|---|---|
| q1 | Đã thấy G; quan hệ Ngà → Ngọc đã biết nhưng chưa có quyết định công nhận Ngọc | Ngà |
| q2 | Có đủ căn cứ và quyết định của người duyệt về Ngọc kế thừa Ngà | Ngọc |
| q3 | Đề xác nhận đó là đúng G cũ được nhìn thấy lại; không có quyết định công nhận mới | Ngọc |
| Đính chính | Gắn ghi chú đính chính với ghi chú sai; nêu q1 chỉ là quan sát, quyết định công nhận Ngọc ở q2; giữ cả hai ghi chú và căn cứ q2 | Ngọc |

Hai tiêu chí chấp nhận: **(1)** Cho trước xác nhận G ở q3 là thẻ cũ, khi ghi lần quan sát này thì không tạo thêm một quyết định công nhận. **(2)** Cho trước ghi chú sai đã được phát hiện, khi bổ sung đính chính thì người đọc vẫn nhận ra ghi chú nào sai, vì sao sai và quyết định q2 nào là căn cứ đúng; không sửa q1 thành thời điểm công nhận. Cách làm này giữ lịch sử quyết định thay vì dùng một câu sửa mới để che đi kết luận trước.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. “Mới” có thể là mới được quan sát hoặc mới hơn trong dòng kế thừa. Không xác định nghĩa sẽ khiến cùng một yêu cầu dẫn tới hai lựa chọn khác nhau, nên cần nêu căn cứ và phạm vi công nhận.
2. “Đã quan sát” trả lời thẻ nào đã được nhìn thấy trong chuỗi quan sát. “Đang được công nhận” trả lời bản nào được dùng làm bản hiện hành theo quyết định có thẩm quyền; việc thấy thẻ không tự tạo quyết định đó.
3. Không. Quan hệ kế thừa là một căn cứ; điều kiện riêng của ca và quyết định người duyệt vẫn phải được đáp ứng. Nếu còn thiếu, phần công nhận liên quan tiếp tục chờ.
4. Vì quan hệ kế thừa và quyết định chỉ có ý nghĩa trong phạm vi được xác nhận. Một thẻ thuộc sổ khác xuất hiện sau không có quyền đổi bản của sổ đang xét.
5. Giữ chờ là chưa đủ căn cứ kết luận việc công nhận. Không chấp thuận là đã có kết luận không công nhận trong phạm vi xét, cần lý do; cả hai đều giữ dấu vết, còn xóa dấu vết làm mất khả năng giải thích điều đã xảy ra.
6. Người đọc cần biết kết luận nào đã có trước, phần nào bị sửa, căn cứ và thẩm quyền nào dẫn đến sửa đổi. Liên kết đó cho phép phân biệt một đính chính minh bạch với việc viết lại lịch sử như thể chưa từng có quyết định cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ dùng tên thẻ đóng kín và nhịp tương đối; không có nội dung thẻ hoặc dữ liệu người bệnh.
- [ ] Mỗi kết luận công nhận ghi rõ thuộc sổ và phạm vi nào.
- [ ] Chuỗi quan sát A, C, B được giữ riêng với dòng kế thừa Đỏ → Lam → Trắng.
- [ ] Tại q2 của ca chính, Đỏ vẫn được công nhận và lý do Trắng chờ được nêu rõ.
- [ ] Tại q3, việc thấy B không bị coi là quyết định tự động công nhận Lam.
- [ ] Bản chốt ca chính chỉ ra các quyết định về Lam rồi Trắng và người duyệt chịu trách nhiệm.
- [ ] Nhánh thiếu kết luận về Lam có đầu ra chờ riêng, không sao chép kết quả Trắng từ ca chính.
- [ ] Không so sánh n với q như một thước chung hoặc suy ra thời lượng từ khoảng cách số thứ tự.
- [ ] Trường hợp cùng tên thẻ chưa rõ quan hệ được tách khỏi trường hợp đề đã xác nhận cùng một thẻ.
- [ ] Phân biệt quyền ghi nhận, quyền đối chiếu và quyền duyệt; không suy rộng quyền xem thành quyền thay đổi.
- [ ] Đính chính giữ liên hệ với ghi chú cũ; bản hiện hành không bị dùng để xóa các quyết định trước.
- [ ] Không có hướng dẫn giao thức, thao tác kỹ thuật, hoạt động chuyên môn, tài chính hoặc tác động thực tế ngoài sổ giả lập.

## Kết luận

Sai thứ tự quan sát không tự làm thay đổi thứ tự kế thừa. Những mốc khác thước cũng không tự tạo thành một dòng thời gian chung. Trong phạm vi sổ hành chính giả lập, cách xử lý có thể giải thích được là giữ nguyên lịch sử, giữ chờ phần chưa đủ căn cứ và chỉ thay đổi bản đang được công nhận theo quyết định đúng thẩm quyền.

Câu hỏi cần trả lời không phải “thẻ nào đến cuối?”, mà là: **“Đối với đúng phạm vi này, căn cứ nào cho phép công nhận bản nào, và lịch sử nào giải thích được quyết định đó?”**

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để tra cứu khái niệm nguồn gốc, quan hệ giữa các bản và dấu vết trách nhiệm. Quy tắc giữ chờ, thứ tự công nhận cùng các sổ màu trong bài là mô hình học tập tự đặt, không phải quy định được các chuẩn này áp dụng sẵn. Chỉ đọc ở mức khái niệm, không dùng bài để triển khai kỹ thuật hoặc đưa ra quyết định thực tế.

1. [W3C, PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/)
   - Tra mục 2.1 và 5.2 về thực thể, quan hệ dẫn xuất và sửa đổi; dùng để phân biệt căn cứ nguồn gốc với thứ tự người đọc nhìn thấy.
2. [HL7 FHIR R4, Provenance: Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html)
   - Tra mục 6.3.1–6.3.3 về bối cảnh hình thành, thay đổi một bản và vai trò chịu trách nhiệm; không coi việc ghi nguồn gốc là quyết định tự động chấp thuận.
3. [HL7 FHIR R4, AuditEvent: Background and Context](https://hl7.org/fhir/R4/auditevent.html)
   - Tra mục 6.4.2 về mục đích giữ dấu vết và ranh giới với Provenance; dùng để đối chiếu cách giải thích lịch sử thay vì xóa kết luận cũ.
