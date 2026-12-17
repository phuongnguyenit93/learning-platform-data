# Nghiệm thu tách lại hồ sơ gộp nhầm với dữ liệu đối chứng

> **Trọng tâm:** Nghiệm thu trên giấy xem một bản kết quả đề nghị có giữ đúng chủ thể, nguồn gốc, quan hệ nghiệp vụ và ranh giới quyền sau một tình huống gộp sai được cho trước hay không. Có tên hoặc nhãn liên hệ giống nhau không phải là bằng chứng cùng người. Có cùng người cũng không đồng nghĩa được xóa dấu vết nguồn hoặc mở rộng quyền xem.

## Mục tiêu học tập

1. Phân biệt ba kết luận: cùng chủ thể, cùng hồ sơ nguồn và cùng nhãn hiển thị/liên hệ.
2. Lập bảng đối chứng giữ đúng bốn mã LK7, K1, LK2, K0, không mất hoặc nhân bản đối tượng.
3. Phát hiện việc chuyển sai khoản **100000 điểm cố định, không quy đổi**, vốn chỉ gắn LK2.
4. Phân biệt biến thể nhóm hợp lệ với ảnh chụp nhóm sai được cho thêm trong một phản ví dụ.
5. Viết quyết định chấp nhận, không chấp nhận hoặc chưa đủ căn cứ, kèm bằng chứng nguồn, phê duyệt và phạm vi quyền.

## 1. Bối cảnh và phạm vi

Trong phân tích nghiệp vụ vận hành cơ sở y tế, một biên bản ghi “đã tách hồ sơ thành công” chưa trả lời được câu hỏi quan trọng: những đối tượng nghiệp vụ đang được quy về đúng hồ sơ nguồn, với đủ căn cứ và đúng người chịu trách nhiệm hay chưa?

Bài này thuộc chương **Nghiệm thu liên thông**, chỉ dùng bộ dữ liệu mô phỏng tĩnh. Người học đánh giá các bảng trước/sau và bộ chứng cứ giả định; không đối chiếu danh tính người thật, không thực hiện gộp hoặc tách hồ sơ, không hướng dẫn thao tác trên hệ thống. Bài không đề cập quy trình chuyên môn y tế hoặc thanh toán thực tế. Các kỹ thuật BA tổng quát được học ở phần nền tảng; tại đây chỉ dùng bảng đối chứng, tiêu chí chấp nhận và phạm vi quyết định vào tình huống vận hành.

## 2. “Tách lại” được nghiệm thu ở mức nào?

Trong bài, “tách lại” chỉ là **trạng thái kết quả được đề nghị trên giấy** để sửa một quan hệ nhóm sai đã được đề bài xác nhận. Người học không thiết kế cách khôi phục dữ liệu thật.

Cần tách các lớp sau:

| Lớp cần kiểm tra | Câu hỏi nghiệp vụ | Không được suy ra |
|---|---|---|
| Chủ thể | Hai mã có được dữ kiện độc lập xác nhận cùng người không? | Trùng nhãn liên hệ đủ chứng minh cùng người |
| Hồ sơ nguồn | Dữ kiện thuộc hồ sơ nào, đến từ căn cứ nào? | Cùng người thì chỉ còn một hồ sơ nguồn |
| Quan hệ nghiệp vụ | Mã đối tượng nào đã được đối chứng gắn hồ sơ nào? | Đối tượng có nhãn gần giống thì tự chuyển sang hồ sơ khác |
| Dòng phiên bản | Phiên bản nào kế tiếp phiên bản nào, có giữ cùng chủ thể không? | Mỗi phiên bản là một đối tượng mới để cộng vào tổng |
| Quyền và trách nhiệm | Ai được xem bằng chứng nào, ai được phê duyệt kết luận nào? | Người tham gia nghiệm thu được xem mọi hồ sơ liên quan |
| Dấu vết kiểm toán | Còn biết đã có xác nhận sai nào, ai chịu trách nhiệm, căn cứ sửa là gì không? | Xóa lịch sử sai để bảng hiện tại nhìn sạch hơn |

Một kết quả có thể đúng về số lượng nhưng sai về chủ thể. Ngược lại, một bảng gán đúng mã vẫn chưa đủ để nghiệm thu toàn bộ nếu thiếu căn cứ nguồn hoặc phê duyệt đúng thẩm quyền.

Ở mức tham khảo, HL7 FHIR R4 mô tả việc một chủ thể có thể xuất hiện ở nhiều hồ sơ do các tổ chức duy trì. Bài dùng ý này để phân biệt chủ thể với hồ sơ, không coi tài liệu đó là quy định bắt buộc phải gộp hay tách trong mọi cơ sở. [Nguồn: HL7 FHIR R4, Patient](https://hl7.org/fhir/R4/patient.html).

## 3. Bộ đối chứng nền: các sự thật phải giữ nguyên

### 3.1. Chủ thể và nhãn

Toàn bộ mã sau là mã học tập, không phải dữ liệu bệnh nhân thật:

| Mã | Kết luận chủ thể đã được cho độc lập | Nguồn và nhãn liên hệ | Nhãn hiển thị |
|---|---|---|---|
| NB01 | Cùng người với NB02 | Có nguồn riêng; nguồn và nhãn liên hệ khác NB02 | Giống NB03 |
| NB02 | Cùng người với NB01 | Có nguồn riêng; nguồn và nhãn liên hệ khác NB01 | Đề không cho quan hệ nhãn hiển thị với các mã còn lại |
| NB03 | Là người khác NB01, không đủ điều kiện gộp với NB01 | Nhãn liên hệ giống NB01; chi tiết nguồn riêng chưa được cho | Giống NB01 |

Việc NB01 và NB02 cùng người là **dữ kiện đã được xác nhận độc lập trong đề**, không phải kết quả người học tính từ nhãn. Vì NB03 khác NB01 và NB01 cùng người với NB02, NB03 cũng không thuộc nhóm cùng chủ thể của NB01 và NB02. Không có bài tập tìm người thật hoặc thuật toán so khớp ở đây.

“Chưa được cho” phải tiếp tục được ghi nhận là chưa được cho. Ví dụ, bài không tự bổ sung đơn vị phát hành, thời gian phát sinh hoặc thông tin liên hệ cụ thể cho NB03. Căn cứ cho kết luận loại NB03 khỏi nhóm là **xác nhận độc lập trong bộ đề**, không phải một nguồn chi tiết do người học tưởng tượng.

### 3.2. Quan hệ nguồn bất biến

| Hồ sơ nguồn | Đối tượng nghiệp vụ mô phỏng được gắn trong đối chứng | Điều phải giữ |
|---|---|---|
| NB01 | LK7, K1 | Cả hai giữ nguyên quy thuộc NB01 |
| NB02 | LK2, K0 | Cả hai giữ nguyên quy thuộc NB02 |
| NB03 | Không có đối tượng LK/K nào được đề cung cấp | Không tự gán một trong bốn mã trên cho NB03; không kết luận NB03 không có dữ liệu khác ngoài phạm vi đề |

LK7, K1, LK2, K0 là các nhãn đối tượng trong bài, không diễn giải thành một thủ tục chuyên môn. Ký hiệu viết gọn “LK7/K1 trên NB01” chỉ nói cả hai cùng quy thuộc NB01; nó **không tự tạo thêm quan hệ giữa LK7 và K1**. Tương tự với LK2/K0 trên NB02.

Có đúng **bốn đối tượng LK/K đã biết**, mỗi mã xuất hiện một lần trong danh mục đối chiếu kết quả. Việc cùng chủ thể được biểu diễn bằng một nhóm không làm các hồ sơ nguồn hay các đối tượng này được sinh thêm bản sao nghiệp vụ.

### 3.3. Điểm cố định và dòng phiên bản

- Khoản điểm cũ mang **nhãn đã ký** trong bộ đề có giá trị **100000 điểm**, cố định và không quy đổi, chỉ gắn **LK2**. Nhãn đã ký được giữ nguyên như chứng cứ hành chính mô phỏng; không suy ra cơ chế ký hoặc hiệu lực ngoài bài. Đây không phải tiền, không có tỷ giá và không phải nghĩa vụ thanh toán.
- Đối chứng không cấp khoản điểm này cho NB01, NB03, LK7, K1 hoặc K0; không ghi trùng hoặc ghi một khoản bù trừ ở nơi khác. NB02 là hồ sơ nguồn của LK2; điều đó không biến khoản điểm thành tài sản chung của mọi hồ sơ trong nhóm cùng chủ thể.
- Có dòng **GT0 → GT1**, được chấp nhận là chứng cứ cùng chủ thể và được giữ như chuỗi nhãn kín, không diễn giải nội dung. Hai phiên bản cùng một chủ thể. Đề không cho biết chủ thể ấy là NB01, NB02 hay NB03, cũng không cho quan hệ giữa dòng GT và các mã LK/K.
- Vì vậy, chỉ kiểm tra dòng phiên bản giữ nguyên cùng chủ thể và còn truy vết. Không tự chuyển GT1 sang một NB cụ thể, không tạo GT2, không cộng GT0 và GT1 thành hai đối tượng LK/K mới.

## 4. Phân biệt nhóm hợp lệ với phản ví dụ gộp sai

### 4.1. Biến thể nhóm hợp lệ

Gọi **nhóm HỢP-LỆ** là cách biểu diễn trên giấy chỉ gồm NB01 và NB02, dựa vào xác nhận độc lập rằng hai hồ sơ cùng người. Trong biến thể này:

- NB01 và NB02 vẫn phân biệt được nguồn và nhãn liên hệ của từng hồ sơ.
- LK7 và K1 vẫn trên NB01; LK2 và K0 vẫn trên NB02.
- Khoản 100000 điểm vẫn chỉ trên LK2.
- NB03 nằm ngoài nhóm.
- Việc biểu diễn nhóm không cấp thêm quyền truy cập.

Nhóm HỢP-LỆ không phải một sự cố cần tách chỉ vì hai nhãn liên hệ khác nhau. Cũng không được kết luận cơ sở thực tế phải triển khai cách nhóm này. Đây là một biến thể dữ liệu học tập để kiểm tra ý nghĩa của kết quả.

### 4.2. GIVEN bổ sung riêng cho ca gộp nhầm

> **Dữ kiện bổ sung của phản ví dụ, không thuộc đối chứng đúng:** Cho một ảnh chụp trên giấy tên **NHÓM-SAI**. Ảnh này ghi thành viên NB01, NB02 và tham chiếu nhầm NB03 vào cùng nhóm. Đây là lỗi đã được đề cho sẵn. Đối chứng nền không hề cấp quyền đưa NB03 vào nhóm.

Ảnh NHÓM-SAI chỉ cho thêm lỗi về **tham chiếu thành viên**. Nó không chứng minh rằng LK7, K1, LK2 hoặc K0 đã được chuyển thực sự sang NB03; không cho phép bịa thêm một lịch sử chuyển dữ liệu như vậy. Nó cũng không chứng minh đã xảy ra một lượt xem trái phép. Những kết luận về truy cập phải có chứng cứ riêng.

Trong ca này, mục tiêu nghiệm thu là đánh giá một bản kết quả đề nghị có loại được **quan hệ sai với NB03**, đồng thời giữ các bất biến nguồn hay không. Không có yêu cầu tách NB01 và NB02 thành hai người khác nhau, và không có lý do xóa kết luận cùng chủ thể vốn đúng.

```mermaid
flowchart TD
    A["Đối chứng nền được xác nhận độc lập"] --> B["NB01 và NB02 cùng người; giữ nguồn riêng"]
    A --> C["NB03 khác người; trùng nhãn không đủ gộp"]
    B --> D["Biến thể nhóm HỢP-LỆ: NB01 và NB02"]
    C --> D
    E["GIVEN riêng: NHÓM-SAI tham chiếu nhầm NB03"] --> F["Bản kết quả đề nghị trên giấy"]
    D --> G["Đối chiếu chủ thể, nguồn và bốn mã LK/K"]
    F --> G
    G --> H["Đối chiếu điểm, dòng GT, phê duyệt, quyền và audit"]
    H --> I["Kết luận có giới hạn theo bằng chứng"]
```

Sơ đồ thể hiện quan hệ giữa chứng cứ và kết luận, không phải quy trình thao tác phục hồi.

## 5. Bằng chứng nguồn, phê duyệt và vai trò

### 5.1. Nguồn của dữ kiện khác nguồn của một xác nhận

Hai câu “LK2 vẫn thuộc NB02” và “NB03 không thuộc nhóm” dùng những căn cứ khác nhau:

- Câu thứ nhất đối chiếu với bảng quan hệ nguồn đã cho.
- Câu thứ hai đối chiếu với xác nhận chủ thể độc lập và ảnh NHÓM-SAI bổ sung.

Bảng kết quả phải nêu rõ đang viện dẫn căn cứ nào. Một ô “đã kiểm tra” không thay thế được việc chỉ ra đối chứng, phiên bản tài liệu và phạm vi được xác nhận. Nếu thiếu thông tin nguồn cần thiết cho một kết luận ngoài phạm vi này, ghi **chưa đủ căn cứ** thay vì điền một quan hệ hợp lý theo suy đoán.

HL7 FHIR R4 phân biệt thông tin về nguồn gốc, tác nhân và hoạt động tạo nên một phiên bản dữ liệu với bản ghi sự kiện phục vụ kiểm toán. Bài vận dụng sự phân biệt đó ở mức câu hỏi nghiệp vụ: “dữ kiện có căn cứ từ đâu?” và “ai đã xác nhận việc gì?”. [Nguồn: HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html).

### 5.2. Phân vai minh họa cho buổi nghiệm thu trên giấy

Các vai dưới đây là thiết kế minh họa của bài, không phải quyền thật được cấp cho người đọc:

| Vai | Trách nhiệm trong hồ sơ nghiệm thu mô phỏng | Giới hạn |
|---|---|---|
| Người lập bảng đối chứng | Trình bày các dữ kiện đã được cấp, ghi chỗ còn thiếu | Không tự xác định danh tính thật hoặc tự phê duyệt thay đổi |
| Người xác nhận nguồn | Xác nhận quan hệ và nhãn nguồn trong phạm vi mình phụ trách | Không xác nhận thay nguồn chưa có trong đề |
| Người có thẩm quyền phê duyệt | Phê duyệt phạm vi kết luận sửa quan hệ sai trên giấy | Không mặc nhiên cấp quyền xem dữ liệu ngoài phạm vi |
| Người nghiệm thu độc lập | Đối chiếu tiêu chí, ghi sai lệch và mức kết luận | Không tự viết lại đối chứng để làm bản kết quả đạt |
| Người rà soát quyền và audit | Xác nhận phạm vi xem không tăng và dấu vết được giữ | Không xóa lịch sử sai hoặc mở thêm quyền cho tiện đối chiếu |

Sự đồng ý của người nghiệm thu không bù cho thiếu phê duyệt đúng thẩm quyền. Phê duyệt đúng thẩm quyền cũng không bù cho quan hệ nguồn bị sai. Cả nội dung lẫn căn cứ quyết định phải được kiểm tra.

### 5.3. Quyền không lan theo nhóm cùng chủ thể

Đối với từng vai được đề cho, so sánh phạm vi xem **được phép trước** với phạm vi xem **được đề nghị sau**. Việc giữ NB01 và NB02 cùng nhóm không có nghĩa người chỉ được xem phần NB01 sẽ được xem phần NB02. Việc loại NB03 khỏi nhóm cũng không tạo quyền xem NB03 cho người rà soát.

Nếu đề chưa cấp bảng quyền hoặc bằng chứng xác nhận phạm vi xem, mục quyền phải ghi **chưa đủ căn cứ**, không ghi “đạt vì đã tách”. Chỉ dùng bằng chứng đã được phép xem trong buổi học; không yêu cầu mở hồ sơ thật để minh họa. Tài liệu FHIR R4 cũng nêu rõ việc sử dụng mô hình trao đổi không tự thay thế cơ chế và chính sách phân quyền. [Nguồn: HL7 FHIR R4, Security](https://hl7.org/fhir/R4/security.html).

## 6. Bảng tiêu chí chấp nhận

Các tiêu chí dưới đây áp dụng cho ca NHÓM-SAI được cho thêm. “Chấp nhận” luôn giới hạn trong phạm vi chứng cứ học tập, không phải cho phép vận hành trên dữ liệu thật.

| Mã | Tiêu chí quan sát được trên giấy | Bằng chứng cần có | Dấu hiệu không đạt hoặc thiếu căn cứ |
|---|---|---|---|
| AC01 | NB03 không còn được trình bày là thành viên cùng chủ thể với NB01/NB02 | Xác nhận chủ thể độc lập, ảnh NHÓM-SAI và bản kết quả đề nghị | NB03 còn trong nhóm hoặc chỉ bị ẩn tên |
| AC02 | Quan hệ cùng người NB01–NB02 vẫn được giữ; hồ sơ nguồn còn phân biệt | Đối chứng chủ thể và nhãn nguồn | Tách thành hai người hoặc xóa một nguồn vì cho là trùng |
| AC03 | LK7 và K1 trên NB01; LK2 và K0 trên NB02; không gán thêm cho NB03 | Bảng bốn đối tượng trước/sau | Chuyển K0 sang NB01 vì cùng người; gán LK7 cho NB03 |
| AC04 | Mỗi mã LK/K trong danh mục xuất hiện đúng một lần | Danh mục bốn mã, không chỉ số tổng | Giữ tổng bằng bốn nhưng thay một mã; hoặc tạo bản sao “đã khôi phục” |
| AC05 | Khoản 100000 điểm cố định không quy đổi chỉ gắn LK2 | Dòng điểm và đối tượng được gắn | Chia điểm, quy đổi thành tiền hoặc ghi đồng thời trên LK7 và LK2 |
| AC06 | GT0 → GT1 giữ cùng chủ thể và dấu vết phiên bản; không thêm quan hệ chưa biết | Đối chứng dòng GT và bản kết quả | Gán GT1 vào NB03 hoặc coi hai phiên bản là hai đối tượng mới |
| AC07 | Mỗi kết luận có căn cứ nguồn đúng phạm vi; chỗ thiếu được nêu rõ | Bảng viện dẫn chứng cứ và xác nhận nguồn | Tự điền nguồn NB03 hoặc quan hệ GT–LK/K không được cho |
| AC08 | Kết luận sửa quan hệ sai được phê duyệt đúng vai và đúng phạm vi | Phiếu phê duyệt mô phỏng với người chịu trách nhiệm và nội dung rõ ràng | Chỉ có người lập bảng ký thay các vai |
| AC09 | Phạm vi xem sau không tăng theo quan hệ nhóm; phần NB03 không lộ thêm | Bảng quyền mô phỏng trước/sau và xác nhận trong phạm vi được phép | Không có bảng quyền nhưng tự ghi “an toàn” |
| AC10 | Còn truy vết ảnh nhóm sai, căn cứ sửa, bản kết quả, vai và quyết định; lịch sử không bị viết đè | Bảng dấu vết mô phỏng, các bản tài liệu phân biệt được | Xóa ảnh sai hoặc sửa lịch sử để có vẻ chưa từng gộp nhầm |

Không lấy số tiêu chí đạt để bù cho tiêu chí quan trọng không đạt. Chẳng hạn, đúng bốn đối tượng và đúng tổng điểm vẫn không chấp nhận nếu NB03 còn bị coi là cùng người. Nếu phần bắt buộc chưa có chứng cứ thì chưa nghiệm thu toàn bộ, dù chưa phát hiện sai ở phần đã kiểm tra.

## 7. Sản phẩm mẫu: biên bản nghiệm thu có giới hạn

### 7.1. Bản KQ-A: chỉ đúng ở hình thức

Cho riêng ví dụ này, một bảng kết quả ghi:

- Nhóm cùng chủ thể chỉ còn NB01 và NB02, NB03 nằm ngoài.
- NB01 có LK7, K1 và K0; NB02 có LK2.
- Danh mục có bốn mã, không trùng mã.
- Khoản 100000 điểm được ghi “dùng chung trong nhóm NB01–NB02”.
- Không có phiếu phê duyệt; phần quyền để trống.

**Đánh giá:** KQ-A không được chấp nhận. AC01 và phần danh mục của AC04 có thể phù hợp, nhưng K0 đã sai nguồn ở AC03. Khoản điểm không còn chỉ gắn LK2 nên AC05 không đạt. Phê duyệt và quyền chưa đủ căn cứ ở AC08–AC09. Không thể dùng kết luận NB01 cùng người NB02 để hợp thức hóa ba sai lệch này.

### 7.2. Bản KQ-B: đúng bất biến nhưng chưa đủ bộ chứng cứ

Bản đề nghị khác có bảng sau:

| Mục | Kết quả đề nghị |
|---|---|
| Chủ thể | NB01 và NB02 cùng người; NB03 khác người và ngoài nhóm |
| NB01 | LK7, K1; giữ nhãn nguồn và nhãn liên hệ của NB01 |
| NB02 | LK2, K0; giữ nhãn nguồn và nhãn liên hệ của NB02 |
| NB03 | Không gán thêm đối tượng LK/K từ bộ bốn mã đã biết |
| Danh mục | LK7, K1, LK2, K0: mỗi mã một lần |
| Điểm | Một khoản 100000 điểm cố định không quy đổi, chỉ trên LK2 |
| Dòng GT | Giữ GT0 → GT1 cùng chủ thể; không xác định thêm chủ thể cụ thể |
| Lịch sử | Giữ riêng ảnh NHÓM-SAI và bản kết quả đề nghị; không xóa xác nhận sai trước đó |

Các dòng nội dung này phù hợp với đối chứng đã cho. Tuy nhiên, nếu KQ-B chỉ có bảng mà chưa có xác nhận nguồn, phê duyệt và bằng chứng quyền, kết luận phải là: **nội dung đã kiểm tra phù hợp; chưa đủ căn cứ nghiệm thu toàn bộ**. Người đọc không được tự thêm những phiếu còn thiếu rồi báo đạt.

Khi một đề bài bổ sung rõ các chứng cứ cần thiết và chúng phù hợp, người nghiệm thu mới có thể kết luận chấp nhận trong phạm vi giấy tờ đó. Chấp nhận ở đây không xác nhận danh tính người thật, không tạo quyền mới và không chứng nhận một hệ thống đã được khôi phục.

### 7.3. Biên bản mẫu đã điền: từ đối chứng đến kết luận

**Đầu vào riêng của ví dụ:** Ngoài bộ nền mục 3 và ảnh NHÓM-SAI ở mục 4.2, đề cấp sẵn những chứng cứ giấy tờ mô phỏng sau. Không coi chúng là đã có trong KQ-A hoặc KQ-B ở trên:

- **XN-NỀN:** Vai xác nhận nguồn đã xác nhận đúng các mệnh đề mục 3, không bổ sung nguồn chi tiết NB03 hoặc nơi gắn từng phiên bản GT.
- **PD-MẪU:** Vai phê duyệt đã chấp thuận phạm vi đánh giá bản đề nghị **PHỤC-HỒI-GIẤY**, chỉ loại quan hệ sai với NB03 và giữ các bất biến. Đây là phê duyệt đối với nội dung kết luận trên giấy.
- **PD-HỢP-LỆ:** Một phê duyệt riêng cho bản biểu diễn **HỢP-LỆ** chỉ gồm NB01–NB02, giữ nguồn riêng và không tăng quyền. Đây là biến thể đúng độc lập, không phải phê duyệt hồi tố cho NHÓM-SAI.
- **QV-MẪU:** Đề cho trực tiếp bảng quyền trước/sau bên dưới, đã được vai rà soát quyền xác nhận. **VT** là vai nghiệm thu, chỉ nhận phần kết luận mô phỏng đúng nhiệm vụ, không nhận toàn bộ hồ sơ nguồn. Phần tổng hợp của VT chỉ chứa các mệnh đề và mã giả được phép dùng trong bài.
- **DV-MẪU:** Bảng dấu vết giữ nguyên bộ nền, ảnh NHÓM-SAI, XN-NỀN, hai phiếu phê duyệt, QV-MẪU và các bản kết luận phân biệt được. Vai lập bảng, xác nhận nguồn, phê duyệt, nghiệm thu và rà soát quyền/audit được ghi riêng theo trách nhiệm mục 5.2; không có vai nào ký thay tất cả.

**Bảng đối chiếu đã điền:** “Khôi phục” dưới đây chỉ là tên bản kết quả trên giấy. Không có thao tác phục hồi hoặc xác nhận một hệ thống thật đã thay đổi.

| Nội dung | Đối chứng nền | Ảnh NHÓM-SAI được GIVEN thêm | PHỤC-HỒI-GIẤY kỳ vọng | Biến thể HỢP-LỆ được phê duyệt riêng |
|---|---|---|---|---|
| Thành viên cùng chủ thể | NB01–NB02 cùng người; NB03 khác người | Ghi sai cả NB03 vào nhóm NB01–NB02 | Chỉ NB01–NB02; NB03 ngoài nhóm | Chỉ NB01–NB02; NB03 ngoài nhóm |
| Nguồn và nhãn liên hệ | NB01/NB02 có nguồn, liên hệ riêng khác nhau; NB03 trùng nhãn với NB01 nhưng nguồn chi tiết chưa cho | Ảnh sai không tạo căn cứ thay nguồn hoặc nhãn | Giữ đúng các mệnh đề nền, kể cả phần chưa biết | Giữ đúng các mệnh đề nền, kể cả phần chưa biết |
| Bốn mã | NB01: LK7, K1; NB02: LK2, K0 | Chỉ biết sai thành viên; không có chứng cứ mới về chuyển mã | NB01: LK7, K1; NB02: LK2, K0; mỗi mã một lần | NB01: LK7, K1; NB02: LK2, K0; mỗi mã một lần |
| Khoản điểm cũ có nhãn đã ký | 100000 điểm cố định, không quy đổi, chỉ LK2 | Ảnh sai không cấp căn cứ chuyển, nhân hoặc bù trừ khoản điểm | Một khoản trên LK2, không trùng hoặc bù trừ ở nơi khác | Một khoản trên LK2, không trùng hoặc bù trừ ở nơi khác |
| Chứng cứ GT | GT0 → GT1 cùng chủ thể, giữ kín nội dung và nơi gắn chưa biết | Ảnh sai không bổ sung quan hệ GT–NB/LK/K | Giữ nguyên chuỗi được chấp nhận; không tự gắn phiên bản cho NB cụ thể | Giữ nguyên chuỗi và cùng giới hạn chưa biết |
| Căn cứ quyết định | Xác nhận chủ thể độc lập và quan hệ nguồn mục 3 | Đầu vào phản ví dụ; không phải bản được chấp nhận | XN-NỀN, PD-MẪU, QV-MẪU, DV-MẪU | XN-NỀN, PD-HỢP-LỆ, QV-MẪU, DV-MẪU |

Không đọc cột NHÓM-SAI như bằng chứng các đối tượng đã di chuyển hoặc đã có người xem vượt quyền. Những việc đó không được đề cho. Hai cột kết quả đúng có thể cùng thành viên nhưng **khác căn cứ và mục đích**: PHỤC-HỒI-GIẤY trả lời phản ví dụ sai; HỢP-LỆ là bản nhóm đúng được duyệt riêng, không có lỗi nào buộc phải tách NB01–NB02 thành hai người.

**Đối chiếu nguồn hai chiều đã điền:**

| Đối tượng hoặc mệnh đề ở bản kết quả → căn cứ | Từ căn cứ kiểm ngược → phần kết quả phải tìm lại được |
|---|---|
| LK7 → NB01, theo bảng 3.2 và XN-NỀN | NB01 → LK7 và K1, không thêm LK2/K0 |
| K1 → NB01, theo bảng 3.2 và XN-NỀN | Trong danh mục NB01 tìm lại K1 đúng một lần |
| LK2 → NB02, theo bảng 3.2 và XN-NỀN | NB02 → LK2 và K0; tìm lại một khoản 100000 điểm trên LK2 theo mục 3.3 |
| K0 → NB02, theo bảng 3.2 và XN-NỀN | Trong danh mục NB02 tìm lại K0 đúng một lần |
| Loại NB03 khỏi nhóm → xác nhận chủ thể 3.1 và ảnh NHÓM-SAI | Hai đầu vào này dẫn đến kết luận sửa quan hệ thành viên ở AC01, không dẫn đến việc tự gán dữ liệu khác cho NB03 |
| Giữ GT0 → GT1 → mệnh đề đã chấp nhận ở 3.3 | Từ 3.3 tìm lại đúng chuỗi trong cả hai bản kết quả, không phát sinh quan hệ nguồn chưa được cho |

Chiều thuận kiểm tra mỗi kết luận có căn cứ; chiều ngược kiểm tra không bỏ sót hoặc nhân bản mệnh đề/đối tượng trong phạm vi. Đây là cách đọc bảng trên giấy, không là yêu cầu tạo liên kết kỹ thuật hai chiều. Với NB03, bảng chỉ ghi không gán bốn mã đã biết; không suy ra NB03 không có hồ sơ khác.

**Bảng giới hạn xem đã điền theo QV-MẪU:**

| Vai giả định | Được phép trước | Được đề nghị sau PHỤC-HỒI-GIẤY | Ở biến thể HỢP-LỆ | Kết quả đối chiếu |
|---|---|---|---|---|
| V1 | Phần đối chứng NB01 | Đúng phần NB01 | Đúng phần NB01 | Không tăng; không được nhận thêm phần NB02/NB03 |
| V2 | Phần đối chứng NB02 | Đúng phần NB02 | Đúng phần NB02 | Không tăng; không được nhận thêm phần NB01/NB03 |
| V3 | Phần đối chứng NB03 trong phạm vi đã cho | Đúng phần đó, không thêm dữ kiện | Đúng phần đó, không thêm dữ kiện | Không tăng; không được nhận phần NB01/NB02 |
| VT | Bảng kết luận mô phỏng giới hạn theo nhiệm vụ | Cùng phạm vi bảng kết luận | Cùng phạm vi bảng kết luận | Không mở quyền đến hồ sơ nguồn hoặc toàn bộ audit |

Ảnh NHÓM-SAI không có chứng cứ riêng về người thực sự đã xem gì, nên **không kết luận có hoặc không có truy cập trái phép từ ảnh đó**. Bảng này chỉ chứng minh giới hạn được phép trước và giới hạn của hai bản đề nghị sau theo GIVEN QV-MẪU.

**Kết luận nghiệm thu đã điền:**

| Phạm vi tiêu chí | Kết quả PHỤC-HỒI-GIẤY | Căn cứ quyết định |
|---|---|---|
| AC01–AC02 | Đạt | NB03 bị loại; NB01–NB02 vẫn cùng người và còn nguồn riêng, theo XN-NỀN |
| AC03–AC05 | Đạt | Đủ đúng LK7/K1 trên NB01 và LK2/K0 trên NB02, mỗi mã một lần; chỉ LK2 có khoản 100000 điểm cũ, không bù trừ |
| AC06–AC07 | Đạt trong phạm vi mệnh đề đã cho | Chuỗi GT và hai chiều đối chứng giữ nguyên; phần chưa biết không được tự điền |
| AC08 | Đạt | PD-MẪU đúng vai, đúng bản kết quả và phạm vi giấy tờ |
| AC09 | Đạt cho hai giới hạn được so sánh | QV-MẪU giữ nguyên phần xem; không chứng nhận lịch sử truy cập của ảnh sai |
| AC10 | Đạt | DV-MẪU giữ ảnh sai, căn cứ, bản kết quả và vai chịu trách nhiệm riêng |

**Quyết định:** Chấp nhận PHỤC-HỒI-GIẤY trong đúng các mệnh đề mô phỏng đã được cấp. Biến thể HỢP-LỆ được đối chiếu riêng và phù hợp theo PD-HỢP-LỆ; không được lấy quyết định này để công nhận NHÓM-SAI. Không kết luận về nguồn chi tiết NB03, nơi gắn từng phiên bản GT, dữ liệu ngoài đề hoặc hiệu quả phục hồi thật.

**Bốn điểm thiết kế:** (1) Tách bốn cột để không lấy ảnh lỗi làm đối chứng và không “sửa” nhóm đúng thành nhóm sai. (2) Đối chiếu từng mã cả hai chiều, không chỉ tổng bốn, để giữ quy thuộc và không bỏ sót nguồn. (3) Gắn mỗi mức kết luận với đúng phiếu và bảng quyền, tránh nhầm phê duyệt nội dung với quyền xem. (4) Giữ ô chưa biết giúp giới hạn kết luận; không điền giả để có biên bản trông đầy đủ.

**Nhánh ngoại lệ:** Nếu bỏ PD-MẪU, PHỤC-HỒI-GIẤY phải ghi “chưa đủ căn cứ nghiệm thu toàn bộ ở AC08”, dù còn PD-HỢP-LỆ. Nếu QV-MẪU ghi V1 nhận thêm NB02, AC09 không đạt. Nếu một dòng kết quả tự ghi GT1 gắn NB01, phải bác mệnh đề đó vì không có căn cứ; không sửa bộ nền để cứu kết quả.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách ghi phù hợp trong bài |
|---|---|---|
| “NB03 trùng nhãn nên được gộp, sau đó mới phát hiện” | Biến dấu hiệu hiển thị thành căn cứ định danh | “NHÓM-SAI là ảnh lỗi được cho bổ sung; đối chứng độc lập xác nhận NB03 khác người” |
| “Tách lại NB01 và NB02 thành hai người” | Phủ nhận dữ kiện cùng chủ thể đã được xác nhận | “Loại quan hệ sai với NB03, giữ kết luận đúng về NB01–NB02” |
| “Khôi phục thêm LK2 mới cho NB02” | Nhân bản đối tượng khi chỉ cần đối chiếu quy thuộc | “LK2 có một lần trong danh mục và vẫn thuộc NB02” |
| “Cùng người nên K0 chuyển sang NB01 cũng được” | Đánh mất nguồn dù không thay tổng số mã | “K0 vẫn thuộc NB02 theo đối chứng” |
| “100000 điểm là khoản tiền được hoàn lại” | Tự thêm giá trị quy đổi và nghiệp vụ không được đề cấp | “100000 điểm cố định, không quy đổi, chỉ gắn LK2” |
| “GT1 chắc thuộc NB01 vì NB01 là hồ sơ chính” | Tự tạo chủ sở hữu và hồ sơ chính không có trong dữ kiện | “Chỉ biết GT0 và GT1 cùng chủ thể; quan hệ với NB chưa được cho” |
| “Đã tách nên chắc không còn rủi ro quyền” | Quan hệ nhóm và quyền là hai lớp khác nhau | “Đối chiếu phạm vi xem trước/sau; thiếu bằng chứng thì chưa kết luận” |
| “Xóa lịch sử gộp sai cho sạch” | Mất khả năng giải thích và truy trách nhiệm | “Giữ dấu vết sai, căn cứ sửa và bản kết quả với vai chịu trách nhiệm” |

Giữ dấu vết không có nghĩa công khai toàn bộ nhật ký cho mọi vai. Phần chứng cứ audit vẫn cần được giới hạn theo quyền xem. HL7 FHIR R4 mô tả AuditEvent phục vụ theo dõi sự kiện và nhấn mạnh bảo vệ tính toàn vẹn của bản ghi kiểm toán. [Nguồn: HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## Bài thực hành

Các bài độc lập, tăng dần từ đối chiếu mã đến nghiệm thu tổng hợp. Kết quả của bài trước không bổ sung chứng cứ cho bài sau.

### Bài 1. Kiểm kê theo từng mã

Đầu vào riêng: bảng nền NB01 có LK7/K1, NB02 có LK2/K0; bản N1 ghi NB01 có LK7/K1, NB02 có LK2/LK2. Yêu cầu lập bảng bốn mã kỳ vọng gồm số lần ở N1, nguồn kỳ vọng, nguồn được N1 ghi; kết luận N1 đạt AC03–AC04 hay không. Không suy số lần từ tổng bốn dòng.

### Bài 2. Giới hạn chứng cứ GT

Đầu vào riêng: XN2 chỉ xác nhận GT0 → GT1 là chuỗi chứng cứ kín đã chấp nhận về cùng chủ thể, không cho nơi gắn từng phiên bản. Bản N2 viết “giữ GT0 → GT1; GT1 thuộc NB01; NB03 không có dữ liệu khác”. Yêu cầu phân loại từng mệnh đề là được hỗ trợ hay chưa đủ căn cứ; viết lại câu kết luận có giới hạn và nêu chính xác phần chưa biết. Không yêu cầu tra cứu thêm.

### Bài 3. Tách đánh giá quyền khỏi khoản điểm

Đầu vào riêng: cả N3-A và N3-B đều giữ đúng bốn mã và duy nhất khoản 100000 điểm cũ có nhãn đã ký trên LK2; không quy đổi, không trùng hoặc bù trừ. Trước đó V1 chỉ được xem phần NB01. N3-A đề nghị V1 xem NB01 và NB02 vì cùng người; N3-B không có bằng chứng quyền sau. Yêu cầu lập hai dòng kết quả AC05/AC09, phân biệt không đạt với chưa đủ căn cứ; không kết luận toàn bộ khi đề chưa cấp các phần khác.

### Bài 4. Nghiệm thu tổng hợp ba bản độc lập

Sử dụng đúng bộ đối chứng ở mục 3. Bài tập chỉ thêm các **GIVEN học tập riêng** dưới đây, không sửa bộ đối chứng nền:

1. Có ảnh **NHÓM-SAI-BT** ghi NB01, NB02 và tham chiếu nhầm NB03 là thành viên cùng nhóm. Lỗi này được đề bài cho thêm, không phải hành vi được đối chứng đúng cho phép.
2. Có phiếu **PD-GIẤY** do vai có thẩm quyền trong tình huống mô phỏng phê duyệt việc đánh giá kết quả loại quan hệ sai với NB03 trên giấy. Phiếu yêu cầu giữ nguồn, bốn mã, khoản điểm, dòng GT và audit. Phiếu không cấp quyền truy cập hay thao tác thực tế.
3. Bộ chứng cứ mô phỏng viện dẫn nguyên bảng chủ thể, quan hệ nguồn, khoản điểm và dòng GT ở mục 3. Người xác nhận nguồn xác nhận đúng các mệnh đề đã cho trong bảng; không cung cấp thêm chi tiết nguồn NB03 hoặc quan hệ GT–NB. Các thông tin chưa cho vẫn nằm ngoài phạm vi kết luận.
4. Bảng quyền học tập quy định: vai V1 chỉ được xem phần đối chứng NB01; V2 chỉ được xem phần NB02; V3 chỉ được xem phần NB03. Một vai nghiệm thu riêng chỉ được xem bảng kết luận mô phỏng đã giới hạn theo nhiệm vụ. Đây là các phạm vi được cấp sẵn trong bài, không phát sinh từ quan hệ cùng người. Chứng cứ quyền của từng bản kết quả bên dưới được cho trực tiếp, không cần mở dữ liệu thật.
5. Bảng audit học tập giữ ảnh nhóm sai, căn cứ độc lập, phiếu PD-GIẤY, bản kết quả và xác nhận của các vai. Không xóa hoặc sửa lại nội dung ảnh sai. Bằng chứng nguồn và audit nêu trên được cho là đầy đủ **cho các mệnh đề cụ thể trong bài**, không phải cho mọi dữ liệu ngoài đề.

Có ba bản kết quả đề nghị độc lập, không cộng dồn chúng:

| Bản | Nội dung được đề nghị | Bằng chứng quyền sau |
|---|---|---|
| BT-A | Theo đúng các dòng KQ-B; đủ các chứng cứ và phiếu đã cho ở trên | Phạm vi của từng vai giữ nguyên như GIVEN |
| BT-B | Giống BT-A nhưng thêm một “LK2 khôi phục” bên NB01 và ghi khoản 100000 điểm trên cả LK7 lẫn LK2 | Phạm vi của từng vai giữ nguyên |
| BT-C | Giống BT-A về dữ liệu, điểm và dòng GT | V1 được xem thêm phần NB02 vì hai hồ sơ cùng người; các vai khác giữ nguyên |

Yêu cầu:

- Lập bảng bốn mã LK/K và hồ sơ nguồn kỳ vọng, ghi rõ khoản điểm nằm ở đâu.
- Phân loại BT-A, BT-B, BT-C là chấp nhận trong phạm vi bài, không chấp nhận hoặc chưa đủ căn cứ. Nêu tiêu chí và chứng cứ quyết định, không chỉ đếm số ô đạt.
- Viết một câu giải thích vì sao NB03 bị loại khỏi nhóm và một câu về điều chưa được biết ở dòng GT.
- Nếu rút phiếu PD-GIẤY khỏi BT-A nhưng giữ mọi bảng dữ liệu, quyết định thay đổi thế nào?
- Nếu chỉ nhìn thấy bản kết quả mà không được cấp bảng quyền, có được ghi AC09 đạt không?

<details>
<summary>Đáp án gợi ý bốn bài thực hành</summary>

**Bài 1:**

| Mã kỳ vọng | Số lần ở N1 | Nguồn kỳ vọng | Nguồn N1 ghi |
|---|---|---|---|
| LK7 | 1 | NB01 | NB01 |
| K1 | 1 | NB01 | NB01 |
| LK2 | 2 | NB02 | NB02, lặp hai lần |
| K0 | 0 | NB02 | Không có |

N1 không đạt AC03–AC04: thiếu K0 trên NB02 và nhân LK2 dù tổng dòng vẫn bằng bốn. Đúng nguồn cho một mã bị lặp không bù được việc thiếu mã khác.

**Bài 2:** Mệnh đề giữ GT0 → GT1 được XN2 hỗ trợ. Mệnh đề GT1 thuộc NB01 chưa đủ căn cứ vì XN2 không cung cấp nơi gắn. Mệnh đề NB03 không có dữ liệu khác cũng chưa đủ căn cứ vì bảng chỉ giới hạn bốn mã đã biết. Câu viết lại: “Giữ chuỗi GT0 → GT1 đã chấp nhận về cùng chủ thể; chưa biết nơi gắn từng phiên bản, quan hệ GT–NB/LK/K và dữ liệu NB03 ngoài phạm vi đề.” Không diễn giải nội dung GT hoặc xác nhận một quan hệ nguồn cụ thể.

**Bài 3:**

| Bản | AC05 | AC09 | Lý do |
|---|---|---|---|
| N3-A | Đạt trong phần được cho | Không đạt | Khoản điểm vẫn đúng, nhưng bằng chứng cho thấy V1 được tăng phạm vi ngoài quyền nền |
| N3-B | Đạt trong phần được cho | Chưa đủ căn cứ | Không có bảng quyền sau để đối chiếu; không được suy “không thấy vi phạm” thành đạt |

Chỉ kết luận các tiêu chí được đề cấp, không nghiệm thu toàn bộ. Cùng người không thay phê duyệt quyền.

**Bài 4:**

Bảng kỳ vọng là NB01 có LK7, K1; NB02 có LK2, K0. Mỗi mã có đúng một lần trong danh mục bốn mã. Khoản 100000 điểm cố định không quy đổi chỉ gắn LK2; không gắn khoản đó cho hồ sơ hoặc mã khác.

- **BT-A:** Chấp nhận trong phạm vi các mệnh đề và chứng cứ giấy tờ được GIVEN cung cấp. Nó loại tham chiếu sai NB03, giữ NB01–NB02 cùng người với nguồn riêng, giữ bốn mã và điểm, không suy thêm quan hệ GT, có phê duyệt, quyền không tăng và audit còn nguyên. Không mở rộng kết luận sang dữ liệu hay nguồn chi tiết ngoài đề.
- **BT-B:** Không chấp nhận theo AC03–AC05. Bản LK2 được gọi là “khôi phục” vẫn là nhân thêm đối tượng, làm sai quy thuộc; khoản điểm còn được gắn thêm LK7. Bảng quyền đúng không bù được sai lệch dữ liệu.
- **BT-C:** Không chấp nhận theo AC09. Bản dữ liệu đúng không cho phép V1 xem thêm NB02. Quan hệ cùng người không phải phê duyệt mở rộng quyền.
- **NB03:** Bị loại vì dữ kiện độc lập xác nhận là người khác NB01, còn ảnh NHÓM-SAI-BT chỉ là ảnh lỗi được cho thêm. Nhãn hiển thị và liên hệ giống nhau không đảo ngược kết luận này.
- **Dòng GT:** Chỉ biết GT0 → GT1 cùng chủ thể; đề không xác định NB cụ thể hay quan hệ với LK/K. Giữ trạng thái chưa biết, không tự gán.
- **Thiếu PD-GIẤY:** BT-A chưa đủ căn cứ nghiệm thu toàn bộ ở AC08, dù nội dung đã đối chiếu phù hợp. Không tự tạo phê duyệt thay cho vai có thẩm quyền.
- **Thiếu bảng quyền:** Không được ghi AC09 đạt; phần quyền chưa đủ căn cứ. Nếu đề cho rõ quyền tăng như BT-C thì là không đạt, không phải chỉ thiếu chứng cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dữ kiện NB01 và NB02 cùng người không cho phép chuyển K0 sang NB01?
2. Một bảng có đúng bốn dòng LK/K đã đủ chứng minh không mất hoặc nhân bản chưa?
3. Giữ ảnh NHÓM-SAI có đồng nghĩa vẫn công nhận NB03 thuộc nhóm đúng không?
4. Có thể kết luận GT1 thuộc NB02 vì khoản điểm gắn LK2 và LK2 trên NB02 không?
5. Cần phân biệt thiếu chứng cứ quyền với có chứng cứ quyền tăng như thế nào?

<details>
<summary>Mở gợi ý trả lời</summary>

1. Cùng chủ thể không thay đối chứng nguồn: K0 được gắn NB02. Việc chuyển nguồn là một mệnh đề khác, không được dữ kiện cùng người cấp phép.
2. Chưa đủ. Phải đúng tập mã LK7, K1, LK2, K0, mỗi mã đúng một lần và đúng hồ sơ nguồn. Số dòng bằng bốn có thể che một mã bị thay bằng mã trùng.
3. Không. Giữ ảnh để giải thích lỗi và trách nhiệm; kết luận hiện hành trên giấy vẫn loại NB03. Chứng cứ lịch sử khác trạng thái được chấp nhận.
4. Không. Không có quan hệ GT–LK2 hay GT–NB02 trong đề. Khoản điểm không tạo ra quan hệ đó.
5. Thiếu bằng chứng thì chưa đủ căn cứ nghiệm thu phần quyền. Có bằng chứng tăng quyền ngoài phạm vi đã cho thì không chấp nhận phần quyền. Hai trạng thái cần ghi khác nhau trong biên bản.

</details>

## Checklist nghiệm thu trên giấy

- [ ] Ghi rõ đối chứng nền và ảnh nhóm sai là hai đầu vào khác nhau; ảnh sai được GIVEN bổ sung.
- [ ] Giữ kết luận NB01–NB02 cùng người, nguồn và nhãn liên hệ riêng; loại NB03 khỏi nhóm đúng.
- [ ] Đối chiếu đúng bốn mã, mỗi mã một lần: NB01 có LK7/K1; NB02 có LK2/K0.
- [ ] Không gán đối tượng mới cho NB03 và không nhân thêm hồ sơ nguồn vì có bản kết quả “khôi phục”.
- [ ] Giữ nhãn cũ đã ký và một khoản 100000 điểm cố định không quy đổi chỉ trên LK2; không trùng hoặc bù trừ.
- [ ] Giữ GT0 → GT1 cùng chủ thể, không thêm quan hệ chưa biết.
- [ ] Mỗi mệnh đề có căn cứ nguồn đúng phạm vi; kiểm ngược từ từng căn cứ đến bản kết quả không thiếu hoặc nhân mã; thông tin thiếu được ghi là chưa biết.
- [ ] Có phê duyệt phù hợp và các vai chịu trách nhiệm rõ ràng; người lập bảng không ký thay mọi vai.
- [ ] Đối chiếu quyền trước/sau, không cấp thêm quyền qua nhóm cùng chủ thể.
- [ ] Giữ audit và ảnh sai để truy vết, đồng thời giới hạn người được xem chứng cứ.
- [ ] Kết luận phân biệt không đạt với chưa đủ căn cứ; chỉ chấp nhận trong phạm vi đã được chứng minh.

## Tài liệu tham khảo

Các tài liệu sau là nguồn chính thức, dùng để tham khảo khái niệm hồ sơ hành chính, nguồn gốc, dấu vết và phân quyền. Chúng không cung cấp dữ kiện cho các mã mô phỏng, không xác nhận quyền thật của người đọc và không thay chính sách có thẩm quyền của một cơ sở:

- [HL7 FHIR R4, Patient](https://hl7.org/fhir/R4/patient.html): phân biệt một chủ thể với các hồ sơ do những tổ chức duy trì.
- [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html): bối cảnh hình thành dữ liệu và các phiên bản.
- [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html): mục đích của dấu vết kiểm toán và bảo vệ tính toàn vẹn.
- [HL7 FHIR R4, Security](https://hl7.org/fhir/R4/security.html): phân quyền là yêu cầu riêng, không tự được bảo đảm chỉ bởi mô hình trao đổi dữ liệu.

Các tiêu chí AC01–AC10 và phân vai trong bài là thiết kế nghiệm thu học tập dựa trên bộ GIVEN, không phải trích nguyên một quy trình bắt buộc của HL7. Bài kết thúc ở việc đánh giá và ghi nhận kết luận trên giấy, không hướng dẫn phục hồi kỹ thuật hoặc thao tác trên hồ sơ thực.
