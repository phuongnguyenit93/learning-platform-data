# Liên kết sáng kiến thay đổi với mục tiêu chiến lược

Một sáng kiến có thể hữu ích cho một nhóm nhưng chưa chắc đáng ưu tiên ở cấp tổ chức. “Xây bảng điều khiển” hoặc “tự động phân luồng” mô tả việc định làm; chúng chưa giải thích vì sao việc đó quan trọng, kết quả nào phải thay đổi và tổ chức sẽ biết bằng cách nào.

BA giúp nối sáng kiến với mục tiêu chiến lược qua một chuỗi lập luận có bằng chứng. Chuỗi này làm rõ cơ chế tạo giá trị, giới hạn, phụ thuộc và điều cần kiểm chứng. Nó cũng giúp nhận ra những công việc được gắn nhãn “chiến lược” nhưng chưa có đóng góp cụ thể.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt định hướng chiến lược, mục tiêu, kết quả, sáng kiến và đầu ra.
- Lập bản đồ đóng góp từ một sáng kiến đến kết quả tổ chức cần đạt.
- Xác định giả định, điều kiện bảo vệ và phụ thuộc trong chuỗi tạo giá trị.
- So sánh các sáng kiến theo cùng mục tiêu mà không đánh đồng điểm số với bằng chứng.
- Theo dõi giá trị sau thay đổi và đề xuất điều chỉnh khi kết quả không như kỳ vọng.

## 1. Đặt các khái niệm vào đúng cấp

| Cấp | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Định hướng chiến lược | Tổ chức muốn phát triển hoặc vận hành theo hướng nào? | Tăng khả năng đáp ứng của dịch vụ nội bộ đồng thời giữ kiểm soát thẩm quyền. |
| Mục tiêu cần đạt | Trạng thái cụ thể nào cần thay đổi trong phạm vi và thời gian xác định? | Giảm chờ duyệt ở đơn vị A trong đợt thử nghiệm, giữ việc phân công đúng cấp. |
| Kết quả nghiệp vụ | Hoạt động thực tế thay đổi thế nào? | Phiếu đủ điều kiện chờ ít hơn và ít bị phân sai hơn. |
| Sáng kiến | Nhóm thay đổi có tổ chức nào có thể góp phần tạo kết quả? | Chuẩn hóa đầu vào, áp dụng quy tắc phân cấp và theo dõi hàng chờ. |
| Năng lực hoặc hành vi cần có | Tổ chức hoặc hệ thống phải làm được điều gì? | Chỉ phân cấp sau khi số tiền hợp lệ và đủ chứng từ. |
| Đầu ra | Nhóm bàn giao những gì? | Biểu mẫu, cấu hình quy tắc, dữ liệu sự kiện, hướng dẫn vận hành. |
| Phép đo | Bằng chứng nào cho biết mức đạt kết quả? | Thời gian chờ, tỷ lệ sai cấp, lỗi lọt đầu vào và công sức vận hành. |

Một tên dự án có thể bao gồm nhiều sáng kiến nhỏ; một kết quả có thể cần nhiều thay đổi phối hợp. Không cần áp cách đặt tên giống nhau cho mọi tổ chức, nhưng cần thống nhất ý nghĩa để tránh nói chuyện ở các cấp khác nhau.

Hoàn thành đầu ra không tự chứng minh mục tiêu chiến lược đã đạt. Có báo cáo hàng chờ là có thêm thông tin; thời gian chờ chỉ giảm nếu thông tin dẫn đến hành động hoặc có thay đổi khác giải quyết nguyên nhân chậm.

## 2. Làm rõ mục tiêu trước khi nối sáng kiến

Câu “nâng cao trải nghiệm” có thể dẫn đến nhiều cách hiểu. BA cần hỏi:

- Trải nghiệm của nhóm nào, trong việc gì?
- Hiện trạng có bằng chứng nào cho thấy cần thay đổi?
- Tổ chức muốn cải thiện điều gì trước và vì sao?
- Mức đạt, phạm vi, thời hạn và người chịu trách nhiệm là gì?
- Có giới hạn nào không được vi phạm khi cải thiện?
- Ai có quyền xác nhận mục tiêu và các đánh đổi?

Một mục tiêu đủ dùng cho phân tích nên có đối tượng, kết quả, phép đo, mức nền hoặc kế hoạch lấy mức nền, mức mong muốn, thời hạn và trách nhiệm. Không tự điền các con số còn thiếu như thể đó là cam kết đã được phê duyệt.

Có thể dùng mẫu:

```text
Trong [thời gian], tại [phạm vi], cải thiện [kết quả]
từ [mức nền và nguồn] đến [mức mục tiêu],
đo bằng [định nghĩa chỉ số],
đồng thời giữ [điều kiện bảo vệ].
Người có quyền xác nhận mục tiêu: [...]
Người chịu trách nhiệm theo dõi kết quả: [...]
```

Nếu chưa có mức nền, ghi công việc và thời điểm lấy dữ liệu. Nếu mức mục tiêu mới là đề xuất, ghi rõ để người đọc không hiểu nhầm là quyết định đã được xác nhận.

## 3. Lập chuỗi đóng góp có cơ chế

```mermaid
flowchart LR
    A[Định hướng chiến lược] --> B[Mục tiêu nghiệp vụ]
    B --> C[Kết quả cần thay đổi]
    C --> D[Cơ chế tạo kết quả]
    D --> E[Sáng kiến và năng lực]
    E --> F[Yêu cầu và đầu ra]
    F --> G[Sử dụng trong vận hành]
    G --> H[Đo kết quả và giá trị]
    H --> B
```

Khi phân tích từ trên xuống, BA hỏi “để đạt mục tiêu này cần điều gì?”. Khi kiểm tra từ dưới lên, BA hỏi “nếu làm việc này thì kết quả nào có thể thay đổi và bằng cách nào?”. Hai hướng giúp phát hiện mắt xích thiếu.

Ví dụ:

```text
Phân cấp đúng điều kiện
→ giảm phiếu gửi sai cấp
→ giảm lượt chuyển lại do sai cấp
→ có khả năng giảm phần thời gian chờ phát sinh từ chuyển sai.
```

Không thể bỏ chữ “có khả năng” ở bước cuối khi chưa có bằng chứng. Nếu phần lớn thời gian chờ do người duyệt quá tải, sửa phân cấp có thể giảm sai nhưng chưa đủ đạt mục tiêu tốc độ.

Mỗi mũi nối nên có căn cứ hoặc được đánh dấu là giả định. Một câu như “tự động hóa sẽ làm hài lòng người dùng” còn thiếu cơ chế: bớt thao tác nào, giảm sai lệch nào, người dùng có chấp nhận cách làm mới không và chi phí phát sinh là gì?

## 4. Tình huống xuyên suốt: đáp ứng nhanh và đúng thẩm quyền

### 4.1. Quy tắc giả lập

Số tiền tính bằng đồng Việt Nam. Luồng bắt buộc:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Số có phần lẻ không được tự làm tròn để được tiếp nhận. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu, đủ chứng từ thuộc giám đốc. Tự động phân công người xem xét không đồng nghĩa hệ thống tự chấp thuận khoản chi.

### 4.2. Mục tiêu minh họa

Định hướng chiến lược giả lập: **tăng khả năng đáp ứng của dịch vụ nội bộ đồng thời duy trì kiểm soát thẩm quyền**.

Mục tiêu đề xuất cho đợt thử nghiệm ở đơn vị A:

- Trong bốn tuần vận hành thử sau khi luồng mới được đưa vào dùng, thời gian chờ trung bình của phiếu đủ điều kiện không quá 60 phút, so với mức nền 150 phút đã đo cùng cách.
- Tỷ lệ phân sai cấp mục tiêu là 0% trong phạm vi đo; luôn công bố số phiếu và không diễn giải một mẫu nhỏ không lỗi thành bảo đảm không có lỗi về sau.
- Phiếu không có số tiền nguyên dương hoặc thiếu chứng từ không được đưa vào hàng duyệt; theo dõi riêng mọi trường hợp vi phạm.

Các mức trên là dữ liệu giả lập để luyện liên kết, không phải mức chuẩn cho mọi tổ chức. Khi làm thật, chủ mục tiêu cần xác nhận căn cứ, tính khả thi và các giới hạn chi phí, năng lực.

### 4.3. Định nghĩa đo đi cùng mục tiêu

```text
Thời gian chờ ở hàng đợi duyệt =
  Thời điểm bắt đầu xem xét − Thời điểm được giao vào hàng đợi

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Phiếu đủ điều kiện phải có số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính theo lần phân cấp đầu; sửa lại đúng sau đó không xóa lỗi ban đầu. Khi mẫu số bằng 0, tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt được báo riêng, không trộn vào mẫu số sai cấp.

Với phiếu chưa bắt đầu được xem xét, báo số lượng và tuổi hàng chờ tại thời điểm chốt, không gán thời gian chờ bằng 0. Mốc có quyết định còn gồm thời gian xử lý nên không thay cho mốc bắt đầu xem xét trong phép đo này.

Thời gian chuẩn bị hoặc bổ sung chứng từ nằm ngoài phép đo hàng đợi trên. Nếu muốn đánh giá trải nghiệm toàn bộ của người đề nghị, cần đo thêm phần đó để không đẩy chậm trễ sang trước hàng đợi rồi gọi là cải thiện tổng thể.

## 5. Dùng bản đồ đóng góp để kiểm tra sáng kiến

| Sáng kiến | Đầu ra hoặc năng lực | Cơ chế kỳ vọng | Kết quả gắn trực tiếp | Giả định và phần cần kiểm chứng |
|---|---|---|---|---|
| Chuẩn hóa hướng dẫn và kiểm tra đầu vào. | Quy tắc số tiền, chứng từ được thực thi trước khi phân cấp. | Ngăn phiếu chưa đủ điều kiện vào hàng duyệt; giảm việc chuyển trả muộn. | Lỗi lọt đầu vào, công sức chuẩn bị và xử lý lại. | Hướng dẫn đúng, người dùng hiểu, dữ liệu chứng từ được kiểm tra phù hợp. |
| Áp dụng quy tắc phân cấp. | Dưới 20 triệu đến trưởng bộ phận, từ 20 triệu đến giám đốc khi đủ điều kiện. | Giảm hiểu nhầm và chuyển sai cấp. | Tỷ lệ sai cấp; phần chờ do chuyển sai. | Cấu hình đúng, người dùng không bỏ qua luồng, dữ liệu đầu vào đúng. |
| Hiển thị hàng chờ và trách nhiệm xử lý. | Thấy phiếu chậm, người phụ trách và dữ liệu thời gian. | Hỗ trợ điều phối hoặc nhắc xử lý theo cơ chế vận hành. | Tuổi hàng chờ và thời gian chờ. | Có người phản ứng, có năng lực xử lý và thông tin cập nhật đúng. |

Một sáng kiến có liên kết chiến lược không có nghĩa đã đủ điều kiện đầu tư. Cần so với các lựa chọn khác, chi phí, rủi ro và năng lực thực hiện. Cũng có sáng kiến nền tảng đóng góp gián tiếp, chẳng hạn ghi sự kiện để đo; phải nói rõ vai trò hỗ trợ thay vì gắn cho nó lợi ích trực tiếp chưa có.

### Kiểm tra các loại phụ thuộc

- **Nghiệp vụ:** chỉ phân cấp sau khi số tiền và chứng từ vượt kiểm tra.
- **Dữ liệu:** muốn đo chờ cần có đúng hai mốc và mã liên kết phiếu.
- **Vận hành:** bảng hàng chờ cần người nhận trách nhiệm và hành động khi có chậm.
- **Thực hiện:** phát hành một phần có thể cần chức năng, hướng dẫn và kiểm tra của phần khác.

Phụ thuộc không chỉ là thứ tự phát triển. Một bảng điều khiển có thể chạy độc lập về kỹ thuật nhưng chưa tạo giá trị nếu không có người sử dụng để xử lý hàng chờ.

## 6. So sánh sáng kiến trong giới hạn nguồn lực

Đối với mỗi sáng kiến, BA có thể tổng hợp:

```text
Mục tiêu và kết quả được hỗ trợ:
Bằng chứng về vấn đề, quy mô và cơ chế tác động:
Đầu ra, phạm vi và điều kiện đưa vào sử dụng:
Chi phí, công sức, thời gian, vận hành tiếp:
Phụ thuộc, rủi ro và điều kiện bắt buộc:
Giả định về lợi ích cùng mức chắc chắn:
Cách đo và thời điểm xem lại:
Người quyết định, người chịu trách nhiệm kết quả:
```

Khi dùng điểm ưu tiên, tiêu chí phải phản ánh câu hỏi cần quyết định. Không để điểm tổng cao bù cho điều kiện bắt buộc chưa đáp ứng. Không cộng lợi ích của hai sáng kiến nếu cùng mô tả một phần kết quả mà chưa xử lý trùng.

Ví dụ, cả phân cấp đúng và báo cáo hàng chờ đều có thể góp phần giảm thời gian chờ. Không lấy “giảm 30 phút” của từng bản đề xuất cộng thành “chắc chắn giảm 60 phút” nếu các ước lượng chưa được xác minh hoặc cùng tác động vào một nhóm phiếu.

Phân tích cũng cần xem phương án không thay đổi và phương án nhỏ hơn. Nếu một thay đổi chưa có giá trị đủ rõ, có thể khảo sát hoặc thử nghiệm trước, thay vì gắn nhãn chiến lược để bỏ qua bất định.

### Thẩm quyền và đánh đổi phải rõ

BA cung cấp phân tích cùng lựa chọn. Người có quyền ưu tiên danh mục hoặc chấp thuận đầu tư ra quyết định trong phạm vi được giao; chủ quy trình xác nhận chính sách; nhóm thực hiện đánh giá khả năng và phụ thuộc kỹ thuật.

Nếu ngân sách không đủ cho toàn bộ mục tiêu, cần công bố khoảng trống và phương án. Không âm thầm bỏ kiểm tra chứng từ hoặc đổi ngưỡng tiền để làm cho một danh mục rẻ hơn trông đủ đáp ứng.

## 7. Đánh giá lại liên kết sau triển khai

Trước triển khai, liên kết chiến lược thường chứa giả thuyết. Sau triển khai, cần kiểm tra:

1. Đầu ra đã có và hoạt động đúng chưa?
2. Người dùng cùng đơn vị vận hành có áp dụng theo thiết kế không?
3. Hành vi trung gian dự kiến có thay đổi không, chẳng hạn ít chuyển sai hơn?
4. Kết quả cuối có đạt mức mục tiêu trong phạm vi đo không?
5. Có yếu tố khác, chi phí hoặc tác động phụ nào làm thay đổi giá trị không?

Ví dụ, tỷ lệ sai cấp giảm nhưng chờ vẫn cao có thể cho thấy phần phân công đã tốt hơn, còn năng lực duyệt là nút thắt tiếp theo. Nếu thời gian chờ giảm đồng thời số nhân sự duyệt tăng, không quy toàn bộ cải thiện cho chức năng mới.

Cần giao người theo dõi, kỳ xem lại và quyền quyết định điều chỉnh sau bàn giao. Nếu kết quả chưa đạt, phân tích nguyên nhân rồi chọn sửa lỗi, hỗ trợ áp dụng, thay cách vận hành hoặc xem lại giả định. Không mặc định giải pháp là xây thêm tính năng.

Khi mục tiêu chiến lược thay đổi, bản đồ liên kết cũng cần được cập nhật. Một sáng kiến từng hợp lý có thể không còn đáng ưu tiên; chi phí đã bỏ ra không tự chứng minh nên tiếp tục đầu tư.

## 8. Bài thực hành: danh mục rẻ hơn có thực sự đáp ứng?

### Đề bài và dữ liệu giả lập

Đơn vị A dùng mục tiêu thử nghiệm và quy tắc tại mục 4. Mức nền giả lập là thời gian chờ trung bình 150 phút, tỷ lệ sai cấp 25%; mục tiêu là không quá 60 phút và 0% trong bốn tuần vận hành thử, đồng thời giữ kiểm soát đầu vào.

Ngân sách đầu tư được phép xem xét cho đợt này là **30 triệu đồng**. Chi phí ở bảng là ước lượng giả lập theo triệu đồng, không trùng hạng mục; chưa có ước lượng đủ tin cậy về thời gian thực hiện hoặc lợi ích tiền tệ. Tên sáng kiến không thể hiện rằng nó đã được phê duyệt.

| Mã | Sáng kiến | Chi phí | Phụ thuộc và phạm vi |
|---|---|---:|---|
| I1 | Hướng dẫn và kiểm tra đầu vào. | 10 | Thực thi số tiền nguyên dương; thiếu chứng từ trả lại trước khi chọn cấp. Bao gồm hướng dẫn sử dụng tương ứng. |
| I2 | Phân cấp đúng ngưỡng và ghi sự kiện tối thiểu. | 18 | Chỉ phát hành cùng I1 trong dữ liệu bài. Ghi đủ dữ liệu cơ bản để tính chờ, sai cấp và báo cáo thủ công; không có bảng điều khiển hay cảnh báo tự động. |
| I3 | Bảng hàng chờ và nhắc xử lý. | 12 | Dùng dữ liệu sự kiện của I2 nên chỉ phát hành sau hoặc cùng I2. Cần đơn vị vận hành nhận trách nhiệm phản ứng. |
| I4 | Thay hình minh họa và trang trí màn hình. | 5 | Chưa có bằng chứng cho thấy phần trang trí hiện tại cản trở nhiệm vụ hoặc ảnh hưởng hai kết quả mục tiêu. |

Trong phạm vi giải pháp mới của bài, không có phương án thay thế đã được chứng minh cho I1 hoặc I2. Đơn vị có thể chọn chưa phát hành thay đổi, tiếp tục làm rõ hoặc đề nghị điều chỉnh danh mục qua đúng thẩm quyền. Không coi mọi sáng kiến đã thực hiện là chắc chắn đạt mục tiêu.

Bốn đề xuất:

- P1: I1 + I2.
- P2: I2 + I3.
- P3: I1 + I3.
- P4: I1 + I2 + I3.

Thực hiện:

1. Tính chi phí và kiểm tra phụ thuộc của từng đề xuất. Chỉ ra đề xuất nào có thể xem xét phát hành trong ngân sách theo dữ kiện.
2. Lập chuỗi đóng góp từ I1 và I2 đến mục tiêu, chỉ rõ bước nào còn là giả định.
3. Giải thích vì sao lựa chọn trong ngân sách chưa chứng minh đạt mục tiêu thời gian chờ.
4. Nêu căn cứ cần có trước khi chọn I4 chỉ vì nó rẻ hoặc dễ làm.
5. Đề xuất cách đo và điều kiện xem lại sau thử nghiệm; chỉ ra dữ kiện còn thiếu để cam kết lịch triển khai hoặc lợi ích tiền tệ.
6. Viết một đoạn khuyến nghị cho người có quyền quyết định, gồm lựa chọn, lý do, giới hạn và bước cần làm tiếp.

Hãy tự phân tích trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Chi phí và điều kiện phát hành**

| Đề xuất | Chi phí | Đánh giá trong dữ kiện bài |
|---|---:|---|
| P1 | 10 + 18 = 28 triệu đồng | Trong ngân sách, đủ phụ thuộc phát hành của I1 và I2. Còn 2 triệu đồng chưa phân bổ. |
| P2 | 18 + 12 = 30 triệu đồng | Đúng mức ngân sách nhưng thiếu I1, không đủ điều kiện phát hành I2. |
| P3 | 10 + 12 = 22 triệu đồng | Thiếu I2 là nguồn dữ liệu của I3; không đủ điều kiện phát hành I3. |
| P4 | 10 + 18 + 12 = 40 triệu đồng | Đủ các phụ thuộc đã nêu nhưng vượt ngân sách 10 triệu đồng. |

P1 là đề xuất có thể xem xét phát hành trong ngân sách theo các ràng buộc đã cho. Nó không tự động được phê duyệt và cũng không chắc đạt mọi kết quả. P2, P3 không trở thành khả thi chỉ vì rẻ hơn P4.

I1 + I2 + I4 tốn 33 triệu đồng, cũng vượt ngân sách. Số tiền còn lại của P1 không đủ thêm I4; không có căn cứ tự giảm chi phí để làm vừa bảng.

**2. Chuỗi đóng góp**

```text
I1 thực thi đúng kiểm tra đầu vào
→ phiếu chưa hợp lệ không vào hàng duyệt
→ có thể giảm công kiểm tra lại ở cấp duyệt.

I2 áp dụng đúng ngưỡng sau I1
→ giảm phân sai cấp
→ có thể giảm lượt chuyển lại do phân sai
→ có thể giảm phần thời gian chờ liên quan.

I2 ghi sự kiện tối thiểu
→ có dữ liệu tính chỉ số, theo dõi thủ công
→ hỗ trợ nhận diện phần chậm còn lại
→ giá trị phụ thuộc vào việc có người xem và hành động.
```

Hành vi đầu vào và phân cấp cần nghiệm thu. Các phần giảm công sức, chuyển lại và thời gian chờ cần dữ liệu thực tế; không gán mức cải thiện cụ thể nếu chưa có bằng chứng.

**3. Ngân sách đủ không đồng nghĩa kết quả đủ**

P1 giải quyết điều kiện và phân công nhưng chưa chứng minh nguyên nhân chủ yếu của 150 phút chờ là phân sai hoặc phiếu thiếu chứng từ. Nếu chờ do năng lực duyệt, cần thay đổi vận hành hoặc giải pháp khác. I3 có thể giúp nhìn hàng chờ nhưng cũng chưa tự tăng năng lực.

Trong P1, dữ liệu cơ bản đủ cho báo cáo thủ công theo giả định bài, nên không cần bịa thêm chi phí bảng điều khiển để có thể đo. Tuy nhiên, phải giao người thực hiện báo cáo và ghi nhận công sức vận hành; không bỏ phần đó khỏi đánh giá giá trị.

**4. Cần bằng chứng cho I4**

Nếu phần trình bày ảnh hưởng khả năng hiểu, khả năng tiếp cận hoặc hoàn thành nhiệm vụ, cần xác định vấn đề cụ thể và thử cách cải thiện phù hợp. Trong dữ kiện hiện tại, mới chỉ có trang trí mà chưa có cơ chế đóng góp được chứng minh. Giá rẻ và dễ hoàn thành không đủ làm nó trở thành ưu tiên chiến lược.

**5. Đo và xem lại**

Xác nhận định nghĩa, phạm vi, mức nền và trách nhiệm trước thử nghiệm. Kiểm tra đúng thứ tự số tiền → chứng từ → cấp; dùng các trường hợp không hợp lệ, thiếu chứng từ, sát ngưỡng và đúng 20 triệu đồng. Khi vận hành, theo dõi thời gian chờ, sai cấp, lỗi lọt đầu vào, phiếu còn chờ và công sức chuẩn bị/xử lý lại.

Trong bốn tuần, công bố số phiếu và các thay đổi tải công việc, nhân sự, cách vận hành. Tại buổi xem lại đã giao người phụ trách, so kết quả với mục tiêu và điều tra sai lệch. Không có lỗi trong mẫu cần báo kèm mẫu số; không khẳng định bảo đảm 0 lỗi mãi mãi.

Chưa có lịch nguồn lực, công sức, phụ thuộc môi trường hoặc thời điểm sẵn sàng vận hành nên chưa thể cam kết ngày phát hành. Chưa có chi phí vận hành, thời gian tiết kiệm được xác minh, giá trị tiền của thời gian và cách tránh tính trùng lợi ích nên chưa thể kết luận hoàn vốn hay lợi ích tiền tệ ròng.

**6. Khuyến nghị minh họa**

> Xem xét P1 để thử nghiệm luồng đúng điều kiện và phân cấp trong ngân sách 28 triệu đồng, vì đây là đề xuất đáp ứng các phụ thuộc phát hành đã cho. P1 tạo căn cứ cải thiện sai cấp và thu thập dữ liệu, nhưng chưa chứng minh đạt thời gian chờ không quá 60 phút. Trước cam kết, cần xác nhận khả năng thực hiện, trách nhiệm báo cáo thủ công và nguyên nhân chính của hàng chờ; sau bốn tuần thử nghiệm, đối chiếu kết quả cùng chi phí vận hành để quyết định điều chỉnh hoặc xem xét I3 theo nguồn lực được phê duyệt.

Khuyến nghị nêu rõ việc có thể làm cùng điều chưa biết. Liên kết chiến lược có giá trị khi nó giúp chọn thay đổi và kiểm tra đóng góp thực tế, không chỉ giúp một dự án mang tên phù hợp với khẩu hiệu của tổ chức.