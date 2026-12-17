# Bộ sự kiện gửi lặp, sai thứ tự và khôi phục sau mất kết nối

> **Trọng tâm bài học:** Đối chiếu chồng thẻ giấy LK7 bằng cách tách thứ tự nhìn thấy, quan hệ bằng chứng và điều kiện công nhận một đính chính. **Nguyên tắc cốt lõi:** Hai thẻ số 3 giống hệt không sinh thêm phê duyệt; thẻ số 2 chỉ xác nhận dấu phát hành trước đây của K1, nên K2 vẫn chờ nếu thiếu phê duyệt độc lập hoặc còn mâu thuẫn.

## Mục tiêu học tập

- Ghi đúng thứ tự **nhìn thấy** bốn tờ giấy là **1, 3, 3, 2**, không biến thứ tự đó thành lịch sử nghiệp vụ.
- Phân biệt bốn tờ giấy với ba nội dung thẻ được đánh số và với một dấu hiệu đề nghị đính chính K2.
- Giải thích vì sao hai lần xuất hiện giống hệt của thẻ số 3 không tạo thành hai lần đính chính, hai phiên bản mới hoặc một phê duyệt.
- Nêu đủ điều kiện trước khi công nhận một lần đính chính trong bài tập: có bằng chứng cần thiết, có liên hệ K1–K2 và có phê duyệt độc lập cho K2.
- Giữ kết luận ở trạng thái chờ nếu thiếu hoặc mâu thuẫn bằng chứng; không lấp khoảng trống bằng suy đoán.
- Tách phần trạng thái mà vai lễ tân được xem khỏi bộ bằng chứng đầy đủ cần phạm vi riêng do giảng viên cấp cho hoạt động đối chiếu.

## 1. Bối cảnh và sản phẩm học tập

> **Phạm vi bài học:** Đây là bài tập đối chiếu một chồng thẻ giấy trong lớp phân tích nghiệp vụ vận hành cơ sở y tế. Các từ “gửi lặp”, “sai thứ tự” và “khôi phục sau mất kết nối” trong tên bài chỉ mô tả bối cảnh mô phỏng: người học nhìn thấy thẻ trùng, thấy thẻ không theo quan hệ nghiệp vụ và tiếp tục đối chiếu khi được bổ sung giấy tờ. Bài không hướng dẫn kết nối, vận hành hay khôi phục một hệ thống thực tế. LK7, K1, K2 và mọi vai trò dưới đây đều là ký hiệu giả lập; không có thông tin cá nhân hoặc ý nghĩa lâm sàng.

Trong module BUSINESS_DOMAIN_HEALTHCARE, người phân tích nghiệp vụ cần giải thích được vì sao một kết luận hành chính được chấp nhận hoặc phải chờ, ai được quyết định và bằng chứng nào phải được giữ. Bài tập này tập trung vào chất lượng bằng chứng, không lặp lại các phương pháp phân tích nghiệp vụ nền tảng đã học ở phần khác.

Sản phẩm là một phiếu nhận định trên giấy gồm: dữ kiện đã thấy, điều còn thiếu, kết luận được phép ghi, căn cứ và giới hạn xem. Không có bài thực hành thao tác trên phần mềm hoặc trao đổi thật với bên ngoài.

## 2. Hồ sơ giả lập và bộ thẻ duy nhất

### 2.1. Ba ký hiệu cần giữ nguyên

| Ký hiệu | Ý nghĩa trong bài tập | Không được hiểu thành |
|---|---|---|
| LK7 | Mã của một hồ sơ hành chính giả lập đang được đối chiếu | Một người thật hoặc một hồ sơ có dữ liệu thật |
| K1 | Phiên bản lịch sử cần giữ lại cùng bằng chứng về trạng thái trước đây | Bản nháp có thể xóa khi thấy một thẻ khác |
| K2 | Phiên bản đính chính có liên hệ với K1, cần được phê duyệt riêng | Bản đã được chấp nhận chỉ vì xuất hiện ký hiệu K2 |

“Lịch sử” nghĩa là K1 vẫn cần thiết để giải thích hồ sơ đã được ghi nhận như thế nào. Công nhận K2 trong lớp không cho phép viết lại quá khứ của K1 hoặc bỏ bằng chứng cũ.

### 2.2. Nội dung các thẻ

Giảng viên đưa cho người học bốn tờ giấy theo thứ tự dưới đây. Các mô tả sau là toàn bộ dữ kiện của ca cơ sở; không giả định có thêm giấy tờ ẩn.

| Lượt nhìn thấy | Số thẻ in trên giấy | Nội dung được xác nhận từ thẻ | Giới hạn của thẻ |
|---|---|---|---|
| Lượt A | 1 | K1 của LK7 đã được xác lập | Chưa chứng minh K1 từng được đánh dấu đã phát hành; chưa nói gì về phê duyệt K2 |
| Lượt B | 3 | Có một dấu hiệu đề nghị đính chính liên hệ từ K1 sang K2 của LK7 | Chưa đủ để công nhận đính chính; không phải phê duyệt độc lập |
| Lượt C | 3 | Giống hệt thẻ số 3 ở lượt B | Chỉ là lần xuất hiện lặp của cùng một dấu hiệu đề nghị đính chính |
| Lượt D | 2 | Bằng chứng K1 của LK7 trước đây đã được đánh dấu đã phát hành | Xác nhận một dữ kiện lịch sử của K1; không tự phê duyệt K2 |

Thẻ số 2 đến cuối chồng giấy nhưng nội dung nói về một trạng thái **trước đây** của K1. Hai thẻ số 3 giống hệt nhau chỉ thể hiện **một** dấu hiệu đề nghị đính chính K2. Chưa có phê duyệt độc lập cho K2 trong bốn tờ giấy này.

Mã số 1, 2, 3 là nhãn nhận diện thẻ trong đề. Đề không cung cấp giờ, ngày hoặc khoảng cách thời gian giữa các sự việc. Không được dùng các nhãn này như dấu thời gian.

### 2.3. Điều kiện phê duyệt riêng

Phê duyệt K2 phải là một căn cứ riêng, không được rút ra từ việc thẻ số 3 xuất hiện hai lần. Trong bài tập, giảng viên chỉ định một vai phê duyệt độc lập với vai đề nghị đính chính. Người học chỉ ghi nhận “có phê duyệt K2” khi được cung cấp căn cứ riêng cho biết đúng LK7, đúng K2 và liên hệ đúng với K1.

Ca cơ sở kết thúc ở lượt D vẫn thiếu căn cứ phê duyệt đó. Chỉ trong nhánh bài tập được ghi rõ là **đã bổ sung phê duyệt độc lập**, người học mới được xem xét công nhận một lần đính chính. Quyền phê duyệt và quyền xem toàn bộ bộ thẻ phải được xác định riêng; một quyền không tự sinh ra quyền kia.

## 3. Ba trật tự cần phân biệt

### 3.1. Thứ tự nhìn thấy: 1 → 3 → 3 → 2

Đây là điều người học quan sát trực tiếp và có thể ghi chắc chắn. Nó trả lời câu hỏi “Tôi đã nhìn thấy tờ nào trước?”. Nó không trả lời “Sự việc hành chính nào đã xảy ra trước?” hoặc “Phiên bản nào đã được phê duyệt?”.

Nếu người học sắp xếp lại giấy để dễ xem, phiếu nhận định vẫn phải giữ thứ tự quan sát ban đầu. Việc bày lại chồng giấy không thay đổi bằng chứng về cách các thẻ đã được đưa ra trong bài.

### 3.2. Quan hệ nghiệp vụ được nội dung gợi ra

Từ nội dung thẻ có thể hiểu rằng việc K1 được xác lập là nền tảng để nói về trạng thái đã phát hành trước đây của chính K1. K2 được đề nghị như một đính chính có liên hệ với K1, chứ không phải một hồ sơ LK7 thứ hai.

Tuy nhiên, bài không cho biết thời điểm lập dấu hiệu đề nghị ở thẻ số 3 so với thời điểm K1 được đánh dấu đã phát hành. Không được tự hoàn thiện lịch sử thành “mọi sự việc đã xảy ra đúng thứ tự 1, 2, 3” chỉ vì các số trông liên tiếp.

Điều chắc chắn hơn và đủ cho bài tập là **quan hệ điều kiện**: trước khi người học công nhận một lần đính chính K2, phải có bằng chứng về K1, bằng chứng lịch sử mà thẻ số 2 cung cấp, dấu hiệu liên hệ K1–K2 và phê duyệt độc lập đúng phạm vi. Đây là yêu cầu đối chiếu, không phải lịch biểu của các sự việc chưa được cung cấp thời điểm.

### 3.3. Thứ tự hình thành kết luận của người học

Kết luận có thể thay đổi khi xuất hiện bằng chứng bổ sung:

1. Sau thẻ số 1: biết K1 đã được xác lập.
2. Sau lần đầu thấy thẻ số 3: biết có dấu hiệu đề nghị K2, nhưng thiếu bằng chứng số 2 và thiếu phê duyệt riêng.
3. Sau lần lặp giống hệt của thẻ số 3: không có thêm căn cứ nội dung để thay đổi kết luận.
4. Sau thẻ số 2: bổ sung được bằng chứng K1 từng được đánh dấu đã phát hành, nhưng vẫn thiếu phê duyệt riêng cho K2.
5. Chỉ nếu có thêm phê duyệt độc lập phù hợp: được công nhận **một** lần đính chính trong bài, đồng thời giữ K1 và các bằng chứng đã dùng.

Trật tự này mô tả sự thay đổi mức độ đủ căn cứ của người học. Nó không phải hướng dẫn xử lý sự kiện của một hệ thống.

### 3.4. Sơ đồ quan hệ bằng chứng

Các mũi tên dưới đây biểu diễn căn cứ cho nhận định trên giấy, **không phải** trình tự xảy ra sự việc hay cách xử lý của một hệ thống. Nhánh bổ sung là đề riêng có thêm phê duyệt phù hợp, không phải giấy tờ ngầm có sẵn trong ca cơ sở.

```mermaid
flowchart TD
    A["Chồng bốn tờ giấy LK7"] --> B["Thẻ 1: K1 được xác lập"]
    A --> C["Thẻ 2: K1 từng được đánh dấu phát hành"]
    A --> D["Hai tờ 3 giống hệt: một dấu hiệu K2"]
    B --> E["Bộ ba nội dung của ca cơ sở"]
    C --> E
    D --> E
    E --> F["Ca cơ sở thiếu phê duyệt độc lập K2"]
    F --> G["Giữ chờ: chưa công nhận đính chính"]
    E --> I["Nhánh riêng: đủ căn cứ và không mâu thuẫn"]
    H["Phê duyệt độc lập đúng LK7, K2, liên hệ K1"] --> I
    I --> J["Công nhận một lần đính chính mô phỏng"]
    G --> K["Giữ K1 và toàn bộ dấu vết quan sát"]
    J --> K
```

Việc có phê duyệt độc lập ở H chỉ là căn cứ của nhánh riêng. H không trao quyền đọc bộ thẻ cho lễ tân và cũng không thay thế việc giảng viên giao phạm vi xem cho người đối chiếu.

## 4. Đếm đúng đối tượng trước khi kết luận

Một lỗi thường gặp là dùng chung một con số cho mọi loại đối tượng. Ca LK7 có các cách đếm khác nhau:

| Đối tượng đang đếm | Kết quả của ca cơ sở | Cách hiểu |
|---|---|---|
| Số tờ giấy nhìn thấy | 4 | Gồm hai tờ có cùng nội dung số 3 |
| Số nội dung thẻ phân biệt | 3 | Nội dung số 1, số 2 và số 3 |
| Dấu hiệu đề nghị đính chính K2 | 1 | Hai lần xuất hiện số 3 cùng biểu đạt một dấu hiệu |
| Phiên bản được nhắc tên | 2 | K1 và K2, không có K3 trong đề |
| Căn cứ phê duyệt độc lập K2 trong chồng bốn tờ | 0 | Không được xem tờ số 2 hoặc bản lặp số 3 là phê duyệt |
| Lần đính chính được công nhận khi chỉ có chồng bốn tờ | 0 | Chưa đủ điều kiện vì thiếu phê duyệt độc lập |

Nếu sau đó có phê duyệt độc lập phù hợp và các bằng chứng không mâu thuẫn, số lần đính chính được công nhận là **1**. Số tờ giấy ban đầu vẫn là 4; dữ kiện K1 từng được đánh dấu đã phát hành vẫn được giữ.

Đánh dấu hai tờ số 3 là bản lặp để phân biệt cách đếm không đồng nghĩa với hủy một tờ. Cả hai lần xuất hiện vẫn thuộc dấu vết quan sát của bài tập. Người đọc khác cần hiểu được vì sao có bốn tờ nhưng chỉ có một dấu hiệu đề nghị đính chính.

## 5. Phiếu nhận định theo từng lượt

Bảng sau là mẫu đối chiếu để giải thích phạm vi kết luận, không phải chuỗi thao tác kỹ thuật.

| Mốc quan sát | Dữ kiện đã có | Điều chưa được chứng minh | Kết luận hợp lệ trên phiếu |
|---|---|---|---|
| Sau lượt A | K1 của LK7 đã được xác lập | Trạng thái phát hành trước đây; đề nghị và phê duyệt K2 | Ghi nhận K1; chưa đủ dữ kiện để nhận định về K2 |
| Sau lượt B | K1; một dấu hiệu đề nghị K2 có liên hệ K1 | Bằng chứng số 2; phê duyệt độc lập K2 | Chờ đối chiếu, chưa công nhận đính chính |
| Sau lượt C | Cùng các dữ kiện sau B; có thêm một lần xuất hiện lặp | Vẫn thiếu đúng các căn cứ như sau B | Giữ kết luận chờ; không tăng số đính chính |
| Sau lượt D | K1; lịch sử đã đánh dấu phát hành của K1; một dấu hiệu đề nghị K2 | Phê duyệt độc lập K2 | Đủ thêm căn cứ lịch sử, vẫn chờ phê duyệt riêng |
| Nhánh bổ sung có phê duyệt độc lập phù hợp | Toàn bộ căn cứ cần thiết, không mâu thuẫn | Không còn thiếu căn cứ được quy định trong ca này | Công nhận một lần đính chính K2 trong bài; giữ K1 và bộ bằng chứng |

Điểm quan trọng ở lượt D là sự thay đổi có giới hạn: một khoảng trống về K1 được lấp bằng chứng, nhưng khoảng trống phê duyệt K2 vẫn còn. Không có quy tắc “đã đủ ba số thẻ thì tự hoàn tất”.

### Ví dụ diễn giải ngắn sau lượt D

> “Đã thấy đủ ba nội dung thẻ của LK7 theo thứ tự quan sát 1, 3, 3, 2. Hai tờ số 3 giống hệt nên chỉ có một dấu hiệu đề nghị K2. Thẻ số 2 bổ sung bằng chứng lịch sử của K1, không phải phê duyệt K2. Chưa công nhận đính chính vì chưa có căn cứ phê duyệt độc lập. Giữ K1 và cả bốn tờ giấy.”

Lời giải này tách được dữ kiện, số lượng và lý do chờ. Nó không khẳng định K2 đã có hiệu lực hoặc một người ở vai khác đã được xem toàn bộ hồ sơ.

## 6. Thẻ đến muộn không mặc nhiên có quyền quyết định cao hơn

### 6.1. Đến muộn và bổ sung đúng căn cứ

Trong ca cơ sở, thẻ số 2 đến muộn nhưng bổ sung đúng một dữ kiện cần thiết: K1 trước đây đã được đánh dấu đã phát hành. Người học được bổ sung dữ kiện này vào phần bằng chứng đã có. Việc đến muộn không làm thẻ kém giá trị chỉ vì nó ở cuối chồng giấy.

Đồng thời, vị trí cuối không biến thẻ số 2 thành quyết định mới nhất về mọi nội dung của LK7. Thẻ này không nói rằng K2 được phê duyệt, không xóa K1 và không trao quyền xem.

### 6.2. Thiếu thẻ số 2

Nếu bài dừng ở 1, 3, 3, người học biết có một dấu hiệu đề nghị K2 nhưng chưa có căn cứ số 2. Kết luận phải là chờ, ghi rõ còn thiếu bằng chứng về việc K1 từng được đánh dấu đã phát hành và thiếu phê duyệt độc lập K2.

Không được suy luận rằng thẻ số 2 “chắc đã có ở đâu đó”, “chắc chỉ là giấy xác nhận phụ” hoặc “có hai tờ số 3 nên có thể bù”. Số lượng bản lặp không bù được loại bằng chứng còn thiếu.

### 6.3. Thẻ về sau có nội dung mâu thuẫn

Nếu giảng viên thay nhánh bài tập bằng một tờ xuất hiện về sau nhưng mâu thuẫn với bằng chứng đã thấy, trạng thái phù hợp là **tạm giữ kết luận để làm rõ**. Người học ghi lại nội dung nào đang mâu thuẫn và căn cứ nào chưa thể coi là đã thỏa mãn.

Không được tự chọn tờ mới hơn theo thứ tự cầm giấy, tự bỏ tờ cũ hoặc suy ra bên nào đúng do chức danh in trên một bản chưa được xác nhận. Ngay cả khi đã có căn cứ phê duyệt K2 trong nhánh mở rộng, một mâu thuẫn chưa được làm rõ vẫn không đủ để kết luận hoàn tất đối chiếu.

### 6.4. Hai thẻ cùng số nhưng không giống nhau

Điều kiện của ca cơ sở là hai thẻ số 3 **giống hệt nhau**. Nếu trong một biến thể chúng khác nội dung, không được áp dụng kết luận “bản lặp giống hệt” chỉ vì cùng in số 3. Đây là điểm cần ghi nhận là chưa thống nhất, giữ các bằng chứng và chờ giảng viên làm rõ trong phạm vi bài tập.

Không tự đặt thêm phiên bản K3, tự suy ra một đề nghị mới hoặc coi bản nằm sau là bản thay thế đã được duyệt.

## 7. Vai trò và giới hạn xem bằng chứng

Việc hiểu đầy đủ ca LK7 không có nghĩa mọi vai trong tình huống đều được xem chồng thẻ.

| Vai trong lớp | Phần việc được giao | Giới hạn cần giữ |
|---|---|---|
| Người đối chiếu | Lập phiếu nhận định từ phần bằng chứng được giảng viên giao | Không tự phê duyệt đề nghị của mình; không suy ra dữ kiện ở phần chưa được cấp xem |
| Vai đề nghị đính chính | Đại diện cho đề nghị có liên hệ K1–K2 | Đề nghị không thay cho phê duyệt độc lập |
| Vai phê duyệt độc lập | Xem xét K2 theo phạm vi được giảng viên giao và để lại căn cứ phê duyệt riêng trong nhánh tương ứng | Không được xem là đã phê duyệt chỉ vì tên vai xuất hiện; quyền xem cần được xác định riêng |
| Vai lễ tân | Xem phần trạng thái được phép của LK7, chẳng hạn “chờ đối chiếu” | Không mặc nhiên được xem các thẻ, lý do chi tiết hoặc lịch sử phiên bản |
| Giảng viên | Quản lý đề bài, xác nhận nhánh bài tập và cấp phạm vi xem phục vụ giảng dạy | Việc cấp xem toàn bộ bộ bằng chứng là một phạm vi riêng, không gộp với nhãn vai lễ tân hay với phê duyệt K2 |

Nếu người học đang đóng vai lễ tân, câu trả lời đúng có thể chỉ là “LK7 đang chờ đối chiếu”. Muốn xem trọn bộ thẻ để giải thích vì sao chờ, người học cần được giảng viên giao **phạm vi đối chiếu riêng**. Việc đang cầm một phiếu trạng thái không phải là căn cứ cho quyền đọc rộng hơn.

Tương tự, sau khi nhánh mở rộng đủ điều kiện công nhận đính chính, phần trạng thái được phép của lễ tân không cần chứa toàn bộ bằng chứng, tên vai phê duyệt hoặc nội dung từng thẻ. Phân biệt kết luận và bằng chứng giúp bài tập không đánh đồng nhu cầu biết trạng thái với quyền xem lịch sử.

## 8. “Khôi phục” trong bài giấy: tiếp tục nhận định, không viết lại lịch sử

Trong phạm vi lớp học, “khôi phục” chỉ có nghĩa là người học tiếp tục phần nhận định đang chờ khi giảng viên bổ sung được căn cứ còn thiếu. Không có giả định rằng một hệ thống thật đã mất kết nối, đã hoạt động lại hoặc đã hoàn tất một thay đổi.

Sản phẩm sau khi bổ sung giấy tờ phải thể hiện đồng thời:

- **Điều đã biết từ trước:** K1 của LK7 được xác lập; một dấu hiệu đề nghị K2 xuất hiện hai lần giống hệt.
- **Điều vừa được chứng minh thêm:** nếu thẻ số 2 đã xuất hiện, có bằng chứng K1 trước đây đã được đánh dấu đã phát hành.
- **Điều vẫn chờ:** phê duyệt K2 nếu chưa có căn cứ độc lập, hoặc nội dung mâu thuẫn chưa được giảng viên làm rõ.
- **Kết luận được phép:** chỉ công nhận một lần đính chính khi đủ điều kiện trong nhánh có phê duyệt; nếu chưa đủ thì giữ chờ.
- **Dấu vết được giữ:** K1, liên hệ với K2, các lần xuất hiện của thẻ và căn cứ phê duyệt riêng nếu có.

Ví dụ, không đổi dòng “K1 từng được đánh dấu đã phát hành” thành “K1 chưa từng được phát hành” chỉ để câu chuyện về K2 nhìn gọn hơn. Cũng không sửa thứ tự quan sát thành 1, 2, 3 rồi bỏ mất việc đã có một bản lặp. Một lời giải tốt giải thích được cả kết luận hiện tại lẫn con đường bằng chứng dẫn đến kết luận đó.

## 9. Tiêu chí chấp nhận bài giải

Một phiếu nhận định đạt yêu cầu khi đáp ứng đủ các điểm sau:

| Tiêu chí | Dấu hiệu đạt | Dấu hiệu chưa đạt |
|---|---|---|
| Trung thực với quan sát | Ghi 1, 3, 3, 2 là thứ tự nhìn thấy | Ghi 1, 2, 3 như lịch sử đã được chứng minh |
| Phân biệt cách đếm | Bốn tờ, ba nội dung, một dấu hiệu đề nghị K2 | Hai tờ số 3 được tính thành hai lần đính chính |
| Hiểu vai trò thẻ số 2 | Căn cứ lịch sử của K1 | Tự coi là phê duyệt K2 |
| Giữ cổng phê duyệt | Ca cơ sở vẫn chờ sau lượt D | Công nhận K2 chỉ vì đã thấy đủ các số thẻ |
| Tôn trọng độc lập | Phê duyệt K2 có căn cứ riêng và vai độc lập | Vai đề nghị tự được xem là vai phê duyệt |
| Giữ lịch sử | K1 và bằng chứng vẫn được giữ khi công nhận K2 | Bỏ K1 hoặc xóa lần xuất hiện lặp để làm đẹp hồ sơ |
| Không suy diễn | Thiếu hoặc mâu thuẫn thì nêu rõ lý do chờ | Lấy thẻ đến sau làm mặc định đúng |
| Đúng phạm vi xem | Lễ tân chỉ thấy trạng thái; xem trọn bộ cần phạm vi riêng | Kết luận mọi vai đều được xem tất cả |

## 10. Sản phẩm mẫu: phiếu nhận định hoàn chỉnh LK7

### 10.1. Bối cảnh và dữ kiện đầu vào

Giảng viên giao cho người đối chiếu phạm vi xem đầy đủ chồng thẻ giấy LK7 theo lượt **1, 3, 3, 2**, với nội dung ở mục 2; không có giấy tờ ẩn. Vai đề nghị không có quyền tự phê duyệt đề nghị của mình. Vai lễ tân chỉ được xem một dòng trạng thái, không được xem nội dung thẻ hoặc phiếu nhận định chi tiết. Phạm vi xem đầy đủ của người đối chiếu không đồng nghĩa với quyền phê duyệt K2.

Nhiệm vụ là lập một phiếu có thể giải thích từ đầu đến cuối: đã thấy gì, đếm đối tượng nào, thiếu căn cứ nào, được kết luận đến đâu và mỗi vai được xem phần nào. Nhánh bổ sung được chấm riêng, chỉ thêm căn cứ phê duyệt độc lập đúng LK7, K2, liên hệ K1–K2 và xác nhận các bằng chứng còn lại đầy đủ, nhất quán.

<details>
<summary>Sản phẩm hoàn chỉnh dành cho phần học có phạm vi đối chiếu</summary>

**A. Phiếu ca cơ sở sau lượt D**

| Ô trên phiếu | Nội dung đã điền |
|---|---|
| Hồ sơ và phạm vi | LK7, đối chiếu trên giấy trong lớp; chỉ dùng chồng bốn tờ đã giao |
| Quan sát gốc | Lượt A: 1; lượt B: 3; lượt C: 3 giống hệt lượt B; lượt D: 2 |
| Đơn vị đếm | 4 tờ giấy; 3 nội dung thẻ phân biệt; 1 dấu hiệu đề nghị K2; 2 ký hiệu phiên bản K1 và K2 |
| Căn cứ về K1 | Thẻ 1 xác nhận K1 được xác lập; thẻ 2 xác nhận K1 trước đây đã được đánh dấu đã phát hành |
| Căn cứ về đề nghị K2 | Thẻ 3 liên hệ K1–K2; bản lặp giữ cùng một dấu hiệu đề nghị, không phải phê duyệt riêng |
| Điều còn thiếu | Chưa có căn cứ phê duyệt độc lập K2 đúng phạm vi |
| Kết luận | Chờ phê duyệt riêng; số lần đính chính được công nhận trong bài là 0 |
| Bằng chứng được giữ | K1, căn cứ lịch sử phát hành của K1, liên hệ K1–K2 và cả bốn lần xuất hiện theo thứ tự quan sát |
| Giới hạn kết luận | Không suy ra thời điểm sự việc từ số thẻ; không khẳng định K2 đã được chấp nhận |
| Phần lễ tân được xem | “LK7 đang chờ đối chiếu.” Không kèm nội dung thẻ, lý do chi tiết hoặc vai phê duyệt |

**B. Phiếu của nhánh bổ sung đủ điều kiện**

Nhánh này có toàn bộ dữ kiện của ca cơ sở và **thêm** căn cứ phê duyệt K2 từ vai được giảng viên giao quyền phê duyệt, độc lập với vai đề nghị. Căn cứ nêu đúng LK7, đúng K2, đúng liên hệ K1–K2; bằng chứng cần thiết đầy đủ, không mâu thuẫn. Phạm vi xem phục vụ phần việc của vai phê duyệt được giảng viên xác định riêng, không suy ra từ nhãn vai.

| Ô thay đổi hoặc cần xác nhận lại | Nội dung của nhánh bổ sung |
|---|---|
| Căn cứ bổ sung | Có phê duyệt độc lập phù hợp với LK7, K2 và liên hệ K1–K2 |
| Nhận định đầy đủ | Công nhận đúng 1 lần đính chính mô phỏng K2; không phải 2 lần vì có 2 tờ số 3 |
| Lịch sử giữ nguyên | Giữ K1 cùng dấu phát hành trước đây; giữ thứ tự quan sát ban đầu 1, 3, 3, 2 và cả bản lặp |
| Điều không tự phát sinh | Không có K3; không có quyền đọc rộng hơn cho lễ tân; không có quyền phê duyệt cho người chỉ được giao xem |
| Dòng trạng thái dành riêng cho lễ tân trong nhánh này | “LK7 đã hoàn tất đối chiếu trong bài tập.” Không đính kèm phiếu đầy đủ |
| Số liệu không gộp | 4 tờ thuộc chồng giấy gốc vẫn là 4; căn cứ phê duyệt là bổ sung riêng, không đánh số lại thành một thẻ gốc |

**C. Nhánh ngoại lệ của sản phẩm**

Nếu một giấy tự nhận là phê duyệt nhưng chưa chứng minh đúng LK7, K2 hoặc liên hệ K1–K2, ghi “chờ xác minh phạm vi phê duyệt”, không công nhận đính chính. Nếu có bằng chứng mâu thuẫn chưa được làm rõ, ghi cụ thể nội dung xung đột và giữ chờ ngay cả khi đã có căn cứ phê duyệt phù hợp. Không chọn giấy đến sau làm đúng, không xóa giấy cũ và không gộp kết quả của nhánh B vào ngoại lệ.

**D. Tiêu chí nghiệm thu kiểu Cho trước – Khi – Thì**

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| CN1 | Ca cơ sở 1, 3, 3, 2, thiếu phê duyệt riêng | Lập phiếu sau lượt D | Ghi đã có căn cứ lịch sử K1 nhưng vẫn chờ; công nhận 0 lần đính chính |
| CN2 | Hai tờ số 3 giống hệt | So sánh số tờ và số dấu hiệu đề nghị | Giữ hai lần xuất hiện, chỉ đếm một dấu hiệu đề nghị; không tạo phê duyệt |
| CN3 | Nhánh riêng có đủ căn cứ nhất quán và phê duyệt độc lập đúng phạm vi | Hoàn tất nhận định trên giấy | Công nhận đúng 1 lần đính chính; giữ K1 và các dấu vết |
| CN4 | Một nội dung mâu thuẫn chưa được giảng viên làm rõ | Rà căn cứ của kết luận | Ghi điểm chưa thống nhất, giữ chờ; không dùng vị trí của giấy để quyết định bên đúng |
| CN5 | Lễ tân chỉ được xem trạng thái | Chọn phần phiếu phục vụ đóng vai | Chỉ dùng dòng trạng thái được phép; quyền xem đầy đủ và quyền phê duyệt vẫn cần căn cứ riêng |

</details>

Thẻ thu gọn ở đây chỉ tránh lộ bài giải khi học, **không phải biện pháp cấp quyền**. Trong đóng vai, phần nội dung ca chi tiết vẫn nằm ngoài phạm vi của lễ tân nếu giảng viên chưa giao phạm vi đối chiếu riêng.

### 10.2. Bốn điểm phân tích thiết kế

1. **Giữ nguyên quan sát gốc:** Phiếu ghi 1, 3, 3, 2 để người chấm kiểm được cách có bằng chứng; không tạo lịch sử 1, 2, 3 khi đề không có mốc thời gian.
2. **Gắn con số với đối tượng đếm:** Tách tờ giấy, nội dung, dấu hiệu đề nghị và lần đính chính; nhờ đó một bản lặp không làm tăng kết quả công nhận.
3. **Tách căn cứ lịch sử và quyền quyết định:** Thẻ 2 chỉ trả lời câu hỏi về K1. Một dòng phê duyệt độc lập riêng mới trả lời được câu hỏi về K2 khi các điều kiện còn lại đã đủ.
4. **Tách sản phẩm theo phạm vi xem:** Dòng trạng thái không mang nội dung ca bị giới hạn. Người được đọc bộ thẻ không vì thế được phê duyệt, và người được giao phê duyệt cũng không mặc nhiên được xem mọi nội dung ngoài phần việc.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Thấy sau thì xảy ra sau”: ghi 1, 2, 3 như lịch sử hoàn chỉnh | Nhầm vị trí cầm giấy với thời điểm sự việc; tạo ra lịch sử mà đề không chứng minh | Tách hai cột “lượt nhìn thấy” và “nội dung được chứng minh”; giữ 1, 3, 3, 2, không tự điền thời điểm |
| “Có hai bản giống nhau nên độ chắc chắn tăng đến mức được duyệt” | Đếm số bản thay cho tính độc lập của căn cứ; hai tờ 3 bị biến thành hai lần đính chính hoặc một phê duyệt | Ghi 2 tờ mang cùng 1 dấu hiệu đề nghị K2; yêu cầu căn cứ phê duyệt riêng, không tăng số đính chính |
| “Đã phát hành K1 thì mọi đính chính sau đó đều được chấp nhận” | Dùng bằng chứng trả lời sai câu hỏi; lịch sử K1 bị coi thành quyết định về K2 | Chỉ dùng thẻ 2 để xác nhận dấu phát hành trước đây của K1; kiểm căn cứ phê duyệt đúng LK7, K2, liên hệ K1–K2 ở nhánh được giao |
| “Giữ chờ là không làm được bài” | Muốn có kết quả hoàn tất dù ca cơ sở cố ý thiếu phê duyệt; nhận định vượt dữ kiện | Ghi “chờ” kèm căn cứ thiếu hoặc điểm mâu thuẫn; giữ 0 lần đính chính được công nhận khi điều kiện chưa đủ |
| “Có quyền xem trạng thái thì có quyền xem bằng chứng” | Gộp nhu cầu biết trạng thái với phạm vi đọc; tiết lộ nội dung ca cho vai lễ tân | Tách dòng trạng thái và phiếu chi tiết; chỉ dùng phiếu chi tiết khi có phạm vi đối chiếu riêng, không suy quyền phê duyệt từ quyền xem |
| Bỏ K1 hoặc bỏ tờ 3 lặp để phiếu trông gọn | Nhầm ghi nhận trùng nội dung với quyền xóa dấu vết; mất khả năng giải thích vì sao có 4 tờ mà chỉ 1 đề nghị | Giữ K1 và cả hai lần xuất hiện của thẻ 3; chú thích “giống hệt, cùng một dấu hiệu”, không tạo K3 hoặc sửa quá khứ K1 |

## Bài thực hành

Các nhánh dưới đây độc lập với nhau, tăng dần từ giới hạn xem đến lập phiếu tổng hợp. Không lấy phê duyệt hoặc giấy tờ của nhánh này bù cho nhánh khác.

### Bài 1. Đóng vai lễ tân

Bạn chỉ được giao xem trạng thái của LK7, không được cấp phạm vi xem bộ thẻ. Phiếu trạng thái ghi “chờ đối chiếu”. Hãy viết một câu bạn được phép kết luận và nêu điều cần có trước khi tham gia phần đối chiếu đầy đủ của lớp.

### Bài 2. Ca cơ sở kết thúc ở lượt D

Bạn được giao phạm vi đối chiếu toàn bộ bốn tờ giấy của LK7. Thứ tự nhìn thấy là 1, 3, 3, 2, với nội dung đúng như mục 2. Không có thêm căn cứ phê duyệt.

Hãy viết một phiếu không quá tám câu, trả lời:

1. Có bao nhiêu tờ giấy, bao nhiêu nội dung phân biệt và bao nhiêu dấu hiệu đề nghị K2?
2. Có được công nhận một lần đính chính chưa? Vì sao?
3. Thẻ đến cuối chứng minh điều gì và không chứng minh điều gì?
4. Cần giữ những bằng chứng nào?

### Bài 3. Thiếu và mâu thuẫn

Xét riêng từng trường hợp:

- Trường hợp A: chỉ nhìn thấy 1, 3, 3; không có phê duyệt độc lập.
- Trường hợp B: có đủ bộ thẻ ca cơ sở, sau đó giảng viên đưa một thẻ có nội dung mâu thuẫn với bằng chứng đang có và chưa giải thích sự khác biệt.
- Trường hợp C: hai tờ đều mang số 3 nhưng không giống nội dung; chưa có căn cứ làm rõ.

Với mỗi trường hợp, ghi kết luận được phép và lý do chưa thể công nhận đính chính. Không tự chọn một tờ làm đúng chỉ vì nó xuất hiện sau.

### Bài 4. Bổ sung phê duyệt độc lập và thiết kế phiếu theo phạm vi

Trong một nhánh riêng, ngoài toàn bộ dữ kiện ca cơ sở, giảng viên cung cấp căn cứ phê duyệt độc lập đúng LK7, đúng K2 và đúng liên hệ K1–K2. Không có mâu thuẫn bằng chứng.

Hãy xác định số lần đính chính được công nhận trong bài, giải thích số phận của K1 và cho biết số lần xuất hiện của thẻ số 3 có thay đổi không. Không giả định rằng việc công nhận này làm phát sinh quyền xem mới cho lễ tân.

Giảng viên đã giao phạm vi xem đầy đủ riêng cho người đối chiếu, giao quyền phê duyệt K2 riêng cho vai phê duyệt độc lập và xác định riêng phạm vi xem cần thiết của vai này. Lễ tân vẫn chỉ được xem trạng thái.

Sản phẩm cần có thêm: (a) phiếu đối chiếu đủ kết luận, căn cứ và lịch sử được giữ; (b) một dòng trạng thái riêng cho lễ tân, không lộ nội dung ca; (c) hai tiêu chí Cho trước – Khi – Thì chứng minh quyền xem không tự sinh quyền phê duyệt và quyền phê duyệt không tự sinh quyền xem mọi bằng chứng. Không dùng thao tác thực tế hay gửi thông tin ra ngoài lớp.

<details>
<summary>Gợi ý Bài 1</summary>

Câu được phép kết luận: “LK7 đang chờ đối chiếu.” Muốn tham gia đối chiếu đầy đủ, cần được giảng viên giao phạm vi xem riêng cho bộ bằng chứng. Không được tự nêu lý do chi tiết về các thẻ khi vai đang đóng chỉ được xem trạng thái.

</details>

<details>
<summary>Gợi ý Bài 2</summary>

Có bốn tờ giấy, ba nội dung thẻ phân biệt và một dấu hiệu đề nghị K2. Chưa công nhận lần đính chính nào vì thiếu phê duyệt độc lập K2. Thẻ số 2 bổ sung bằng chứng K1 trước đây đã được đánh dấu đã phát hành, không phải quyết định chấp nhận K2. Giữ K1, liên hệ với K2 và cả bốn tờ giấy với thứ tự quan sát 1, 3, 3, 2. Không tự đặt thời điểm các sự việc hoặc suy ra toàn bộ lịch sử từ nhãn số thẻ.

</details>

<details>
<summary>Gợi ý Bài 3</summary>

Trường hợp A: chờ vì thiếu bằng chứng số 2 và thiếu phê duyệt độc lập. Hai tờ số 3 không bù được một trong hai điều kiện.

Trường hợp B: tạm giữ kết luận vì có bằng chứng mâu thuẫn chưa được làm rõ. Thứ tự xuất hiện không cho phép bỏ một căn cứ để chọn căn cứ khác.

Trường hợp C: chưa đủ cơ sở gọi đây là hai bản lặp giống hệt. Ghi nhận khác biệt, giữ các bằng chứng và chờ giảng viên làm rõ; không tự suy ra K3 hoặc hai lần đính chính.

</details>

<details>
<summary>Gợi ý Bài 4</summary>

Công nhận một lần đính chính K2 trong bài vì nhánh này đã có đầy đủ căn cứ và phê duyệt độc lập phù hợp, không có mâu thuẫn. K1 vẫn là phiên bản lịch sử được giữ cùng bằng chứng trước đây. Hai lần xuất hiện của thẻ số 3 vẫn là hai lần xuất hiện, cùng thể hiện một dấu hiệu đề nghị. Việc công nhận K2 không tự cấp cho lễ tân quyền xem các thẻ hoặc lịch sử chi tiết.

Phiếu đối chiếu đầy đủ ghi căn cứ phê duyệt riêng của nhánh này, kết luận 1 lần đính chính, K1 và dấu phát hành trước đây vẫn giữ, cùng thứ tự quan sát gốc. Dòng lễ tân chỉ ghi “LK7 đã hoàn tất đối chiếu trong bài tập”, không nêu nội dung thẻ hoặc lịch sử chi tiết.

Hai tiêu chí phù hợp: **Cho trước** một người chỉ được giao xem đủ bộ thẻ, **khi** xét họ có được phê duyệt K2 không, **thì** không vì chưa được giao quyền phê duyệt riêng. **Cho trước** một vai có quyền phê duyệt K2 nhưng phạm vi xem chỉ phục vụ phần việc được giao, **khi** xét một nội dung nằm ngoài phạm vi đó, **thì** không suy ra quyền xem từ quyền phê duyệt. Hai tiêu chí tách căn cứ của từng quyền; tên vai hoặc kết luận hoàn tất không thay thế việc giao phạm vi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lần nhìn thấy một nội dung không phải là số căn cứ độc lập xác nhận nội dung đó?
2. Nhãn thẻ 1, 2, 3 có cho biết ngày giờ hay khoảng cách thời gian giữa các sự việc không? Điều gì cần ghi nếu đề không cung cấp?
3. Vì sao giữ K1 sau khi nhánh đủ điều kiện công nhận K2 không đồng nghĩa với công nhận hai lần đính chính?
4. Một người đã được giao xem đầy đủ bằng chứng có đương nhiên được phê duyệt K2 không? Còn quyền phê duyệt có cho phép xem mọi nội dung không?
5. “Thiếu bằng chứng” và “có bằng chứng mâu thuẫn” khác nhau thế nào khi giải thích lý do chờ?
6. Vì sao thu gọn nội dung bằng thẻ mở/đóng trong tài liệu không thay thế việc xác định vai nào được xem nội dung ca?

<details>
<summary>Gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Một nội dung được lặp giống hệt vẫn có cùng căn cứ nội dung, không tự xuất hiện một xác nhận độc lập. Vì vậy phải phân biệt số lần xuất hiện với loại và tính độc lập của bằng chứng.
2. Không. Đó là nhãn nhận diện chứ không phải mốc thời gian; ghi “đề chưa cung cấp thời điểm”, không tự sắp lịch sử theo số.
3. K1 là phiên bản lịch sử giúp giải thích liên hệ với K2. Giữ lịch sử không tạo thêm hành vi đính chính; nhánh đủ điều kiện chỉ có một đính chính K2.
4. Không ở cả hai chiều. Quyền xem và quyền phê duyệt có phạm vi và căn cứ giao riêng; chỉ một quyền không đủ để suy ra quyền còn lại hoặc mở rộng ngoài phần việc.
5. Thiếu nghĩa là chưa có căn cứ cần thiết; mâu thuẫn nghĩa là các nội dung đã có chưa thống nhất. Cả hai có thể dẫn đến chờ, nhưng phiếu phải ghi đúng loại vấn đề để không coi một giấy bổ sung bất kỳ là đã giải quyết được xung đột.
6. Thu gọn chỉ ảnh hưởng cách đọc tài liệu; người mở được khối có thể thấy nội dung. Giới hạn vai trong bài phải dựa vào phạm vi giảng viên giao, không dựa vào trạng thái mở hay đóng của bài giải.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng thứ tự quan sát gốc 1, 3, 3, 2, không đổi thành lịch sử sự việc.
- [ ] Phân biệt rõ 4 tờ giấy, 3 nội dung thẻ, 1 dấu hiệu đề nghị K2 và số lần đính chính được công nhận.
- [ ] Chỉ gọi hai tờ 3 là bản lặp khi dữ kiện xác nhận chúng giống hệt.
- [ ] Diễn giải thẻ 2 là bằng chứng dấu phát hành trước đây của K1, không phải phê duyệt K2.
- [ ] Giữ ca cơ sở ở trạng thái chờ với 0 lần đính chính được công nhận vì thiếu phê duyệt độc lập.
- [ ] Chỉ công nhận đúng 1 lần đính chính trong nhánh riêng có đủ căn cứ nhất quán và phê duyệt độc lập đúng LK7, K2, liên hệ K1–K2.
- [ ] Ghi cụ thể căn cứ còn thiếu hoặc nội dung mâu thuẫn; không chọn bên đúng theo vị trí thẻ.
- [ ] Giữ K1, căn cứ lịch sử và cả bốn lần xuất hiện; không tự tạo K3 hoặc xóa dấu vết bản lặp.
- [ ] Tách căn cứ giao quyền xem khỏi căn cứ giao quyền phê duyệt; không suy quyền này từ quyền kia.
- [ ] Chỉ để dòng trạng thái được phép trên phần dành cho lễ tân, không kèm nội dung ca bị giới hạn.
- [ ] Chấm các nhánh độc lập, không chuyển phê duyệt hay kết quả hoàn tất giữa các nhánh.
- [ ] Chỉ sử dụng thẻ giấy giả lập và phiếu trong lớp; không có thao tác hệ thống hoặc liên lạc thực tế.

## Tổng kết

Thứ tự nhìn thấy **1, 3, 3, 2** là dữ kiện quan sát, không phải lịch sử hoàn chỉnh. Bản lặp giống hệt không sinh thêm lần đính chính. Thẻ số 2 bổ sung căn cứ lịch sử của K1, còn phê duyệt độc lập K2 là điều kiện riêng. Khi đủ căn cứ và không có mâu thuẫn, bài tập chỉ công nhận **một** lần đính chính, vẫn giữ K1 và toàn bộ dấu vết. Khi còn thiếu hoặc mâu thuẫn, kết luận đúng là chờ có lý do, đồng thời giữ giới hạn xem của từng vai.

## Tài liệu tham khảo

Các nguồn sau cung cấp nền tảng khái niệm cho cách thiết kế bài học; không nguồn nào ban hành các thẻ LK7 hoặc quyết định công nhận K2. Quy tắc đếm, cổng phê duyệt và phạm vi đóng vai ở đây là giả định sư phạm riêng, không phải quy trình vận hành một cơ sở hay hệ thống thật.

1. [W3C Recommendation: PROV-DM, mục 5.2.2 Revision](https://www.w3.org/TR/prov-dm/)  
   Tra cứu khái niệm nguồn gốc và liên hệ giữa một bản sửa đổi với bản trước; bài học vận dụng ở mức ý tưởng để giữ quan hệ K1–K2, không suy phê duyệt từ liên hệ phiên bản.
2. [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)  
   Tra cứu AC-5 về phân tách nhiệm vụ và AC-6 về quyền tối thiểu; bài học tham khảo để tách vai đề nghị, phê duyệt và phạm vi xem, không hướng dẫn cấu hình hay triển khai kiểm soát kỹ thuật.
3. [WHO: Data Quality Assurance toolkit và Module 1, Framework and Metrics](https://www.who.int/data/data-collection-tools/health-service-data/data-quality-assurance-dqa)  
   Tra cứu nền tảng đánh giá chất lượng dữ liệu và tính đầy đủ, nhất quán; việc giữ chờ khi thiếu hoặc mâu thuẫn bằng chứng là cách vận dụng sư phạm vào phiếu giấy, không phải hướng dẫn xử lý dữ liệu thật.
