# Bộ chỉ định chưa làm, làm một phần, đã làm và đã có kết quả

> **Trọng tâm bài học:** Phân loại bốn trạng thái của từng thẻ và của bộ DV1, DV2 bằng bằng chứng đúng phạm vi. **Nguyên tắc cốt lõi:** Dấu tiến triển, điều kiện hoàn tất và nhãn phiên bản đã duyệt là những căn cứ riêng; không dùng căn cứ của thẻ này, phiên bản này hay quyền này để thay thế cho thẻ khác, phiên bản khác hoặc quyền khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại đúng bốn tình huống giấy độc lập theo dấu A/B, mức hoàn tất của DV2 và nhãn đã duyệt.
- Lập kết luận riêng cho DV1, DV2 và cả bộ, nêu rõ căn cứ của từng kết luận.
- Phân biệt bản nháp K1 với K1 đã duyệt và kiểm chứng điều kiện cả A lẫn B hoàn tất trước khi tính K1.
- Ghi nhận K2 được duyệt riêng mà vẫn giữ bằng chứng K1 và chỉ rõ phiên bản hiện tại.
- Phân định bốn vai trò lớp học theo quyền xem trạng thái, sửa nháp, duyệt độc lập và xem toàn bộ hồ sơ được cho phép riêng.
- Đối chiếu thứ tự nhận giấy 1, 3, 3, 2 mà không nhân đôi ghi nhận hoặc suy đoán bằng chứng còn thiếu.

## 1. Phạm vi của bài học

Bài này thuộc phần dữ liệu thực hành của **Phân tích nghiệp vụ vận hành cơ sở y tế**. Nội dung tập trung vào ý nghĩa của bốn nhãn trạng thái, phạm vi tính trạng thái và bằng chứng cần có để phân loại nhất quán. Các khái niệm BA nền tảng được giả định đã học trong BUSINESS_ANALYSIS; ở đây không nhắc lại cách thu thập yêu cầu hay viết đặc tả tổng quát.

Toàn bộ tình huống chỉ là **bài tập trên giấy**. LK7, DV1, DV2, A, B, K1 và K2 là những ký hiệu hư cấu không có nội dung bên trong. K1 và K2 được biểu diễn bằng nhãn niêm kín; người học không mở hoặc suy đoán ý nghĩa của chúng. Các từ “chỉ định”, “thực hiện” và “kết quả” dưới đây chỉ đặt tên cho các loại thẻ và ô đánh dấu của bài tập. Chúng không mô tả hoạt động chuyên môn y tế hay hướng dẫn sử dụng trong môi trường thật.

## 2. Tách đúng đối tượng trước khi gán trạng thái

Trong phân tích nghiệp vụ y tế, cùng một ngữ cảnh có thể nhắc đến nhiều loại đối tượng. Nếu dùng một từ “hồ sơ” để thay cho tất cả, người học rất dễ đặt nhãn đúng vào sai chỗ. Trong bài tập này, các khái niệm được phân biệt theo chức năng thông tin, không theo nội dung chuyên môn:

| Loại đối tượng | Câu hỏi thông tin mà nó trả lời | Không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Hồ sơ | Những thông tin nào được gom dưới một phạm vi quản lý? | Mọi thẻ trong phạm vi đều đã hoàn tất hoặc mọi vai trò đều được đọc toàn bộ |
| Lịch hẹn | Có một mốc được sắp xếp hay không? | Đã có lượt, đã có chỉ định hoặc đã có kết quả |
| Lượt khám | Đang xét ngữ cảnh lượt nào? | Tất cả chỉ định thuộc lượt đều có cùng trạng thái |
| Chỉ định | Đang xét thẻ yêu cầu nào và những ô bắt buộc nào của thẻ đó? | Các ô đã hoàn tất chỉ vì thẻ đã tồn tại |
| Kết quả | Có nhãn phiên bản nào đã được duyệt và gắn đúng thẻ? | Những thẻ khác cũng có kết quả hoặc người biết trạng thái được đọc nhãn bên trong |

**LK7** chỉ đóng vai trò mã ngữ cảnh lượt trên giấy. **DV1 và DV2 là hai thẻ chỉ định phân biệt**, cùng được đặt dưới LK7. Không có tên người, ngày sinh, địa chỉ, định danh thật hoặc nội dung hồ sơ thật trong bộ thẻ.

Muốn phát biểu một trạng thái, phải nói rõ chủ thể. “DV1 đã làm” và “bộ gồm DV1, DV2 đã làm” là hai phát biểu khác nhau. “LK7 đã có kết quả” không được dùng làm câu viết tắt nếu chưa định nghĩa rõ đang xét những thẻ nào thuộc LK7.

## 3. Quy ước của bộ thẻ giấy

### 3.1. Thành phần bắt buộc

Bộ đang xét có đúng hai thành viên: DV1 và DV2. Danh sách này được giữ cố định trong từng tình huống để tránh thay đổi mẫu số giữa chừng.

- **DV1** có hai ô bắt buộc, đặt tên **A** và **B**.
- Mỗi ô có một trong ba dấu: **chưa chạm**, **sơ bộ**, **hoàn tất**.
- DV1 chỉ được coi là hoàn tất khi **cả A và B đều mang dấu hoàn tất**.
- **DV2** là một thẻ riêng có ô hoàn tất riêng; dấu của DV1 không thay thế được dấu của DV2.
- Nhãn kết quả chỉ được tính khi đúng thẻ, đúng phiên bản, đã được người duyệt độc lập xác nhận và có đủ bằng chứng về điều kiện đi trước.

Trong bài này, **sơ bộ là đã có tiến triển nhưng chưa hoàn tất**. Đây là quy ước của dữ liệu lớp học, không phải một quy ước áp dụng chung cho mọi nơi.

### 3.2. Hai câu hỏi không được nhập làm một

Đối với mỗi thẻ, người học trả lời riêng:

1. Các ô bắt buộc đã đạt mức nào?
2. Có nhãn kết quả hợp lệ đã được duyệt hay chưa?

Câu trả lời cho câu thứ nhất không tự trả lời câu thứ hai. Hai ô hoàn tất cho phép kết luận “đã làm”; nó không tự sinh ra một nhãn kết quả. Ngược lại, nhìn thấy một nhãn ghi “K1” cũng không cho phép tự bổ sung dấu hoàn tất còn thiếu.

Một bản nháp K1 có thể xuất hiện trong tập giấy của người biên tập. Sự tồn tại của bản nháp không làm thay đổi mức hoàn tất và không được tính là “đã có kết quả”.

## 4. Định nghĩa bốn trạng thái của một thẻ

Bốn nhãn sau là các giá trị riêng trong bài tập. Mỗi giá trị phải có bằng chứng của chính nó; không chọn một nhãn vì “chắc bước tiếp theo đã xảy ra”.

| Trạng thái | Điều kiện của thẻ | Bằng chứng tối thiểu trên giấy | Không đủ để kết luận |
|---|---|---|---|
| **Chưa làm** | Chưa ô bắt buộc nào có tiến triển | Các ô đều mang dấu chưa chạm; không có nhãn kết quả đã duyệt mâu thuẫn với tình trạng này | Chỉ thấy thẻ DV1 tồn tại |
| **Làm một phần** | Có ít nhất một ô có tiến triển nhưng chưa phải tất cả các ô đều hoàn tất | Các dấu cho thấy phần đã tiến triển và phần còn thiếu | Chỉ A sơ bộ rồi bỏ qua B |
| **Đã làm** | Tất cả các ô bắt buộc đã hoàn tất, nhưng chưa có nhãn kết quả hợp lệ đã duyệt | Đủ dấu hoàn tất, đồng thời phân biệt rõ chưa có nhãn đã duyệt với nhãn còn là bản nháp | Có bản nháp K1 hoặc có người nói miệng rằng sẽ duyệt |
| **Đã có kết quả** | Tất cả các ô bắt buộc đã hoàn tất và có ít nhất một phiên bản kết quả hợp lệ đã duyệt của chính thẻ đó | Dấu hoàn tất và nhãn phiên bản kèm ghi nhận người duyệt độc lập | Nhãn của DV2, bản nháp hoặc nhãn chưa đối chiếu đủ bằng chứng |

Với DV1, ba trường hợp dễ nhầm cần được đọc nguyên vẹn:

- **A sơ bộ, B chưa chạm:** làm một phần, không phải đã làm.
- **A hoàn tất, B sơ bộ:** vẫn làm một phần, vì B chưa hoàn tất.
- **A hoàn tất, B hoàn tất, K1 còn nháp:** đã làm, chưa phải đã có kết quả.

Các ô A và B là ô ký hiệu, không có trọng số. Vì vậy không có chuyện A “quan trọng hơn” để bù cho B, cũng không suy ra tỷ lệ phần trăm hoàn tất từ số lượng dấu. Nhãn trạng thái trả lời điều kiện đã thỏa hay chưa, không đo thời lượng hoặc giá trị chuyên môn.

## 5. Tính trạng thái của cả bộ DV1 và DV2

Trước khi gộp, phải biết danh sách thành viên của bộ và trạng thái có căn cứ của từng thẻ. Không dùng quy tắc “lấy trạng thái mới nhất nhìn thấy” hoặc “thẻ nào tiến xa nhất thì cả bộ theo thẻ đó”.

Quy ước gộp của bài tập như sau:

| Trạng thái của bộ | Điều kiện trên toàn bộ hai thẻ |
|---|---|
| **Chưa làm** | DV1 và DV2 đều chưa có tiến triển |
| **Làm một phần** | Có tiến triển ở ít nhất một thẻ nhưng chưa phải mọi thẻ đều hoàn tất |
| **Đã làm** | Mọi thẻ đều hoàn tất, nhưng chưa phải mọi thẻ đều có nhãn kết quả hợp lệ đã duyệt |
| **Đã có kết quả** | Mọi thẻ đều hoàn tất và mỗi thẻ đều có nhãn kết quả hợp lệ đã duyệt của chính nó |

Quy ước này cố ý tách **mức hoàn tất của toàn bộ** khỏi **mức sẵn có của kết quả**. Ví dụ, DV1 có K1 đã duyệt nhưng DV2 chưa chạm thì bộ vẫn là “làm một phần”. Điều đó không xóa sự thật DV1 đã có K1.

Nếu DV1 và DV2 đều hoàn tất nhưng chỉ DV1 có nhãn đã duyệt, bộ được ghi “đã làm”, kèm chi tiết “một trong hai thẻ có nhãn kết quả đã duyệt”. Không đổi thành “đã có kết quả” chỉ vì đã có ít nhất một nhãn. Chi tiết bổ trợ giúp người đọc hiểu phần còn thiếu nhưng không tạo thêm một giá trị trạng thái thứ năm.

Trong trường hợp mở rộng bài tập sang một danh sách thành viên khác, phải công bố danh sách đó trước khi tính. Bài này không tự thêm, bớt hoặc hủy thẻ trong quá trình đối chiếu.

Sơ đồ sau là **cây đọc bằng chứng trên giấy**, không phải trình tự tác nghiệp. Phạm vi một thẻ thì xét các ô của thẻ đó; phạm vi cả bộ thì xét đủ DV1 và DV2. Nhánh thiếu bằng chứng không tạo trạng thái nghiệp vụ mới.

```mermaid
flowchart TD
    P["Chọn phạm vi: DV1, DV2 hoặc bộ DV1 và DV2"] --> E{"Bằng chứng đủ và nhất quán?"}
    E -->|Không| U["Ghi giới hạn xác nhận; không đoán trạng thái"]
    E -->|Có| T{"Có ô bắt buộc nào có tiến triển?"}
    T -->|Không| N["Chưa làm"]
    T -->|Có| C{"Mọi ô bắt buộc trong phạm vi đã hoàn tất?"}
    C -->|Không| F["Làm một phần"]
    C -->|Có| V{"Mỗi thẻ trong phạm vi có nhãn đã duyệt hợp lệ?"}
    V -->|Không| D["Đã làm"]
    V -->|Có| R["Đã có kết quả"]
```

## 6. Bốn tình huống độc lập để đối chiếu

Mỗi dòng dưới đây là **một tình huống giấy độc lập**, không phải bốn dòng được cộng dồn. Ký hiệu “đủ” trong cột DV2 chỉ có nghĩa ô bắt buộc của riêng DV2 đã hoàn tất.

| Tình huống | DV1: A | DV1: B | Nhãn của DV1 | DV2 | Trạng thái của bộ | Lý do quyết định |
|---|---|---|---|---|---|---|
| Bộ chưa làm | Chưa chạm | Chưa chạm | Không có | Chưa chạm, không có nhãn | Chưa làm | Không thẻ nào có tiến triển |
| Bộ làm một phần | Sơ bộ | Chưa chạm | Không có nhãn đã duyệt | Chưa chạm, không có nhãn | Làm một phần | A đã có tiến triển nhưng A và B chưa cùng hoàn tất |
| Bộ đã làm | Hoàn tất | Hoàn tất | K1 còn là bản nháp | Đủ, chưa có nhãn đã duyệt | Đã làm | Mọi ô bắt buộc đã hoàn tất; nháp không phải bản đã duyệt |
| Bộ đã có kết quả | Hoàn tất | Hoàn tất | K1 đã duyệt đúng DV1 | Đủ, có nhãn riêng đã duyệt đúng DV2 | Đã có kết quả | Cả hai thẻ đều đủ điều kiện, không dùng chung nhãn |

Nhãn riêng của DV2 không cần có nội dung hoặc mã phiên bản trong bài. Chỉ cần biết đó là một nhãn niêm kín độc lập và có ghi nhận duyệt đúng DV2. K1 không được dùng đồng thời làm bằng chứng cho hai thẻ.

Một tình huống ranh giới quan trọng là **DV1 đã có kết quả, DV2 chưa làm**. Trạng thái riêng của DV1 vẫn là “đã có kết quả”, còn trạng thái bộ là “làm một phần”. Hai nhãn không mâu thuẫn vì chúng có hai phạm vi khác nhau.

## 7. Bản nháp, K1 đã duyệt và K2 đã duyệt

Trong nhánh này, K1 và K2 là **hai nhãn phiên bản của DV1**. K2 không phải là DV2 và không chứng minh bất kỳ điều gì cho DV2.

### 7.1. Điều kiện để tính K1

Trước khi K1 được duyệt, bằng chứng phải cho thấy cả A và B đã hoàn tất. Người biên tập được sửa giấy nháp K1 nhưng không tự xác nhận bản mình vừa sửa là bản đã duyệt. Người duyệt độc lập đối chiếu đúng DV1, đủ hai dấu hoàn tất và đúng bản nhãn cần duyệt.

Nếu thiếu dấu hoàn tất của B, vấn đề không được giải quyết bằng việc gọi A sơ bộ là hoàn tất. Nếu thiếu ghi nhận duyệt, cũng không được đổi tên bản nháp thành bản đã duyệt chỉ để đủ một dòng trong bảng.

### 7.2. Khi về sau có K2

Giả sử K1 đã được duyệt hợp lệ. Về sau, người biên tập lập một nhãn nháp K2 và một người duyệt độc lập duyệt K2 theo bằng chứng đầy đủ. Quy ước của nhánh này là K2 trở thành phiên bản được chỉ định dùng hiện tại sau lần duyệt riêng đó.

Việc này không làm K1 biến mất. Tập giấy lưu tối thiểu:

| Thông tin lưu | Ý nghĩa trong bài tập |
|---|---|
| K1 thuộc DV1, đã duyệt | Giữ nguyên chứng cứ về phiên bản trước |
| K2 thuộc DV1, đã duyệt riêng | Không kế thừa sự phê duyệt của K1 |
| Liên hệ K2 tiếp nối K1 | Có thể truy nguyên vì sao nhãn hiện tại khác nhãn trước |
| Ghi nhận phiên bản hiện tại là K2 | Tránh nhầm bản lịch sử với bản đang được chỉ định dùng |

Trong lúc K2 còn nháp, K1 đã duyệt vẫn được giữ và trạng thái “đã có kết quả” của DV1 vẫn có căn cứ. Sau khi K2 được duyệt riêng, trạng thái này cũng không trở thành “hai kết quả hoàn tất hơn một kết quả”; chỉ thông tin phiên bản hiện tại thay đổi.

Không tẩy tên K1, không ghi đè ngày/điểm thứ tự duyệt của K1 bằng dữ kiện K2 và không chuyển dấu duyệt giữa hai nhãn. Việc được biết có K2 không đồng nghĩa được đọc tập giấy lưu K1 hoặc nội dung nhãn niêm kín.

## 8. Phân quyền trong chính bài tập giấy

Quyền được đặt theo hành động và phạm vi, không theo việc một người đang cầm tập giấy nào.

| Vai trò lớp học | Được làm trong phạm vi bài tập | Không mặc nhiên được làm |
|---|---|---|
| Người đóng vai tiếp nhận | Xem nhãn trạng thái tóm tắt của phạm vi được giao | Xem nội dung kết quả, dấu chi tiết A/B, toàn bộ hồ sơ hoặc lịch sử phiên bản |
| Người biên tập | Sửa phần giấy nháp được phân công | Sửa bản đã duyệt, tự duyệt nháp của mình hoặc mở rộng quyền xem hồ sơ |
| Người duyệt độc lập | Xem phần bằng chứng cần thiết đã được cho phép; duyệt đúng bản nháp được giao | Tự có quyền đọc toàn bộ hồ sơ hoặc duyệt thay cho một thẻ khác |
| Người được cho phép xem toàn bộ hồ sơ | Xem đúng tập hồ sơ và phạm vi đã được cho phép riêng | Tự có quyền sửa nháp, duyệt nhãn hoặc chia sẻ tập giấy cho vai trò khác |

Quyền xem toàn bộ hồ sơ là **một sự cho phép riêng**. Nó không được suy ra từ vai trò tiếp nhận, biên tập hay duyệt. Ngược lại, quyền xem rộng hơn cũng không tự bao gồm quyền sửa hoặc duyệt.

Đối với người đóng vai tiếp nhận, câu trả lời có thể chỉ là “DV1: làm một phần”. Không cần đưa cả bảng A/B hoặc nhãn K1 để chứng minh với người không có quyền xem phần đó. Việc đối chiếu chi tiết thuộc vai trò được giao quyền thích hợp trong lớp.

Bài này không gắn số tiền hay nghĩa vụ chi trả cho các trạng thái. “Đã làm” hoặc “đã có kết quả” tự nó không chứng minh bên nào phải chịu một khoản tiền; nếu học một bài tài chính riêng, phải có dữ kiện riêng cho câu hỏi đó.

## 9. Trường hợp thẻ giấy đến không theo số thứ tự

Đây là một nhánh riêng chỉ xét DV1. Số trên thẻ cho biết thứ tự bằng chứng của tình huống lớp học, **không phải** thứ tự người học nhận được giấy.

Nội dung bộ bằng chứng được quy định trước:

- **Thẻ số 1:** DV1 có A sơ bộ, B chưa chạm.
- **Thẻ số 2:** DV1 có A hoàn tất và B hoàn tất; chưa có nhãn kết quả đã duyệt ở điểm này.
- **Thẻ số 3:** K1 của DV1 được người duyệt độc lập xác nhận sau điều kiện hoàn tất trên thẻ số 2; nhãn kết quả vẫn niêm kín.

Người học nhận giấy theo thứ tự **1, 3, 3, 2**. Hai bản thẻ số 3 có nội dung giống nhau và cùng biểu thị một ghi nhận, không phải hai lần duyệt.

| Giấy vừa nhận | Nhận định có căn cứ ở thời điểm nhận giấy |
|---|---|
| 1 | Đủ bằng chứng cho DV1 làm một phần |
| 3 lần đầu | Đã có một tờ ghi nhận K1, nhưng chưa đủ bộ bằng chứng để xác nhận điều kiện đi trước; chưa nâng trạng thái |
| 3 lặp lại | Không có bằng chứng mới, không có phiên bản mới và không được tự lấp chỗ thiếu thẻ số 2 |
| 2 | Bộ bằng chứng đã đủ để đọc theo thứ tự 1, 2, 3; xác nhận hai ô hoàn tất trước khi K1 được duyệt |

**Sau khi bằng chứng đã đầy đủ, ghi đúng một lần đính chính trong lớp từ “làm một phần” sang “đã có kết quả”, nêu căn cứ là thẻ 2 và thẻ 3; giữ lại ghi nhận trước đó.** Không trình bày trạng thái “đã làm” như một kết luận đã được công bố ở khoảng giữa nếu người học chưa từng có đủ giấy để công bố nó.

Nhánh này chỉ yêu cầu đối chiếu thẻ giấy. Không suy từ thứ tự nhận giấy ra thứ tự xảy ra của các điều kiện, không nhân đôi K1 vì nhận hai bản thẻ số 3 và không dùng dữ kiện của DV1 để nâng trạng thái DV2.

## 10. Thiếu dữ kiện không phải là trạng thái nghiệp vụ thứ năm

Có bốn nhãn trạng thái nhưng không có nghĩa mọi tập giấy đang cầm đều đủ để chọn một nhãn. “Chưa biết” là nhận định về độ đầy đủ của bằng chứng, không đồng nghĩa “chưa làm”.

Ví dụ:

| Tập giấy đang có | Điều chưa thể kết luận | Cách ghi nhận trong bài tập |
|---|---|---|
| Chỉ có tên DV1, không có dấu A/B | DV1 chưa làm hay đã tiến triển | Chưa đủ dữ kiện phân loại; không tự điền dấu chưa chạm |
| Có K1 ghi đã duyệt nhưng thiếu bằng chứng hoàn tất | Các điều kiện cho “đã có kết quả” đã được xác nhận đầy đủ | Tách nhãn quan sát được khỏi kết luận đã kiểm chứng |
| Có bản nháp K2, K1 đã duyệt hợp lệ | K2 đã trở thành bản hiện tại hay chưa | Giữ K1 là căn cứ hiện có; không coi nháp K2 là phiên bản đã duyệt |
| DV1 đủ dữ kiện, DV2 không có dấu | Cả bộ đang ở trạng thái nào | Chỉ phát biểu điều đã biết của DV1; chưa gộp cả bộ |

Khi có bằng chứng trái nhau, người học ghi rõ chỗ bất nhất để người duyệt độc lập xem xét, không tự chọn tờ “trông mới hơn”. Nếu cần một nhãn tóm tắt trong lúc chưa đủ giấy, chỉ giữ nhãn đã được chứng minh trước đó cùng ghi chú về giới hạn xác nhận; nếu chưa từng có nhãn có căn cứ, để trống phần phân loại thay vì đoán.

## Sản phẩm mẫu: Phiếu kết luận cho một bộ đã làm

**Đầu vào độc lập:** Trong LK7, bộ có đúng DV1 và DV2. DV1 có A hoàn tất, B hoàn tất và nhãn K1 còn nháp; DV2 có ô riêng hoàn tất nhưng chưa có nhãn đã duyệt. Các dấu được ghi đầy đủ, không mâu thuẫn. Nhãn vẫn niêm kín. Đây là tình huống “bộ đã làm” ở mục 6, không nối tiếp hoặc cộng dồn với ba tình huống khác.

**Đầu ra hoàn chỉnh trên giấy:**

| Phạm vi kết luận | Căn cứ đối chiếu | Kết luận | Giới hạn phải giữ |
|---|---|---|---|
| DV1 | A và B hoàn tất; K1 chỉ là nháp | Đã làm | Chưa tính K1 là nhãn đã duyệt |
| DV2 | Ô riêng hoàn tất; chưa có nhãn đã duyệt | Đã làm | Không lấy K1 của DV1 bù vào |
| Bộ DV1, DV2 trong LK7 | Mọi ô bắt buộc của hai thẻ hoàn tất; chưa đủ nhãn đã duyệt cho từng thẻ | Đã làm | Không gọi toàn bộ LK7 “đã có kết quả” |

Phần đối chiếu chi tiết của phiếu chỉ dành cho vai trò được cho phép xem bằng chứng đó trong lớp. Phần giấy dành cho vai tiếp nhận chỉ ghi **“Bộ DV1, DV2 trong LK7: đã làm”**; không chép A/B, nháp K1 hoặc lịch sử phiên bản sang phần này. Người biên tập chỉ sửa nháp được giao; người duyệt là một người khác và chỉ xem bằng chứng cần thiết đã được cho phép. Quyền xem toàn bộ hồ sơ vẫn phải được cho phép riêng, không phát sinh từ việc lập phiếu.

**Tiêu chí chấp nhận của phiếu:**

| Cho trước | Khi đối chiếu trên giấy | Kết luận phải đạt |
|---|---|---|
| A và B hoàn tất, K1 còn nháp | Phân loại DV1 | Ghi “đã làm”, không ghi “đã có kết quả” |
| DV2 có dấu hoàn tất riêng nhưng chưa có nhãn đã duyệt | Phân loại DV2 và cả bộ | Cả hai vẫn là “đã làm”; K1 không thuộc DV2 |
| Vai tiếp nhận chỉ được xem trạng thái tóm tắt | Chọn phần giấy cho vai đó | Chỉ có phạm vi và nhãn trạng thái, không kèm bằng chứng chi tiết |
| Thiếu dấu hoàn tất của DV2 trong tập giấy đang xét | Rà lại khả năng gộp bộ | Chưa kết luận trạng thái bộ; giữ kết luận có căn cứ của riêng DV1 |

**Ba điểm phân tích thiết kế:**

1. Tách ba dòng phạm vi để người đọc không lấy sự thật của DV1 làm sự thật của cả bộ. Tên LK7 chỉ xác định ngữ cảnh, không cung cấp thêm bằng chứng hoàn tất.
2. Ghi riêng mức hoàn tất và tình trạng duyệt để nháp K1 không làm nhãn trạng thái tiến xa hơn căn cứ. Cả A và B phải hoàn tất; A sơ bộ không thay cho điều kiện này.
3. Tách phần đối chiếu khỏi phần trạng thái tóm tắt để quyền đọc một nhãn không mở thành quyền xem toàn bộ hồ sơ. Vai biên tập, vai duyệt độc lập và quyền xem rộng hơn vẫn được xét riêng.

**Nhánh ngoại lệ:** Nếu không có dấu của DV2, không tự điền “chưa chạm” và cũng không suy ra “hoàn tất” từ DV1. Phiếu ghi “chưa đủ dữ kiện gộp bộ, thiếu dấu của DV2”; đây là ghi chú về bằng chứng, không phải nhãn trạng thái thứ năm. Nếu trước đó đã có một kết luận bộ có căn cứ thì giữ kết luận ấy cùng giới hạn xác nhận, không tự nâng trạng thái. Không thực hiện thao tác hay gửi thông tin nào ra ngoài bài tập giấy.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân và hệ quả trong bài tập | Cách sửa cụ thể |
|---|---|---|
| “A đã có dấu nên DV1 đã làm” | A có thể chỉ sơ bộ; bỏ qua B làm trạng thái bị nâng khi điều kiện bắt buộc còn thiếu | Nêu riêng A/B: A sơ bộ, B chưa chạm → làm một phần; chỉ cả hai hoàn tất mới đủ điều kiện đã làm |
| “Có nhãn K1 tức là đã có kết quả” | Lẫn nháp với duyệt và bỏ qua điều kiện đi trước, khiến kết luận không có đủ căn cứ | Chỉ tính đúng phiên bản đã duyệt với bằng chứng đầy đủ; K1 nháp cùng hai ô hoàn tất → đã làm |
| “DV1 có K1 nên LK7 xong” | Bỏ qua DV2 và phạm vi của từ “xong”, khiến nhãn của một thẻ bị dùng cho cả bộ | Gọi tên DV1 hoặc bộ DV1, DV2; DV1 có K1 hợp lệ nhưng DV2 chưa chạm → bộ làm một phần |
| “Hai tờ số 3 nghĩa là hai kết quả” | Đếm bản giấy lặp thành phiên bản mới, làm sai số phiên bản và không giải quyết bằng chứng còn thiếu | Nhận diện cùng ghi nhận; hai bản số 3 giống nhau vẫn chỉ thể hiện một lần duyệt K1 |
| “K2 xuất hiện thì bỏ K1” | Nhầm thay bản hiện tại với xóa lịch sử, khiến không còn truy nguyên được phiên bản trước | Giữ K1, ghi nhận duyệt K2 riêng và chỉ rõ bản hiện tại; K2 còn nháp thì chưa thay K1 |
| “Người biên tập hiểu nội dung nên có thể tự duyệt” | Gộp hai vai trò, làm mất điều kiện duyệt độc lập của bộ thẻ | Để người khác được giao vai duyệt đối chiếu đúng bản nháp và bằng chứng được phép xem |
| “Được xem trạng thái thì được xem toàn bộ hồ sơ” | Nhầm quyền đọc một nhãn với mọi quyền đọc, khiến phần chi tiết vượt phạm vi được cho phép | Vai tiếp nhận chỉ xem trạng thái; chỉ vai được cho phép riêng mới xem đúng tập hồ sơ trong phạm vi đó |

## Bài thực hành

Mỗi bài là một tập giấy độc lập, trừ các thời điểm được nêu rõ trong chính bài đó. Không dùng dữ kiện của bài khác để lấp chỗ trống. Chỉ viết đáp án trên giấy, không mở nhãn niêm kín.

### Bài 1. Nhận diện trạng thái ban đầu

Đầu vào: Bộ trong LK7 gồm DV1 và DV2; DV1 có A chưa chạm, B chưa chạm; DV2 có ô riêng chưa chạm. Không có bản nháp hoặc nhãn đã duyệt nào. Đầu ra: lập ba dòng cho DV1, DV2 và bộ, mỗi dòng có trạng thái và một căn cứ; giải thích vì sao sự tồn tại của LK7 không làm thay đổi kết luận.

### Bài 2. Phân biệt sơ bộ với hoàn tất

Đầu vào: DV1 có A sơ bộ, B chưa chạm và một nhãn K1 còn nháp. DV2 có ô riêng chưa chạm, không có nhãn. Đầu ra: phân loại DV1 và cả bộ; nêu hai căn cứ còn thiếu để DV1 có thể được xác nhận “đã có kết quả”. Không suy nội dung của A, B hoặc K1.

### Bài 3. Ranh giới giữa đã làm và đã có kết quả

Đầu vào là hai ảnh chụp giấy độc lập, không phải hai bước nối tiếp: (a) DV1 có A/B hoàn tất và K1 nháp; DV2 hoàn tất, chưa có nhãn đã duyệt; (b) DV1 có A/B hoàn tất và K1 được duyệt độc lập sau khi đủ hai dấu; DV2 hoàn tất, có nhãn riêng được duyệt đúng DV2 với bằng chứng đầy đủ. Đầu ra: lập bảng trạng thái bộ cho hai ảnh chụp và chỉ ra căn cứ khiến chúng khác nhau; giải thích vì sao nhãn DV2 phải độc lập với K1.

### Bài 4. Giữ phiên bản và ranh giới vai trò

Đầu vào chỉ xét DV1: A/B hoàn tất, K1 đã được duyệt độc lập hợp lệ. Ở thời điểm thứ nhất K2 còn nháp; về sau K2 được một người khác với người biên tập duyệt riêng trên bằng chứng đầy đủ và được chỉ định hiện tại. Vai tiếp nhận chỉ được xem trạng thái; vai biên tập chỉ được sửa nháp được giao; vai duyệt chỉ được xem phần bằng chứng cần thiết; một vai khác được cho phép riêng xem toàn bộ hồ sơ trong phạm vi bài. Đầu ra: ghi trạng thái DV1 và phiên bản hiện tại ở hai thời điểm; liệt kê thông tin K1 phải giữ; nêu một giới hạn quyền của mỗi vai trong bốn vai. Không suy gì về DV2.

### Bài 5. Đối chiếu giấy đến lệch thứ tự

Đầu vào chỉ xét DV1: thẻ 1 ghi A sơ bộ/B chưa chạm; thẻ 2 ghi A/B hoàn tất; thẻ 3 ghi K1 được duyệt độc lập sau điều kiện thẻ 2. Thứ tự nhận là 1, 3, 3, 2; hai bản 3 giống hệt và cùng một ghi nhận, không có dữ kiện khác. Đầu ra: lập bốn dòng nhận định theo thứ tự nhận giấy, nêu bằng chứng thiếu ở mỗi dòng; ghi số lần đính chính trong lớp khi đủ căn cứ và phần ghi nhận cũ cần giữ. Không thêm kết luận trung gian chưa từng đủ bằng chứng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **DV1: chưa làm** vì cả A/B chưa chạm; **DV2: chưa làm** vì ô riêng chưa chạm; **bộ: chưa làm** vì không thành viên nào có tiến triển. LK7 chỉ cho biết ngữ cảnh, không phải dấu hoàn tất của một thẻ.
2. **DV1 và bộ đều làm một phần.** A sơ bộ có tiến triển nhưng B chưa chạm; nháp K1 không phải bằng chứng đã duyệt. Còn thiếu xác nhận cả A/B hoàn tất và xác nhận K1 được người duyệt độc lập duyệt đúng DV1 sau điều kiện đó. Không chỉ bổ sung dấu cho B rồi bỏ qua việc A vẫn sơ bộ.
3. Ảnh (a): **bộ đã làm**, vì các ô đều hoàn tất nhưng không đủ nhãn đã duyệt cho từng thẻ. Ảnh (b): **bộ đã có kết quả**, vì mọi thẻ đều có bằng chứng hoàn tất và nhãn riêng đã duyệt hợp lệ. Nhãn của DV2 không dùng lại K1, vì K1 gắn với DV1; không cộng hai ảnh để tạo một bộ bằng chứng mới.
4. Thời điểm thứ nhất: **DV1 đã có kết quả, bản hiện tại K1**; nháp K2 chưa thay căn cứ đã duyệt. Thời điểm sau: **DV1 vẫn đã có kết quả, bản hiện tại K2**. Giữ K1 thuộc DV1, ghi nhận duyệt cũ và liên hệ K2 tiếp nối K1; lần duyệt K2 phải có ghi nhận riêng. Tiếp nhận không xem chi tiết A/B; biên tập không tự duyệt; người duyệt không mặc nhiên xem toàn bộ hồ sơ; người có quyền xem toàn bộ không mặc nhiên được sửa hay duyệt. Các quyền đó khác nhau về hành động và phạm vi, không phải các bậc quyền tự kế thừa nhau.
5. Nhận 1: đủ căn cứ **làm một phần**. Nhận 3 lần đầu: thiếu thẻ 2, chưa xác nhận đủ điều kiện cho K1, giữ kết luận có căn cứ kèm giới hạn. Nhận 3 lặp: vẫn thiếu thẻ 2, không có phiên bản hay lần duyệt mới. Nhận 2: đủ bộ bằng chứng 1, 2, 3, xác nhận A/B hoàn tất trước lần duyệt K1. Ghi **một lần đính chính trong lớp** sang đã có kết quả, căn cứ thẻ 2 và 3, giữ nhận định trước đó và lý do khi ấy chưa đủ giấy. Không chèn một lần công bố “đã làm” trong khoảng chưa từng có đủ bằng chứng, không gửi bất kỳ thông tin nào ra ngoài bài tập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sự tồn tại của một thẻ chỉ định không đủ chứng minh thẻ đó đã làm?
2. Vì sao quy tắc lấy trạng thái cao nhất của một thẻ không phù hợp với cả bộ?
3. Một tập giấy không có dấu A/B khác gì tập có cả hai dấu “chưa chạm”?
4. Vì sao giữ K1 sau khi K2 được duyệt không làm trạng thái “đã có kết quả” có thêm một mức cao hơn?
5. Vì sao không được suy phần trăm hoàn tất từ A sơ bộ và B chưa chạm?
6. Người duyệt độc lập cần có bằng chứng liên quan; điều đó có làm họ tự có quyền xem toàn bộ hồ sơ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thẻ chỉ xác định đối tượng yêu cầu đang được xét. Phải có dấu của mọi ô bắt buộc mới xác định được mức hoàn tất; không lấy sự tồn tại của yêu cầu thay bằng chứng hoàn tất.
2. Bộ cần điều kiện của tất cả thành viên đã xác định. Một thẻ có kết quả không bù cho thành viên chưa chạm, nên lấy mức cao nhất sẽ che phần chưa hoàn tất.
3. Không có dấu là thiếu dữ kiện; hai dấu chưa chạm là bằng chứng cụ thể cho chưa có tiến triển ở DV1 khi không có bằng chứng mâu thuẫn. Chỉ trường hợp sau mới đủ căn cứ phân loại “chưa làm”.
4. K1 và K2 là phiên bản của cùng DV1. Giữ K1 phục vụ truy nguyên; phê duyệt K2 riêng làm đổi phiên bản hiện tại, không tạo giá trị trạng thái thứ năm hoặc làm mức hoàn tất cao hơn.
5. Các dấu là giá trị định tính và không có trọng số hay thang phần trăm được định nghĩa. Chỉ có thể kết luận làm một phần, không tự gán 50% hoặc tỷ lệ khác.
6. Không. Quyền duyệt giới hạn ở bản nháp và bằng chứng cần thiết đã được cho phép; quyền xem toàn bộ hồ sơ phải có sự cho phép riêng và cũng không tự bao gồm quyền sửa, duyệt.

</details>

## Checklist nghiệm thu

- [ ] Giữ LK7 là mã ngữ cảnh và xác định rõ phạm vi DV1, DV2 hay cả bộ trong mỗi kết luận.
- [ ] Có đủ bốn tình huống độc lập; không cộng dồn bằng chứng giữa các tình huống.
- [ ] Kết luận A sơ bộ/B chưa chạm là làm một phần, không phải đã làm.
- [ ] Chỉ ghi DV1 hoàn tất khi cả A và B hoàn tất; không bù dấu bằng trọng số hoặc tỷ lệ tự đặt.
- [ ] Chỉ tính nhãn đã duyệt đúng thẻ, đúng phiên bản và có bằng chứng hoàn tất đi trước; nháp không được tính.
- [ ] Đối chiếu riêng DV2 trước khi gộp bộ; không dùng K1 của DV1 làm nhãn DV2.
- [ ] Giữ K1, lần duyệt K1 và liên hệ phiên bản khi K2 được duyệt riêng; nháp K2 chưa thay bản hiện tại.
- [ ] Tách phần trạng thái cho vai tiếp nhận khỏi phần bằng chứng chi tiết và quyền xem toàn bộ được cho phép riêng.
- [ ] Người biên tập và người duyệt bản nháp là hai người khác nhau; quyền xem rộng không tự bao gồm quyền sửa hoặc duyệt.
- [ ] Với giấy 1, 3, 3, 2, chỉ xác nhận khi đủ bằng chứng; bản 3 lặp không tạo ghi nhận mới, phần đính chính trong lớp giữ lại nhận định cũ.
- [ ] Phân biệt thiếu dữ kiện với chưa làm; không mở nhãn niêm kín, thêm nội dung chuyên môn hoặc thực hiện hoạt động ngoài bài tập giấy.

## 11. Kết luận cần giữ lại

Một câu phân loại tốt phải có đủ **đúng đối tượng, đúng phạm vi, đúng bằng chứng và đúng phiên bản**. Với DV1, A sơ bộ trong khi B chưa chạm chỉ chứng minh làm một phần. Hai ô đều hoàn tất mới đủ điều kiện “đã làm”; nhãn K1 được duyệt độc lập trên cơ sở đầy đủ mới cho phép “đã có kết quả”.

Đối với bộ DV1 và DV2, không lấy mức cao nhất của một thẻ làm mức của cả bộ. Đối với phiên bản, K2 được duyệt riêng không xóa lịch sử K1. Đối với quyền xem, nhãn trạng thái không mở rộng thành quyền đọc toàn bộ hồ sơ. Những ranh giới đó là trọng tâm của việc thiết kế dữ liệu thực hành nhất quán trong bài này.

## Tài liệu tham khảo

Bốn nhãn tiếng Việt, điều kiện A/B, quy tắc gộp bộ và phân vai độc lập ở đây là **quy ước của bài tập giấy**, không phải bộ mã FHIR hoặc một quy trình áp dụng thật. Các nguồn chính thống dưới đây chỉ dùng để tra cứu khái niệm liên quan, không để chuyển bài này thành hướng dẫn triển khai.

1. [HL7 FHIR R4 — Workflow, mục Workflow Resource Patterns](https://hl7.org/fhir/R4/workflow.html): Tra cứu sự phân biệt giữa yêu cầu và sự việc đã được ghi nhận, cùng quan hệ giữa các đối tượng; hỗ trợ việc không đồng nhất có thẻ yêu cầu với đã hoàn tất.
2. [HL7 FHIR R4 — Provenance, mục Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): Tra cứu nguồn gốc, người tham gia và liên hệ đến đúng phiên bản, kể cả phiên bản cũ; hỗ trợ lập luận giữ bằng chứng K1 khi có K2.
3. [HL7 FHIR R4 — Security, phần Authorization/Access Control và Audit](https://hl7.org/fhir/R4/security.html): Tra cứu khái niệm quyền truy cập và lịch sử thông tin; chỉ đối chiếu ranh giới quyền xem trong bài, không thực hành cấu hình hoặc kiểm thử.
