# Phân tích chuỗi giá trị, năng lực nghiệp vụ và hệ sinh thái đối tác

Một thay đổi ở tổ chức thường đi qua nhiều bộ phận, hệ thống và đối tác. Nếu chỉ nhìn màn hình cần sửa hoặc phòng ban nhận yêu cầu, BA có thể bỏ sót nơi tạo ra giá trị, khả năng tổ chức đang thiếu và phần trách nhiệm nằm ngoài ranh giới kiểm soát.

Ba góc nhìn bổ sung cho nhau: **chuỗi giá trị** giúp hiểu hoạt động nào đóng góp vào giá trị; **năng lực nghiệp vụ** cho biết tổ chức cần có khả năng làm gì; **hệ sinh thái đối tác** cho biết ai cùng tham gia và các bên phụ thuộc nhau ra sao. Trong module BUSINESS_ANALYSIS, các góc nhìn này giúp đặt nền cho khảo sát nhu cầu, BPMN, Fit-Gap, đặc tả, đối soát và đánh giá giá trị sau thay đổi.

Sau bài học, bạn có thể:

- Phân biệt chuỗi giá trị, dòng giá trị, quy trình, năng lực, đơn vị tổ chức và hệ thống.
- Xây một bản đồ năng lực ở mức phù hợp để tìm khoảng thiếu và sự phụ thuộc.
- Mô tả hệ sinh thái theo vai trò, thông tin trao đổi và trách nhiệm.
- Liên kết ba góc nhìn để xác định phạm vi thay đổi và bằng chứng cần kiểm chứng.

## 1. Ba góc nhìn trả lời ba câu hỏi

| Góc nhìn | Câu hỏi chủ đạo | Kết quả phân tích |
|---|---|---|
| Chuỗi giá trị | Những hoạt động nào đóng góp vào giá trị tổ chức cung cấp? | Bức tranh hoạt động chính, hoạt động hỗ trợ và quan hệ đóng góp |
| Năng lực nghiệp vụ | Tổ chức cần có khả năng làm gì để tạo và duy trì giá trị? | Bản đồ năng lực, hiện trạng, mức cần đạt và khoảng thiếu có bằng chứng |
| Hệ sinh thái đối tác | Những bên nào cùng tạo, trao đổi hoặc nhận giá trị? | Vai trò, quan hệ, thông tin, cam kết, phụ thuộc và ranh giới trách nhiệm |

Một chuỗi giá trị không đủ để đặc tả từng bước của quy trình. Một bản đồ năng lực cũng không cho biết ai thao tác trước ai. Bản đồ đối tác cho biết quan hệ nhưng chưa tự xác định nghĩa vụ chi tiết. Khi cần thứ tự, điều kiện hoặc hành vi cụ thể, BA phải phân tích tiếp bằng kỹ thuật phù hợp.

## 2. Phân tích chuỗi giá trị

### 2.1. Bắt đầu từ giá trị và bên nhận

Hãy làm rõ tổ chức phục vụ ai và giá trị nào được mong đợi. Với một tổ chức bán lẻ giả lập, khách hàng có thể cần nhận đúng hàng, biết trạng thái giao và được xử lý yêu cầu sau bán đúng cam kết. Tổ chức cần hoạt động có thể vận hành, kiểm soát và duy trì được.

Từ đó có thể xây bức tranh ở mức cao:

```text
Hiểu nhu cầu và xây dựng đề nghị bán
  → Tiếp nhận và xác nhận đơn
  → Chuẩn bị và giao hàng
  → Hỗ trợ sau bán, đổi trả hoặc hoàn tiền

Các hoạt động hỗ trợ: quản lý con người, tài chính,
quản trị dữ liệu, công nghệ và quan hệ đối tác
```

Đây là mô hình giả lập để luyện phân tích, không phải cấu trúc chuẩn cho mọi tổ chức. Các hoạt động có thể liên hệ hai chiều và xảy ra lặp lại; sơ đồ mức cao không mô tả toàn bộ luồng vận hành.

Với mỗi nhóm hoạt động, hỏi:

- Đầu vào là gì, kết quả nào có ý nghĩa với bên nhận?
- Hoạt động đóng góp vào giá trị bằng cơ chế nào?
- Chất lượng hoặc độ trễ ở đây ảnh hưởng hoạt động nào tiếp theo?
- Công việc làm lại, thông tin thiếu hoặc trách nhiệm chưa rõ xuất hiện ở đâu?
- Bằng chứng nào cho thấy đây là vấn đề đáng ưu tiên?

Không coi một hoạt động hỗ trợ là ít giá trị chỉ vì khách hàng không nhìn thấy trực tiếp. Đối soát giao dịch hoặc quản lý dữ liệu có thể cần thiết để bảo đảm kết quả khách hàng nhận được là đúng.

### 2.2. Phân biệt chuỗi giá trị và dòng giá trị

Trong bài này:

- **Chuỗi giá trị** mô tả các nhóm hoạt động của tổ chức và cách chúng đóng góp vào giá trị.
- **Dòng giá trị** theo một kết quả cụ thể từ nhu cầu hoặc sự kiện khởi đầu đến giá trị bên nhận có được, thường đi qua nhiều bộ phận.
- **Quy trình nghiệp vụ** mô tả chi tiết hơn về bước công việc, vai trò, điều kiện và luồng xử lý.

Ví dụ, “hỗ trợ sau bán” là một nhóm trong chuỗi giá trị. “Từ yêu cầu hoàn đến kết quả hoàn tiền được xác nhận” là một dòng giá trị. BPMN có thể được dùng sau đó để mô tả người nào tiếp nhận, kiểm tra, gửi xử lý và đối soát.

Thuật ngữ có thể được tổ chức dùng khác nhau. Cần thống nhất phạm vi và ý nghĩa của mô hình, thay vì chỉ dựa vào nhãn gọi.

### 2.3. Tìm điểm đứt gãy giữa các hoạt động

Một khách hàng có thể đã được hoàn tiền nhưng màn hình vẫn báo đang chờ vì phản hồi chưa được ghi nhận. Khi đó cần xem cả xử lý tài chính, tích hợp, đối soát và truyền đạt trạng thái. Sửa riêng nội dung thông báo có thể chưa giải quyết thiếu dữ liệu.

Đừng chỉ hỏi bộ phận nào đang có nhiều việc. Hãy hỏi kết quả nào chưa đến được bên nhận, thông tin bị dừng ở ranh giới nào và chi phí xử lý đang chuyển sang ai.

## 3. Phân tích năng lực nghiệp vụ

### 3.1. Năng lực là khả năng cần có

Năng lực nghiệp vụ mô tả **tổ chức có khả năng làm gì**, ít phụ thuộc hơn vào cách tổ chức hiện tại chia phòng ban hoặc chọn công cụ. Ví dụ: quản lý đơn hàng, quản lý hoàn tiền, quản lý giao hàng, đối soát giao dịch và quản lý đối tác.

| Nội dung | Ví dụ | Vì sao khác năng lực? |
|---|---|---|
| Năng lực | Quản lý hoàn tiền | Nêu khả năng tổ chức cần có |
| Quy trình | Tiếp nhận yêu cầu → kiểm tra → thực hiện → xác nhận | Nêu cách thực hiện công việc |
| Đơn vị tổ chức | Nhóm chăm sóc khách hàng | Nêu ai được tổ chức để làm việc |
| Hệ thống | Ứng dụng xử lý sau bán | Nêu công cụ hỗ trợ |
| Dữ liệu | Yêu cầu hoàn, giao dịch hoàn, trạng thái | Nêu thông tin được sử dụng hoặc tạo ra |
| Chỉ số | Tỷ lệ yêu cầu hoàn được xác nhận đúng thời hạn | Nêu cách quan sát kết quả |

Không đặt tên năng lực chỉ theo tên phần mềm. Khi phần mềm được thay thế, tổ chức vẫn cần khả năng quản lý hoàn tiền.

### 3.2. Chia mức chi tiết vừa đủ

Một bản đồ sơ bộ có thể gồm:

```text
Quản lý hoạt động sau bán
  ├─ Quản lý yêu cầu hỗ trợ
  ├─ Quản lý hoàn tiền
  │    ├─ Nhận diện và theo dõi yêu cầu hoàn
  │    ├─ Kiểm tra điều kiện hoàn
  │    ├─ Thực hiện và xác nhận giao dịch hoàn
  │    └─ Đối soát sai lệch
  └─ Truyền đạt trạng thái cho khách hàng
```

Các nhánh giúp khoanh câu hỏi khảo sát; chưa phải một cấu trúc bắt buộc. Cần kiểm tra không đặt trùng cùng một khả năng ở nhiều nơi với tên khác nhau và không trộn mức tổng quát với một thao tác rất nhỏ.

Không phân rã đến mức từng lần bấm nút nếu mục đích chỉ là ưu tiên phạm vi. Khi cần đặc tả, chuyển sang quy trình, quy tắc và yêu cầu phù hợp.

### 3.3. Đánh giá hiện trạng bằng bằng chứng

Với mỗi năng lực liên quan, nên ghi:

| Thành phần | Nội dung cần khảo sát |
|---|---|
| Kết quả cần tạo | Khả năng phải đạt điều gì để hỗ trợ giá trị? |
| Con người | Vai trò, tri thức, trách nhiệm và khả năng vận hành |
| Quy trình và quy tắc | Điều kiện, thứ tự, cách xử lý ngoại lệ và nguồn xác nhận |
| Dữ liệu | Định danh, chất lượng, trạng thái và khả năng đối soát |
| Công nghệ | Công cụ đang hỗ trợ phần nào và có giới hạn gì? |
| Phụ thuộc | Dữ liệu hoặc kết quả nào phải nhận từ bên khác? |
| Bằng chứng hiện trạng | Quan sát, hồ sơ, dữ liệu mẫu và phản hồi có phạm vi rõ |
| Khoảng thiếu | Chênh lệch so với kết quả cần đạt, không chỉ so với danh sách tính năng |

Có thể dùng màu hoặc thang đánh giá nếu đã định nghĩa ý nghĩa của từng mức. Không gán “yếu”, “trung bình”, “tốt” chỉ theo cảm nhận rồi dùng màu sắc làm căn cứ đầu tư.

Ví dụ, “không có công cụ mới” chưa đủ chứng minh năng lực yếu. Ngược lại, đã có phần mềm chưa chứng minh nhận diện trùng hoặc đối soát được thực hiện đúng.

### 3.4. Ưu tiên khoảng thiếu theo giá trị và tác động

Đối với một khoảng thiếu, cần hỏi nó ảnh hưởng hoạt động giá trị nào, mức độ và tần suất ra sao, có phụ thuộc vào khoảng thiếu khác không và chi phí xử lý nào cần xác minh.

Không ưu tiên chỉ vì một khả năng nghe hiện đại hoặc có nhiều người đề nghị. Nếu thiếu định danh yêu cầu ổn định, xây thêm báo cáo tổng tiền có thể vẫn tạo ra con số sai. Cần giải quyết hoặc làm rõ nền tảng dữ liệu trước khi dựa vào kết quả báo cáo.

## 4. Phân tích hệ sinh thái đối tác

### 4.1. Xác định vai trò bên ngoài ranh giới tổ chức

Trong ví dụ bán lẻ giả lập, hệ sinh thái có thể gồm khách hàng, đơn vị bán lẻ, đối tác thanh toán, đơn vị vận chuyển và bên trung gian tích hợp. Danh sách thực tế phải được khảo sát; không mặc định mọi đối tác đều tham gia mọi giao dịch.

Một sơ đồ quan hệ đơn giản có thể mô tả:

```text
Khách hàng ↔ Đơn vị bán lẻ ↔ Đối tác thanh toán
                        ↕
                 Đơn vị vận chuyển
                        ↕
              Dịch vụ tích hợp nếu có
```

Sơ đồ giúp định hướng câu hỏi. Nó không khẳng định luồng tiền hoặc dữ liệu luôn đi theo một đường như nhau. Khi phân tích chi tiết, cần tách các loại luồng và xác định chiều trao đổi thực tế.

### 4.2. Phân tích từng quan hệ

| Khía cạnh | Câu hỏi cần làm rõ |
|---|---|
| Giá trị trao đổi | Mỗi bên cung cấp và nhận kết quả gì? |
| Trách nhiệm | Ai tạo yêu cầu, ai thực hiện, ai xác nhận, ai xử lý sai lệch? |
| Thông tin | Trao đổi dữ liệu gì, định danh nào nối hai phía? |
| Trạng thái | Trạng thái của bên nào là căn cứ cho kết luận nào? |
| Thời gian | Có độ trễ, thời điểm chốt hoặc cam kết phản hồi nào? |
| Lặp và thất lạc | Có thể gửi lại không; nhận diện trùng và đối soát thiếu thế nào? |
| Phạm vi kiểm soát | Tổ chức có thể sửa phần nào, phần nào cần phối hợp đối tác? |
| Quyết định | Ai có thẩm quyền thống nhất cách xử lý và thay đổi giao tiếp? |

Không đồng nhất trách nhiệm nghiệp vụ với nơi đặt một chức năng. Đối tác thanh toán có thể thực hiện giao dịch, trong khi tổ chức vẫn phải đối soát và cung cấp trạng thái đúng cho khách hàng theo trách nhiệm đã thỏa thuận.

### 4.3. Tránh suy luận sai ở ranh giới hệ thống

Các phát biểu sau cần được kiểm tra:

- “Đã gửi yêu cầu” không tự có nghĩa “đối tác đã xử lý thành công”.
- “Đã nhận thông báo” không tự chứng minh mọi sự kiện trước đó đều đã đến.
- “Có hai dòng dữ liệu” không tự có nghĩa có hai giao dịch nghiệp vụ độc lập.
- “Tổng số dòng hai bên bằng nhau” không tự có nghĩa dữ liệu khớp.
- “Sự kiện đến sau” không tự là sự kiện xảy ra sau trong nghiệp vụ.

Các khác biệt này ảnh hưởng cả quy trình, đặc tả tích hợp, chỉ số và cách đối soát. Cần giữ định danh và nguồn thời điểm đủ rõ để truy lại kết quả.

## 5. Liên kết ba góc nhìn

Một ma trận giúp chuyển từ bức tranh bối cảnh sang câu hỏi phân tích cụ thể:

| Hoạt động hoặc dòng giá trị | Năng lực cần có | Bên tham gia | Khoảng thiếu cần kiểm chứng | Đầu ra BA tiếp theo |
|---|---|---|---|---|
| Khách hàng nhận kết quả hoàn tiền đúng | Quản lý yêu cầu hoàn, xác nhận giao dịch, đối soát | Khách hàng, bán lẻ, đối tác thanh toán | Có nhầm lần gửi lại với một khoản hoàn mới không? | Thuật ngữ, quy tắc nhận diện, luồng và tiêu chí nghiệm thu |
| Theo dõi trạng thái giao hàng đáng tin cậy | Tiếp nhận sự kiện, nhận diện trùng, đối soát thiếu | Bán lẻ, vận chuyển, tích hợp nếu có | Có dùng thứ tự nhận để suy ra trạng thái sai không? | Mô hình sự kiện, định danh, quy tắc và kịch bản đối soát |
| Cải thiện vận hành sau thay đổi | Đo lường và quản lý dữ liệu | Chủ quy trình, vận hành, nhóm dữ liệu | Có công thức và dữ liệu đủ để đánh giá không? | Đặc tả chỉ số, nguồn dữ liệu và kế hoạch đo |

Các khoảng thiếu trong bảng là câu hỏi khảo sát, chưa phải kết luận mọi tổ chức đều gặp. Sau khi có bằng chứng, BA xác định phần nào cần thay đổi, trách nhiệm và quan hệ phụ thuộc.

### Phân biệt với Fit-Gap và lựa chọn nhà cung cấp

Bản đồ năng lực cho biết tổ chức cần làm gì và thiếu gì; Fit-Gap xem một phương án đáp ứng nhu cầu cụ thể đến đâu. Một năng lực có thể được hỗ trợ bởi nhiều quy trình và công cụ, nên không thể chỉ ghép mỗi năng lực với một sản phẩm.

Bài Fit-Gap của module so sánh **hai phương án CRM**. Bài lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, phải loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm. Không dùng bản đồ đối tác như bằng chứng rằng một bên đã đủ điều kiện, cũng không chuyển điểm giữa hai bộ bài tập.

## 6. Thực hành A: năng lực và trách nhiệm trong hoàn tiền

### Đề bài

Tình huống giả lập độc lập:

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Yêu cầu hoàn `R01` là **300.000 đồng**, yêu cầu hoàn `R02` là **200.000 đồng**.
- `R02` được gửi lại một lần với cùng định danh và nội dung.
- Trong bài tập, cặp `(mã đơn hàng, mã yêu cầu)` nhận diện một yêu cầu nghiệp vụ.

Nhật ký tiếp nhận có ba dòng: R01 với 300.000 đồng; R02 với 200.000 đồng; R02 gửi lại với 200.000 đồng. Sổ giao dịch đã đối soát xác nhận đúng hai giao dịch thành công: `F01` cho R01, 300.000 đồng; `F02` cho R02, 200.000 đồng. Mỗi mã giao dịch chỉ có một dòng; không có giao dịch hoặc điều chỉnh nào khác tại thời điểm quan sát.

Trong bài, phần giá trị đơn chưa hoàn bằng giá trị đơn trừ tiền hoàn thành công. Đại lượng này không tự xác định quyền được hoàn tiếp theo chính sách thực tế.

Hãy thực hiện:

1. Mô tả kết quả có giá trị mà dòng “yêu cầu đến xác nhận hoàn” cần tạo.
2. Nêu ít nhất ba năng lực cần có và phân biệt với phòng ban hoặc phần mềm.
3. Mô tả trách nhiệm cần xác nhận giữa tổ chức và đối tác thanh toán; chỉ ra định danh nối hai bên.
4. Tính tổng tiền đã hoàn và phần giá trị đơn chưa hoàn.
5. Nêu một kết luận sai nếu chỉ cộng nhật ký, cùng khoảng thiếu năng lực cần khảo sát.
6. Đề xuất hai đầu ra BA tiếp theo, không cần thiết kế kỹ thuật chi tiết.

### Tự đối chiếu A

Kết quả cần tạo là người có trách nhiệm và khách hàng nhận được thông tin đúng về yêu cầu hoàn và khoản tiền đã hoàn, theo quy trình được thống nhất. Các năng lực có thể gồm nhận diện yêu cầu, kiểm tra điều kiện, thực hiện hoàn, xác nhận kết quả, đối soát và truyền đạt trạng thái.

Cần xác nhận bên nào tạo mã yêu cầu, bên nào trả mã giao dịch và trạng thái, ai kiểm tra kết quả chưa rõ, ai xử lý sai lệch và ai thông báo cho khách hàng. Trong bài mẫu, mã đơn, mã yêu cầu và mã giao dịch cho phép nối bằng chứng; phạm vi duy nhất và trách nhiệm thực tế phải được thống nhất trong giao tiếp.

```text
Tiền hoàn thành công = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn chưa hoàn = 900.000 − 500.000 = 400.000 đồng
```

Cộng nhật ký tiếp nhận sẽ ra 700.000 đồng vì đếm thêm lần gửi lại R02. Con số đó không phải tiền đã hoàn. Lần gửi lại cũng không tự tạo một yêu cầu hoặc giao dịch thứ ba.

Nếu chưa có sổ giao dịch, chỉ từ nhật ký chưa thể khẳng định tiền đã được chuyển. Dữ liệu bài tập cung cấp sổ đã đối soát để xác nhận hai giao dịch thành công.

Khoảng thiếu cần khảo sát là tổ chức có nhận diện ổn định yêu cầu gửi lại và đối chiếu được với giao dịch thật không. Chưa thể kết luận hệ thống đã hoàn thừa chỉ vì có ba dòng nhật ký.

Hai đầu ra BA phù hợp là: bộ thuật ngữ/quy tắc phân biệt lần gửi, yêu cầu và giao dịch; quy trình trách nhiệm cùng tiêu chí nghiệm thu yêu cầu gửi lại không phát sinh khoản hoàn mới. Nếu nguyên nhân chưa rõ, có thể ưu tiên khảo sát nguồn và ví dụ thực tế trước khi đặc tả giải pháp.

## 7. Thực hành B: quan hệ đối tác và dữ liệu sự kiện giao hàng

### Đề bài

Đây là bộ dữ liệu độc lập với thực hành A, không cộng dồn số liệu. Bản xuất của đối tác vận chuyển xác nhận các sự kiện sau thuộc phạm vi đối soát đến **12:00 cùng ngày**:

| Mã vận đơn | Mã sự kiện | Loại sự kiện | Thời điểm nghiệp vụ tại nguồn |
|---|---|---|---|
| V01 | E01 | Nhận hàng từ người gửi | 09:00 |
| V01 | E02 | Giao thành công | 11:00 |
| V02 | E09 | Nhận hàng từ người gửi | 09:10 |

Nhật ký hệ thống bán lẻ đến cùng thời điểm chốt:

| Lần nhận | Mã vận đơn | Mã sự kiện | Thời điểm nhận |
|---:|---|---|---|
| 1 | V01 | E02 | 11:02 |
| 2 | V01 | E02 | 11:03 |
| 3 | V01 | E01 | 11:04 |

Trong bài tập, cặp `(mã vận đơn, mã sự kiện)` nhận diện duy nhất một sự kiện nghiệp vụ; hai bản tin E02 có nội dung nhất quán. Thời điểm tại nguồn và nhận cùng múi giờ. Bản xuất nguồn là dữ liệu được cung cấp để đối soát, không chỉ là suy đoán từ số dòng ở đích.

Hãy thực hiện:

1. Nêu giá trị bị ảnh hưởng nếu trạng thái hoặc dữ liệu nhận không đáng tin.
2. Xác định sự kiện trùng, đến sai thứ tự và chưa có ở đích.
3. Giải thích vì sao tổng ba dòng ở mỗi bên không chứng minh khớp.
4. Nêu ba năng lực cần có và các trách nhiệm phải xác nhận với đối tác.
5. Phân biệt kết luận từ dữ liệu với điều cần kiểm tra thêm trước khi gọi sự kiện là thất lạc.

### Tự đối chiếu B

Dữ liệu không đáng tin ảnh hưởng khả năng khách hàng biết trạng thái, người hỗ trợ trả lời và tổ chức đối soát dịch vụ giao hàng. Cần phân tích các tác động theo bằng chứng thực tế, không suy ra mọi sai lệch đều gây cùng một mức thiệt hại.

- `(V01, E02)` xuất hiện hai lần ở đích, là một sự kiện được nhận lặp.
- E02 được nhận trước E01 dù thời điểm nghiệp vụ của E02 muộn hơn. Thứ tự nhận khác thứ tự xảy ra.
- `(V02, E09)` có ở nguồn nhưng chưa có ở đích đến 12:00.

Hai bên đều có ba dòng nhưng đích chỉ có hai khóa sự kiện khác nhau và thiếu một khóa của nguồn. Cần đối soát theo cặp mã vận đơn, mã sự kiện thay vì tổng dòng.

Các năng lực cần có gồm tiếp nhận và nhận diện sự kiện, lưu dấu vết theo thời điểm, diễn giải trạng thái theo quy tắc được xác nhận và đối soát sự kiện thiếu. Cần làm rõ ai sở hữu định danh, ai xác nhận sự kiện gốc, ai gửi lại, ai theo dõi sai lệch và ai cập nhật trạng thái khi có bằng chứng.

Không được lấy E01 đến sau để mặc định V01 quay về trạng thái trước giao thành công. Cần áp dụng quy tắc trạng thái đã xác nhận dựa trên ý nghĩa và trình tự nghiệp vụ, không chỉ thời điểm nhận. Bộ dữ liệu cho biết nguồn đã ghi nhận giao thành công; cách chuyển trạng thái cụ thể vẫn cần được đặc tả theo vòng đời nghiệp vụ.

Kết luận chắc trong phạm vi mẫu là E09 chưa được ghi nhận ở đích tại thời điểm chốt. Để kết luận thất lạc thay vì đến muộn, cần kiểm tra độ trễ cho phép, cơ chế gửi lại và nhật ký truyền/nhận liên quan. Không suy ra V02 đã giao thành công hoặc thất bại từ sự kiện đang thiếu.

## 8. Chuyển phân tích bối cảnh thành phạm vi thay đổi

Sau khi xây ba góc nhìn, hãy chọn một khoảng thiếu có bằng chứng rồi mô tả:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Giá trị bị ảnh hưởng | Ai chưa nhận được kết quả nào và tác động ra sao? |
| Năng lực cần cải thiện | Tổ chức thiếu khả năng gì, bằng chứng hiện trạng là gì? |
| Phạm vi và ranh giới | Phần nào tổ chức thực hiện, phần nào cần đối tác phối hợp? |
| Phụ thuộc | Quy tắc, dữ liệu hoặc quyết định nào phải có trước? |
| Đầu ra BA | Cần khảo sát, BPMN, quy tắc, đặc tả, tiêu chí nghiệm thu hoặc đối soát nào? |
| Đánh giá | Quan sát hoặc đo gì để biết khoảng thiếu đã được xử lý? |

Một sơ đồ bối cảnh có ích khi dẫn tới câu hỏi và quyết định cụ thể. Giữ liên hệ giữa hoạt động tạo giá trị, khả năng cần có và các bên tham gia giúp BA tránh đặt toàn bộ vấn đề vào một màn hình, một phòng ban hoặc một nhà cung cấp khi nguyên nhân nằm ở quan hệ giữa chúng.