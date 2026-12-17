# Bộ phản hồi bảo hiểm chấp nhận một phần và thanh toán theo nhiều kỳ

> **Trọng tâm bài học:** Đọc phiếu đối chiếu thẻ LK7 bằng cách gắn mỗi số với nguồn, mốc và vai trò; phân biệt đề nghị của người học với bản chốt giáo viên. **Nguyên tắc cốt lõi:** Chỉ tính một lần cho cùng tập điểm và chỉ kết luận trong giới hạn bằng chứng đã được phát, kể cả khi phép tính thiếu thẻ vẫn có thể cho ra một con số quen thuộc.

## Mục tiêu học tập

- Phân loại đúng bốn vai trò: đề nghị B = 400000, bản chốt B = 350000, quan sát B1 = 200000 và B2 = 150000.
- Kiểm chứng tổng K1 = 600000 từ A, B, C mà không cộng lặp tổng nhóm với các phần của chính nhóm đó.
- Phân biệt quan sát độc lập với bản sao bằng mã thẻ và lời ghi giáo viên; giữ riêng bộ LK2.
- Tính đúng chênh từng đoạn K0 → K1 → K2, đồng thời nêu căn cứ và giới hạn giải thích của mỗi đoạn.
- Lập phiếu giải thích có nhánh đủ thẻ và thiếu thẻ, nêu rõ kết luận nào được ghi nhận và kết luận nào chưa tự kiểm chứng.

## Phạm vi của bộ thẻ

Bài thuộc chương **Dữ liệu thực hành** của module **Phân tích nghiệp vụ vận hành cơ sở y tế** (BUSINESS_DOMAIN_HEALTHCARE). Tên bài được giữ theo đề mục của chương. Trong bài này, các từ trong tên đề mục chỉ là tên chủ đề của một bộ thẻ học tập; chúng không quy định ý nghĩa ngoài lớp học cho các số bên dưới.

Toàn bộ dữ liệu là **thẻ tĩnh do giáo viên cung cấp**. Đơn vị duy nhất là **điểm lớp học không thể quy đổi**: không phải tiền, không dùng để mua, nhận hay yêu cầu bất kỳ thứ gì. A, B, C chỉ là ba nhãn trong bảng phân loại giả tưởng. LK7 và LK2 là mã hai bộ thẻ độc lập, không đại diện cho người hay hồ sơ thật. Các mốc K0, K1, K2 chỉ là thứ tự ảnh chụp của cùng một bộ thẻ, không phải ngày hạn hoặc kỳ giao dịch.

Người học chỉ đọc, so sánh và giải thích sổ thẻ đã được phát. Không thực hiện hay mô phỏng việc gửi yêu cầu, xác định quyền lợi, áp dụng chính sách, thu hoặc chuyển tiền, hoàn trả, liên hệ dịch vụ thật hay thực hiện thao tác chuyên môn y tế. Bài cũng không thiết kế phần mềm, giao diện hoặc cách kết nối hệ thống. Kết quả học tập là một lời giải thích có căn cứ, không phải một chỉ dẫn hành động ngoài lớp.

## 1. Quy ước đọc trước khi cộng số

Mỗi thẻ được nhận diện bằng **mã bộ thẻ, mốc, mã thẻ và vai trò của số**. Số lớn hay nhỏ không quyết định thẻ nào là bản chốt. Nguồn và lời ghi của giáo viên mới cho biết một số được dùng để làm gì.

| Thuật ngữ trong bài | Nghĩa trong bộ thẻ lớp học | Điều không được tự suy ra |
|---|---|---|
| Đề nghị ban đầu | Cách gán nhãn mà người học đã ghi trên thẻ nháp | Chưa phải phân nhóm được giáo viên chấp nhận |
| Bản chốt của giáo viên | Thẻ giáo viên xác nhận làm căn cứ cho mốc được nêu | Không tự áp dụng ngược cho mọi mốc khác |
| Quan sát độc lập | Một thẻ bằng chứng riêng, được giáo viên đánh dấu không trùng quan sát khác trong cùng phép đọc | Không tự hiểu là một tổng điểm mới nằm ngoài bản chốt |
| Bản sao | Bản hiển thị thêm của cùng một mã quan sát | Không làm xuất hiện quan sát độc lập thứ hai |
| Tổng phân nhóm | Tổng điểm của các nhãn A, B, C trên cùng bản chốt LK7-K1 | Không bao gồm thẻ nháp, bản sao hoặc bộ LK2 |
| Phần còn lại | Phần điểm trên thẻ LK7-K2 sau khi đối chiếu đủ các quan sát mà giáo viên chỉ định | Không phải một nghĩa vụ hay quyền yêu cầu thực tế |

Quy ước của giáo viên cho bộ này: **B1, B2 và C1 là ba quan sát độc lập với nhau**. B1 và B2 cùng giải thích nhóm B; C1 giải thích nhóm C. Chúng không giao nhau và không phải những số được cộng thêm vào tổng phân nhóm. Nếu bỏ mất lời xác nhận này, người học chưa đủ căn cứ để suy ra cùng một kết quả cuối chỉ từ ba giá trị.

### Sơ đồ đọc căn cứ trên phiếu lớp học

Sơ đồ mô tả cách người học đọc bộ thẻ tĩnh, không mô tả các bước tạo hay thay đổi dữ liệu ngoài lớp. Việc cộng số chỉ có ý nghĩa sau khi xác định đúng quan hệ giữa các thẻ.

```mermaid
flowchart TD
    T["Các thẻ giáo viên đã phát"] --> S["Đọc mã bộ thẻ, mốc, nguồn và vai trò"]
    S --> L{"Thẻ thuộc bộ LK7?"}
    L -->|Không, thuộc LK2| O["Giữ LK2 riêng ngoài tổng LK7"]
    L -->|Có| D{"Bản sao đã được xác nhận?"}
    D -->|Có| U["Gắn với quan sát gốc, không thêm điểm"]
    D -->|Không| R["Giữ vai trò đề nghị, bản chốt hoặc quan sát"]
    U --> E{"Đủ quan sát và lời xác nhận độc lập?"}
    R --> E
    E -->|Có| F["Đối chiếu B1, B2, C1 với K1 và K2"]
    E -->|Không| M["Ghi căn cứ còn thiếu, giới hạn kết luận"]
    F --> K["Phiếu giải thích có căn cứ cho từng đoạn"]
    M --> K
    O --> K
```

Nhánh “không phải bản sao đã xác nhận” không tự khẳng định thẻ là quan sát độc lập. Nếu danh tính hoặc quan hệ giữa hai bản hiển thị chưa rõ, phiếu đi theo nhánh chưa đủ căn cứ.

## 2. Dữ liệu được phát

### 2.1. Các thẻ chính của LK7

| Mã thẻ | Nguồn, mốc và vai trò | Nội dung giáo viên cho biết |
|---|---|---|
| LK7-K0 | Giáo viên, ảnh chụp mở đầu | Tổng trên thẻ là 900000 điểm |
| LK7-B-NHAP | Người học, bản đề nghị ban đầu trước bản chốt K1 | Đề nghị gán B là 400000 điểm; thẻ nháp được giữ để so sánh |
| LK7-K1 | Giáo viên, bản chốt tại K1 | Tổng phân nhóm là 600000 điểm: B = 350000, C = 100000, A = 150000 |
| LK7-B1 | Giáo viên, quan sát độc lập thứ nhất của B trong tập đối chiếu K2 | 200000 điểm; thuộc nhóm B của bản chốt K1 |
| LK7-B2 | Giáo viên, quan sát độc lập thứ hai của B trong tập đối chiếu K2 | 150000 điểm; khác quan sát B1 và không chồng lấn B1 |
| LK7-C1 | Giáo viên, quan sát riêng của C trong tập đối chiếu K2 | 100000 điểm; thuộc nhóm C, độc lập với B1 và B2 |
| LK7-K2 | Giáo viên, ảnh chụp sau đối chiếu đủ B1, B2, C1 | Phần còn lại là 150000 điểm; tương ứng nhóm A của K1 |

Thẻ K0 và K1 xác nhận hai tổng liên tiếp. Bộ thẻ không giải thích chi tiết vì sao tổng đổi từ 900000 thành 600000. Vì vậy, chỉ được mô tả **độ chênh đã cho**, không bịa một nguyên nhân hay dùng chênh lệch của riêng B để giải thích thay.

### 2.2. Hai thẻ dễ gây nhầm

| Thẻ được nhìn thấy | Lời ghi kèm theo | Cách giữ trong lời giải |
|---|---|---|
| Bản sao LK7-B1 | Cùng mã quan sát gốc LK7-B1, cùng 200000 điểm, được giáo viên ghi rõ là bản sao | Có thể ghi nhận là đã thấy bản sao, nhưng chỉ tính quan sát B1 một lần |
| LK2-CU | Thẻ cũ của bộ LK2 độc lập, có 100000 điểm | Giữ riêng dưới mã LK2; không thêm vào bất kỳ tổng nào của LK7 |

Tổng cộng có thể nhìn thấy hai dòng mang 200000 của B1 và bản sao, nhưng chỉ có **một quan sát B1**. Tương tự, LK7-C1 và LK2-CU đều có số 100000 không có nghĩa là chúng thuộc cùng một bộ hoặc thay thế được nhau.

## 3. Đọc riêng nhãn B: đề nghị, bản chốt, rồi quan sát

### 3.1. Giữ nguyên hai vai trò 400000 và 350000

Lời giải phải bảo toàn cả hai nguồn:

> Người học đề nghị B = 400000 điểm trên thẻ nháp. Giáo viên chốt B = 350000 điểm trên LK7-K1. Khi giải thích phân nhóm tại K1, dùng 350000 điểm; giữ 400000 điểm ở phần lịch sử đề nghị.

Chênh lệch giữa hai số là:

**400000 − 350000 = 50000 điểm.**

Đây chỉ là chênh giữa đề nghị B và B trên bản chốt. Nó không phải độ chênh giữa tổng LK7-K0 và tổng LK7-K1. Bộ thẻ không cho biết lý do giáo viên chọn 350000, nên không diễn giải 50000 thành một loại khoản nào khác.

Không xóa 400000 khỏi lời kể vì khi đó mất nguồn của đề nghị ban đầu. Cũng không thay B trên K1 bằng 400000 vì như vậy đã bỏ qua vai trò của bản chốt giáo viên.

### 3.2. Hai quan sát độc lập giải thích đúng một nhóm B

Bộ thẻ đã xác nhận B1 và B2 là hai quan sát khác nhau. Khi đọc nhóm B:

**B1 + B2 = 200000 + 150000 = 350000 điểm.**

Giá trị này bằng B trên K1. Hai quan sát giúp người học giải thích nhóm B bằng các phần cấu thành, chứ không sinh ra một nhóm B thứ hai.

| Cách diễn đạt | Đánh giá và lý do |
|---|---|
| B trên K1 là 350000; B1 và B2 giải thích lần lượt 200000 và 150000 của nhóm này | Đúng vai trò của tổng nhóm và các phần |
| B có 350000 trên K1 cộng thêm 350000 từ B1 và B2 | Sai vì cộng tổng nhóm với các phần của chính nó |
| B là 400000 vì đó là số xuất hiện trước | Sai vì dùng đề nghị thay bản chốt K1 |
| B là 550000 vì B1 xuất hiện hai lần và B2 một lần | Sai vì coi bản sao B1 thành quan sát độc lập |

Con số đúng cho B trong tổng phân nhóm vẫn là **350000, chỉ tính một lần**. Khi chuyển từ cách nhìn “theo nhãn” sang “theo quan sát”, người học đổi cách giải thích cùng một nhóm, không đổi tổng của nhóm.

## 4. Ghép A, B, C trên đúng bản chốt K1

Các nhóm của LK7-K1 được đọc như sau:

| Nhãn | Điểm trên bản chốt K1 | Căn cứ giải thích |
|---|---:|---|
| B | 350000 | Giáo viên chấp nhận; được giải thích bởi B1 = 200000 và B2 = 150000 |
| C | 100000 | Nhóm riêng trên K1; được giải thích bởi C1 = 100000 |
| A | 150000 | Phần còn lại trong phân nhóm K1, do giáo viên ghi rõ |
| **Tổng phân nhóm LK7-K1** | **600000** | **350000 + 100000 + 150000** |

Có thể đối chiếu số của A từ chính bản chốt:

**600000 − 350000 − 100000 = 150000 điểm.**

Phép trừ này chỉ kiểm tra sự khớp nhau giữa tổng và các nhóm đã được giáo viên cho. Không tự đặt tên mới cho A hoặc gán A cho một chủ thể thật. C vẫn là nhóm riêng, không gộp 100000 của C vào B chỉ vì B được giải thích bằng hai quan sát.

Ba phép kiểm tra cần kể được bằng lời:

1. Các nhóm đều thuộc LK7 và cùng mốc K1.
2. Tổng các nhóm đúng bằng 600000 điểm.
3. Trong tổng này, B chỉ xuất hiện một lần, C chỉ một lần và A chỉ một lần; 400000 của thẻ nháp, bản sao B1 và 100000 của LK2 không tham gia.

## 5. Đọc chuỗi tĩnh LK7 qua ba mốc

Chuỗi do giáo viên phát là:

**LK7-K0: 900000 → LK7-K1: 600000 → LK7-K2: 150000 điểm.**

Các mũi tên biểu diễn thứ tự các ảnh chụp liên tiếp để so sánh. Người học không dùng chúng làm hướng dẫn tạo sự kiện hoặc thay đổi một sổ thật.

### 5.1. Từ K0 đến K1: chênh −300000

**600000 − 900000 = −300000 điểm.**

Cách nói đủ căn cứ là: “Tổng trên thẻ giảm 300000 điểm từ K0 sang K1.” K0 và K1 là căn cứ của phép tính này. Không nói chênh 300000 là chênh B vì chênh đề nghị B với bản chốt B chỉ là 50000. Không ghép hai chênh lệch này thành một câu chuyện nguyên nhân mà bộ thẻ chưa cung cấp.

### 5.2. Từ K1 đến K2: chỉ giải thích −450000 khi đủ bằng chứng

Theo quy ước được ghi trên bộ thẻ, phần đối chiếu tại K2 gồm B1, B2 và C1 độc lập, không chồng lấn:

**200000 + 150000 + 100000 = 450000 điểm.**

Khi đã có đủ ba quan sát và lời xác nhận vai trò của chúng:

**600000 − 450000 = 150000 điểm.**

Vì thế, độ chênh giữa hai thẻ là:

**150000 − 600000 = −450000 điểm.**

Có thể giải thích cùng kết quả bằng tổng nhóm B và C:

**350000 + 100000 = 450000 điểm.**

Hai cách tính 450000 là **hai cách trình bày của cùng một tập điểm**. Không cộng kết quả của hai cách với nhau. Đặc biệt, không thực hiện “B trên K1 + B1 + B2 + C1” vì sẽ tính B hai lần.

### 5.3. Không trộn các mốc vào một tổng mới

900000, 600000 và 150000 là ba giá trị của chuỗi ở ba mốc khác nhau. Chúng không phải ba nhóm đồng thời để cộng thành tổng 1650000. Nếu mục tiêu là mô tả chuỗi, chỉ nêu từng mốc và chênh của mỗi cặp mốc liên tiếp.

Độ chênh toàn chuỗi là 150000 − 900000 = −750000 điểm. Nó khớp với −300000 cộng −450000 nhưng không thay thế yêu cầu trình bày từng đoạn. Đoạn đầu dựa vào K0 và K1; đoạn sau cần thêm bộ quan sát đầy đủ để giải thích theo quy ước lớp học.

## 6. Khi thiếu thẻ, kết luận đến đâu?

Một bài đọc tốt phải nêu được giới hạn của bằng chứng. Kết quả tính khớp số không đủ nếu thẻ không cho biết nguồn, mốc hoặc tính độc lập.

| Tình huống trên bàn học | Điều có thể nói | Điều chưa được nói |
|---|---|---|
| Có K1, B1 và C1; chưa có B2, cũng chưa có K2 | Các quan sát đã biết là B1 = 200000 và C1 = 100000; theo quy ước chúng khác nhau nên phần đã biết là 300000 | Chưa xác nhận phần đối chiếu đầy đủ là 450000 hoặc phần còn lại cuối là 150000 |
| Có K1 và bản chốt B = 350000 nhưng chỉ thấy B1 | Có thể nói bản chốt ghi B = 350000; phần giải thích bằng quan sát còn thiếu | Không tự tạo thẻ B2 = 150000 rồi coi là đã thấy bằng chứng |
| Có thẻ K2 ghi 150000 nhưng thiếu B2 | Có thể trích đúng rằng giáo viên ghi 150000 trên K2, kèm chú thích chưa đủ thẻ để tự giải thích đoạn sau | Không báo rằng đã tự đối chiếu đủ phép giảm 450000 |
| Có hai thẻ giá trị 200000 nhưng chưa rõ có cùng mã quan sát không | Có hai bản hiển thị cần được giáo viên làm rõ quan hệ | Không tự cộng thành 400000 và cũng không tự loại một thẻ chỉ vì bằng số |
| Có B1 và B2 nhưng mất lời ghi chúng độc lập, không chồng lấn | Hai thẻ lần lượt ghi 200000 và 150000 | Chưa dùng tổng 350000 làm kết luận đã được kiểm chứng bằng hai quan sát độc lập |
| Có LK2-CU = 100000, thiếu LK7-C1 | LK2 là bộ riêng, không lấp chỗ trống của LK7 | Không thay C1 bằng thẻ LK2 chỉ để khớp phép tính |

Trong tình huống thứ nhất, 600000 − 300000 = 300000 chỉ là phần chưa được giải thích bởi các quan sát hiện có. Không gọi nó là K2, vì tập quan sát chưa đầy đủ và K2 chưa được phát.

Một cách ghi ngoại lệ phù hợp là:

> LK7 chưa đủ căn cứ đối chiếu đoạn K1 → K2: còn thiếu thẻ B2 trong tập giáo viên chỉ định. Đã thấy B1 và C1 với tổng 300000 điểm. Chưa kết luận phần đối chiếu đầy đủ là 450000 hoặc phần còn lại cuối là 150000. Cần giáo viên cung cấp thẻ còn thiếu trước khi hoàn tất lời giải thích.

Đây là ghi chú trên bài tập cho giáo viên, không phải thủ tục xử lý một dịch vụ thực tế. Khi chưa rõ dữ liệu, giữ nguyên thẻ đã nhận và giới hạn lời kết luận; không sửa số để làm cho phép tính khớp.

## 7. Sản phẩm mẫu: phiếu giải thích trọn vẹn

**Đầu vào:** Giáo viên phát trọn bộ thẻ ở mục 2, gồm K0, thẻ nháp, K1, B1, B2, C1, K2, bản sao B1 và thẻ LK2-CU; lời ghi xác nhận B1, B2, C1 độc lập còn nguyên. **Đầu ra:** Một phiếu giải thích trên giấy, giữ được nguồn và vai trò của từng số, hai đoạn chênh, những thẻ không tham gia tổng và giới hạn nguyên nhân chưa biết.

### 7.1. Phiếu đã hoàn thành với bộ đầy đủ

Với bộ thẻ đầy đủ ở mục 2, một người học có thể trình bày:

> Tôi đọc riêng bộ LK7. Trên thẻ nháp, người học đề nghị nhãn B là 400000 điểm; bản chốt LK7-K1 của giáo viên chấp nhận B là 350000 điểm. Hai giá trị có vai trò khác nhau nên tôi giữ cả hai và dùng 350000 cho phân nhóm K1.
>
> B1 và B2 là hai quan sát độc lập, lần lượt 200000 và 150000 điểm, giải thích đúng 350000 của B. Bản sao của B1 không thêm điểm. C là nhóm riêng 100000, còn A là 150000. Tổng phân nhóm K1 là 600000 điểm.
>
> Chuỗi thẻ LK7 là 900000 → 600000 → 150000. Đoạn đầu chênh −300000; bộ thẻ chưa giải thích nguyên nhân của chênh này. Đoạn sau chênh −450000, được giải thích bởi B1 + B2 + C1 khi đã có đủ thẻ và xác nhận chúng không chồng lấn. Tổng 450000 ấy đã bao gồm B một lần và C một lần.
>
> Tôi giữ riêng 100000 điểm của thẻ cũ LK2. Nó không tham gia phân nhóm hoặc chuỗi LK7. Tất cả con số ở đây là điểm lớp học không thể quy đổi.

Lời giải thích này giữ được ai nêu đề nghị, ai chốt phân nhóm, con số nào là một phần của con số nào và bằng chứng nào cần cho mỗi kết luận. Nó không tự bổ sung nguyên nhân ngoài dữ liệu.

Hai ô căn cứ trên phiếu đầy đủ được điền như sau:

| Ô trên phiếu | Nội dung đã điền |
|---|---|
| Được trích từ thẻ | B nháp 400000 do người học đề nghị; giáo viên ghi B = 350000 tại K1, chuỗi K0 = 900000, K1 = 600000, K2 = 150000 |
| Đã tự đối chiếu đủ căn cứ | B1 + B2 = 350000; B1 + B2 + C1 = 450000 nhờ đủ thẻ và lời xác nhận độc lập; 600000 − 450000 = 150000 khớp K2 |
| Giới hạn còn giữ | Tính được chênh K0 → K1 là −300000 nhưng chưa biết nguyên nhân; không dùng LK2 hay bản sao B1 để giải thích thêm |

### 7.2. Ba lựa chọn thiết kế phiếu và lý do

1. **Giữ cả đề nghị và bản chốt, nhưng đặt ở hai vai trò khác nhau.** Nhờ vậy phiếu không làm mất nguồn 400000 và cũng không thay B = 350000 tại K1 bằng số nháp. Độ chênh 50000 chỉ là so sánh hai nhãn B, không giải thích thay chênh của tổng.
2. **Tách bảng phân nhóm khỏi phần giải thích bằng quan sát.** Phần đầu đọc B một lần trong tổng 600000; phần sau dùng B1 + B2 để giải thích cùng B. Cách trình bày này tránh cộng tổng với các thành phần và tránh cộng hai cách tính cùng tập 450000.
3. **Có ô ghi “được trích từ thẻ” và “đã tự đối chiếu đủ căn cứ”.** Hai ô có thể khác nhau khi đã thấy K2 nhưng thiếu B2. Phiếu vẫn giữ đúng số giáo viên ghi, đồng thời không nhận là đã kiểm chứng một tập quan sát chưa đầy đủ.

### 7.3. Điều kiện chấm phiếu và nhánh ngoại lệ

Các điều kiện dưới đây là tiêu chí chấm bài trên giấy. Mỗi dòng có dữ kiện, cách đọc và kết quả cần thấy; chúng không đặt ra thao tác cho một dịch vụ hay hệ thống.

| Dữ kiện đã phát | Khi đọc phiếu | Kết quả đạt |
|---|---|---|
| Có thẻ nháp B = 400000 và K1 chốt B = 350000 | So nguồn và vai trò | Giữ 400000 ở đề nghị, dùng 350000 trong tổng K1; không đổi nguồn |
| Có K1, B1, B2, C1 và lời xác nhận độc lập | So phân nhóm với quan sát | B được giải thích bằng 200000 + 150000 một lần; B + C + A = 600000 |
| Có bản sao B1 và LK2-CU | Kiểm tra những thẻ bị tính thêm | Bản sao không thêm điểm; 100000 của LK2 nằm ngoài mọi tổng LK7 |
| Có K0, K1, K2 và đủ tập quan sát | Đọc hai đoạn liên tiếp | Ghi −300000 rồi −450000; không bịa nguyên nhân của đoạn đầu |
| Biến thể thiếu B2 và chưa có K2, nhưng có K1, B1, C1 | Đánh giá giới hạn giải thích | Chỉ xác nhận phần quan sát đã biết là 300000; chưa chốt phần đối chiếu đầy đủ hay giá trị cuối |
| Biến thể có K2 = 150000 nhưng thiếu B2 | Phân biệt trích dẫn với tự đối chiếu | Ghi đúng giá trị K2 kèm “chưa đủ quan sát để tự giải thích đoạn K1 → K2” |

**Phiếu ở nhánh ngoại lệ:** Khi giáo viên chưa phát B2 và K2, thay đoạn kết luận về K2 bằng ghi chú thiếu căn cứ ở mục 6; giữ nguyên các dữ kiện K1, B1, C1 đã có. Không điền B2 = 150000 chỉ bằng phép trừ để làm như đã nhận thẻ. Nếu K2 được phát riêng trước B2, phiếu được trích 150000 từ K2 nhưng phần giải thích bằng quan sát vẫn để mở. Các biến thể là những bộ đầu vào riêng, không cộng chúng với bộ đầy đủ.

## Lỗi thường gặp và cách sửa

| Lỗi trên bài làm | Nguyên nhân và hệ quả trên phiếu | Cách sửa cụ thể |
|---|---|---|
| “B được chấp nhận 400000” | Nhầm đề nghị của người học với bản chốt giáo viên, làm B bị ghi cao hơn 50000 so với căn cứ K1 | Viết “B được đề nghị 400000; giáo viên chốt 350000 tại K1”; đặt hai số vào hai vai trò |
| “B tổng cộng 700000” | Cộng 350000 của nhãn B với chính B1 + B2 = 350000, khiến cùng nhóm bị tính hai lần | Viết “B = 350000, được giải thích bằng 200000 + 150000”; chỉ đưa 350000 một lần vào tổng nhóm |
| “Hai bản B1 cộng thành 400000” | Đếm bản hiển thị thay vì quan sát gốc, làm phần quan sát bị tăng thêm 200000 | Gắn bản sao với mã LK7-B1 rồi viết “Hai bản cùng một B1, chỉ có một quan sát 200000” |
| “C của LK7 là 200000 vì thêm LK2” | Trộn hai bộ thẻ độc lập, làm sai C và phạm vi tổng LK7 | Tách dòng LK2-CU khỏi bảng LK7; viết “C của LK7 là 100000; LK2-CU = 100000 giữ riêng” |
| “−300000 là vì B đổi từ 400000 xuống 350000” | Hai phép so sánh khác phạm vi và khác độ chênh, dẫn tới lời giải thích nguyên nhân không có căn cứ | Viết “K0 → K1 chênh −300000; chênh đề nghị B với bản chốt B là 50000”; ghi nguyên nhân đoạn đầu chưa được cung cấp |
| “Thiếu B2 nhưng vẫn xác nhận đủ −450000 vì biết đáp số” | Dùng đáp số thay cho quan sát còn thiếu, che mất giới hạn kiểm chứng của bài làm | Ghi mã B2 còn thiếu; nếu có K2 thì trích số K2 riêng và ghi rõ chưa đủ căn cứ giải thích đoạn sau |
| “Cứ số bằng nhau thì là bản sao” | Giá trị trùng nhau không xác định nguồn hay danh tính; loại nhầm thẻ độc lập sẽ làm thiếu điểm trong phép đọc | So mã bộ thẻ, mã quan sát và lời ghi giáo viên trước; chưa rõ quan hệ thì để mở, không tự cộng hoặc tự loại |

## Bài thực hành

Chỉ dùng bộ thẻ và các biến thể thiếu dữ kiện dưới đây. Không tự bổ sung sự kiện hay gán ý nghĩa ngoài lớp học cho nhãn A, B, C.

### Bài 1. Phân biệt nguồn và vai trò

Nêu nguồn và vai trò của từng số: B đề nghị 400000, B trên K1 là 350000, B1 là 200000, B2 là 150000. Cho biết số nào được đưa vào tổng phân nhóm tại K1 và vì sao không cộng cả bốn số.

### Bài 2. Đọc tổng mà không tính trùng

Bạn cùng nhóm viết: “B = 350000 + 200000 + 150000; C = 100000; A = 150000.” Hãy chỉ ra chỗ tính trùng và viết lại tổng K1. Nếu bạn ấy còn đưa thêm bản sao B1, lời giải cần sửa gì?

### Bài 3. Tách hai đoạn của LK7

Viết hai phép tính chênh liên tiếp của chuỗi 900000 → 600000 → 150000. Với đoạn sau, nêu từng mã quan sát cần có và giải thích vì sao chỉ thấy K2 chưa đồng nghĩa với tự đối chiếu đủ các quan sát.

### Bài 4. Thiếu bằng chứng

Trong một biến thể, trên bàn chỉ có K1, B1, C1 và LK2-CU; không có B2 hay K2. Viết ba câu: dữ liệu LK7 đã biết, kết luận còn thiếu căn cứ, thẻ cần giáo viên bổ sung. Không dùng LK2 để lấp phần thiếu.

### Bài 5. Thiết kế phiếu cho các cặp bằng số

Giáo viên phát bốn thẻ: A trên LK7-K1 = 150000, LK7-B2 = 150000 thuộc B, LK7-C1 = 100000 thuộc C và LK2-CU = 100000 thuộc bộ LK2 độc lập. Lập phiếu bốn dòng với các cột **thẻ / bộ và vai trò / điều được kết luận / điều không được suy ra**. Giải thích vì sao hai cặp bằng số này không cho phép tự gộp nhóm, thay thẻ hoặc nhận diện bản sao. Thêm một câu giới hạn: chỉ có bốn thẻ này thì đã đủ tự giải thích toàn bộ đoạn K1 → K2 chưa, và còn thiếu những căn cứ nào?

### Gợi ý tự đối chiếu sau khi làm

<details>
<summary>Mở gợi ý đối chiếu bài 1–5</summary>

1. B đề nghị 400000 đến từ thẻ nháp của người học. B = 350000 đến từ bản chốt giáo viên K1. B1 = 200000 và B2 = 150000 là hai quan sát độc lập giải thích cùng nhóm B. Khi cộng các nhóm tại K1, dùng B = 350000 một lần; giữ 400000 để kể đúng đề nghị ban đầu, không thêm các quan sát vào tổng nhóm một lần nữa.
2. Phần B đã cộng tổng với các phần của chính nó. Viết B = 200000 + 150000 = 350000, rồi K1 = 350000 + 100000 + 150000 = 600000. Bản sao B1 chỉ là một bản hiển thị thêm, không thêm điểm.
3. K0 → K1: 600000 − 900000 = −300000. K1 → K2: 150000 − 600000 = −450000. Để giải thích đoạn sau theo bộ thẻ, cần đủ B1, B2, C1 và xác nhận chúng độc lập, không chồng lấn. Thấy thẻ K2 chỉ cho phép trích giá trị được ghi; không thay thế việc kiểm tra tập quan sát.
4. Đã biết K1 = 600000, B1 = 200000, C1 = 100000; phần quan sát LK7 đã biết là 300000. Chưa xác nhận đầy đủ phần đối chiếu 450000 hoặc giá trị cuối 150000. Cần giáo viên bổ sung B2, đồng thời cung cấp K2 nếu cần kiểm tra ảnh chụp cuối; LK2-CU giữ riêng.
5. Phiếu có thể trình bày như bảng sau. Giữ từng dòng vì vai trò và bộ thẻ khác nhau; sự bằng nhau về số không chứng minh quan hệ đồng nhất.

   | Thẻ | Bộ và vai trò | Điều được kết luận | Điều không được suy ra |
   |---|---|---|---|
   | A trên K1 | LK7; nhóm trên bản chốt | A được ghi 150000 | Không đổi A thành quan sát B2 |
   | B2 | LK7; quan sát thuộc B | B2 được ghi 150000 | Không gộp với A thành một nhóm |
   | C1 | LK7; quan sát thuộc C | C1 được ghi 100000 | Không coi là thẻ LK2 |
   | LK2-CU | LK2; thẻ cũ riêng | LK2 có 100000 trên thẻ này | Không thay C1 hoặc thêm vào LK7 |

   Chỉ bốn thẻ này chưa đủ tự giải thích đoạn K1 → K2: còn thiếu B1, các giá trị tổng K1 và K2, cùng lời xác nhận đủ tập quan sát độc lập nếu chưa được phát. Việc bảng có dòng A của K1 không đồng nghĩa đã nhận đầy đủ bản chốt K1. Chỉ mã nhận diện và lời ghi nguồn mới cho biết quan hệ thẻ, không phải sự bằng nhau của số.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một số xuất hiện sớm hơn chưa chắc là số được dùng cho phân nhóm K1?
2. “Giáo viên ghi trên K2” khác “tôi đã tự đối chiếu đủ K1 → K2” ở điểm nào?
3. Đổi cách giải thích từ nhãn B sang B1 và B2 có làm xuất hiện thêm điểm trong LK7 không? Vì sao?
4. Nếu mất lời ghi B1 và B2 không chồng lấn, phép cộng vẫn ra 350000 có đủ xác nhận tập quan sát không?
5. Dấu âm trong chênh K1 − K0 cho biết điều gì, và không cho biết điều gì?
6. Vì sao tổng của ba ảnh chụp K0, K1, K2 không phải tổng phân nhóm của một mốc?

<details>
<summary>Mở đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Thứ tự xuất hiện chỉ mô tả trước sau. Nguồn và vai trò mới xác định căn cứ: đề nghị B = 400000 là thẻ nháp người học; B = 350000 mới là bản chốt giáo viên dùng tại K1.
2. Câu thứ nhất trích nội dung thẻ K2; câu thứ hai khẳng định đã kiểm tra tập quan sát và quan hệ của chúng. Có K2 mà thiếu B2 thì chỉ đủ cho câu thứ nhất, nên phải ghi giới hạn của việc tự giải thích.
3. Không. B1 và B2 là các phần giải thích cùng B = 350000 đã nằm trong K1; đổi cách trình bày không tạo thêm một nhóm hay tập điểm khác.
4. Chưa đủ. Kết quả số học khớp không chứng minh hai thẻ độc lập; cần lời xác nhận quan hệ để tránh cộng phần chồng lấn. Vẫn có thể trích B = 350000 từ K1 nếu có bản chốt đó.
5. Dấu âm cho biết giá trị mốc sau nhỏ hơn mốc trước, ở đây giảm 300000 điểm. Nó không cung cấp nguyên nhân của thay đổi, càng không cho phép gán cho chênh 50000 của nhãn B.
6. Ba ảnh chụp là ba trạng thái của cùng bộ thẻ ở các mốc khác nhau. Cộng chúng sẽ trộn các trạng thái thay vì đọc các nhóm A, B, C cùng K1.

</details>

## Checklist nghiệm thu phiếu lớp học

- [ ] Ghi rõ đơn vị là điểm lớp học không thể quy đổi; phiếu chỉ giải thích thẻ tĩnh, không hướng dẫn hành động ngoài lớp.
- [ ] Đặt B đề nghị 400000 vào thẻ nháp người học và B chốt 350000 vào thẻ giáo viên K1, không đổi nguồn.
- [ ] Dùng B = 350000 đúng một lần trong tổng nhóm; B1 + B2 chỉ giải thích cùng B, không được cộng thêm.
- [ ] Giữ C = 100000 riêng và A = 150000 trên K1; kiểm tra 350000 + 100000 + 150000 = 600000.
- [ ] Chỉ xác nhận phần đối chiếu 450000 khi đủ B1, B2, C1 và căn cứ chúng độc lập, không chồng lấn.
- [ ] Nhận diện bản sao bằng mã quan sát và lời ghi giáo viên; bản sao B1 không thêm 200000 điểm.
- [ ] Để LK2-CU = 100000 ở bộ LK2; không dùng để thay C1 hoặc cộng vào LK7.
- [ ] Ghi chuỗi 900000 → 600000 → 150000 theo mốc và chênh −300000 rồi −450000; không cộng ba ảnh chụp.
- [ ] Tách chênh 50000 của hai nhãn B khỏi chênh 300000 của tổng; ghi rõ chưa có nguyên nhân cho đoạn K0 → K1.
- [ ] Ở biến thể thiếu thẻ hoặc thiếu lời xác nhận quan hệ, nêu mã/căn cứ còn thiếu; phân biệt trích K2 với tự kiểm chứng, không tự tạo bằng chứng cho khớp số.

## Tổng kết / Ghi nhớ

Khi đọc sổ thẻ giáo viên, luôn gắn số với **nguồn, mốc và vai trò**. Trong LK7, B đề nghị 400000 khác B được giáo viên chấp nhận 350000; hai quan sát 200000 và 150000 chỉ giải thích B một lần. C = 100000 đứng riêng, A = 150000, tổng phân nhóm K1 = 600000. Chuỗi tĩnh là 900000 → 600000 → 150000 với chênh −300000 rồi −450000; chỉ tự giải thích đoạn sau khi đủ bằng chứng. Thẻ cũ LK2 = 100000 và bản sao quan sát không làm tăng bất kỳ tổng LK7 nào. Nếu thiếu dữ liệu, kết quả đúng là một kết luận có giới hạn, không phải một phép cộng được cố làm cho khớp.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để tra cứu cách mô tả nguồn, vai trò và giới hạn chất lượng của bộ dữ liệu thực hành. Liên hệ với phiếu thẻ là cách vận dụng sư phạm trong bài, không phải quy tắc xử lý bảo hiểm hay căn cứ xác lập quyền lợi. Không cần triển khai mô hình kỹ thuật của các tài liệu để làm bài trên giấy.

1. [W3C — PROV Model Primer](https://www.w3.org/TR/prov-primer/): Tra cứu mục 2.1–2.6 về thực thể, chủ thể, vai trò và nguồn gốc; hỗ trợ phân biệt thẻ nháp của người học với bản chốt giáo viên, thay vì chọn số chỉ vì xuất hiện trước.
2. [W3C — Data on the Web Best Practices](https://www.w3.org/TR/dwbp/): Tra cứu mục 8.4–8.6 về nguồn gốc, chất lượng và phiên bản dữ liệu; hỗ trợ ghi mốc K0–K2 và nêu rõ khi dữ kiện đối chiếu còn thiếu.
3. [W3C — Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/): Tra cứu phần giới thiệu và mục 4.7 về chú thích chất lượng; hỗ trợ ghi giới hạn “đã thấy giá trị trên thẻ” nhưng “chưa đủ căn cứ tự đối chiếu”, không đánh đồng khớp số với đủ bằng chứng.
