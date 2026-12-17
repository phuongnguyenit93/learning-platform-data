# Đối chiếu nhiều nguồn để xác minh độ tin cậy của phát hiện

Một phát hiện được nhiều người nhắc lại chưa chắc có nhiều bằng chứng độc lập. Ba báo cáo có thể lấy cùng một bảng sai; một chuyên gia có thể nhớ đúng quy tắc nhưng chưa biết hệ thống đang thực hiện thế nào. BA cần đối chiếu **phát biểu, nguồn gốc, phạm vi và cách tạo bằng chứng**, thay vì chỉ đếm số nguồn đồng ý.

Trong module BUSINESS_ANALYSIS, đối chiếu nhiều nguồn giúp củng cố nhu cầu, quy tắc, mô hình BPMN, DMN, yêu cầu và bằng chứng nghiệm thu. Nó cũng hỗ trợ đối soát SQL, phân định trách nhiệm hệ thống và đánh giá giá trị sau thay đổi. Kết quả cần cho biết điều gì đã có căn cứ, điều gì còn mâu thuẫn và cần kiểm tra gì tiếp.

Sau bài học, bạn có thể:

- Chia một nhận định rộng thành các phát biểu có thể kiểm chứng.
- Đánh giá nguồn theo quan hệ với câu hỏi, hiệu lực, tính đầy đủ và nguồn gốc.
- Nhận ra các nguồn phụ thuộc nhau để tránh tạo cảm giác xác nhận giả.
- Xử lý khác biệt do phạm vi, thời điểm, định nghĩa hoặc dữ liệu.
- Viết kết luận đúng mức bằng chứng, gồm giới hạn và hành động tiếp theo.

## 1. Đối chiếu là kiểm tra một phát biểu cụ thể

Nhận định “hệ thống hoàn tiền sai” quá rộng. Cần tách:

- Báo cáo hiển thị tổng tiền nào cho đơn nào, tại thời điểm nào?
- Nguồn giao dịch xác nhận những khoản nào đã thành công?
- Yêu cầu có được gửi lại không và nhận diện bằng khóa gì?
- Báo cáo đang tổng hợp đơn vị nào?
- Có bằng chứng giao dịch phát sinh lặp hay chỉ số báo cáo lặp?

Mỗi phát biểu có nguồn phù hợp khác nhau. Nhật ký nhận giúp xác nhận số lần nhận; sổ giao dịch giúp xác nhận kết quả theo trạng thái đã định nghĩa; công thức báo cáo giúp giải thích số hiển thị. Không chọn một nguồn để trả lời mọi câu hỏi chỉ vì nó dễ tiếp cận.

### Đặt phạm vi cùng phát biểu

Có thể viết:

> Với **đối tượng và kỳ/mốc quan sát**, **kết quả được khẳng định** theo **định nghĩa cụ thể**.

Ví dụ: “Tổng giao dịch hoàn thành công của O900 tại T0 là 500.000 đồng, theo sổ đã đối soát đầy đủ trong phạm vi bài.” Phạm vi giúp người đọc biết cần đối chiếu gì và không hiểu thành kết luận về mọi đơn hàng.

## 2. Chọn nguồn theo điều cần xác nhận

| Điều cần kiểm tra | Nguồn có thể phù hợp | Điều cần làm rõ |
|---|---|---|
| Nhu cầu và tác động | Người chịu tác động, quan sát, hồ sơ, dữ liệu vận hành | Trường hợp cụ thể, mức phổ biến và giới hạn mẫu |
| Quy tắc phải áp dụng | Nguồn có hiệu lực và vai trò có thẩm quyền | Phạm vi, thời điểm, quyền xác nhận và bản thay thế |
| Công việc thực tế | Người thực hiện, quan sát, nhật ký và hồ sơ | Dấu vết có đầy đủ, có phản ánh đúng hành động không? |
| Số liệu báo cáo | Công thức, nguồn, phép nối và dữ liệu gốc | Đơn vị dòng, điều kiện lọc và thời điểm chốt |
| Kết quả giao dịch | Nguồn giao dịch/đối soát phù hợp | Nghĩa trạng thái, tính duy nhất và đầy đủ |
| Giao tiếp hệ thống | Hai phía trao đổi, mã, thời điểm, nội dung và dấu vết | Khóa nối, độ trễ, gửi lại và phạm vi nhật ký |

Không có quy tắc “dữ liệu luôn đúng hơn lời kể” hoặc “người có chức danh cao nhất luôn đúng”. Một nguồn có thể đáng tin với một phát biểu nhưng không đủ với phát biểu khác.

Ví dụ, người vận hành có thể cung cấp trường hợp cho thấy thực tế khác hướng dẫn. Điều đó chưa thay quy tắc, nhưng là bằng chứng cần kiểm tra về cách vận hành. Tương tự, một nhật ký thiếu không tự bác bỏ việc người dùng đã thực hiện thao tác.

## 3. Đánh giá nguồn theo các chiều có liên quan

### 3.1. Nguồn gốc và khả năng truy lại

Biết ai hoặc hệ thống nào tạo nguồn, từ dữ liệu nào, qua bước biến đổi nào và có thể tìm lại bản đã dùng không. Một ảnh chụp báo cáo có thể xác nhận nội dung được hiển thị, nhưng chưa cho công thức hoặc tập dữ liệu phía sau.

### 3.2. Tính trực tiếp đối với phát biểu

Một bản ghi giao dịch thành công liên quan trực tiếp hơn lời kể “tôi nhớ đã hoàn” khi hỏi kết quả tài chính. Nhưng phải biết trạng thái đó có xác nhận tiền hoàn hay chỉ một bước tiếp nhận kỹ thuật.

Không dùng nhãn “nguồn trực tiếp” để bỏ qua định nghĩa. Cần mô tả nguồn trực tiếp xác nhận phần nào của sự việc.

### 3.3. Phạm vi và hiệu lực

Nguồn có cùng đối tượng, kỳ, đơn vị, trạng thái và thời điểm áp dụng không? Tài liệu toàn tổ chức và hướng dẫn riêng một bộ phận có thể khác phạm vi. Quy tắc mới không tự dùng để đánh giá quyết định trước ngày hiệu lực.

### 3.4. Tính đầy đủ và chất lượng

Nguồn có đủ trường hợp đang chờ, dữ liệu đến muộn, bản ghi lặp và mã thiếu không? Một sổ chỉ chứa một phần giao dịch không đủ để kết luận không có giao dịch nào khác.

Cần phân biệt “không có trong nguồn đã cung cấp” với “không tồn tại trong phạm vi đã được đối soát đầy đủ”. Hai phát biểu có mức bằng chứng khác nhau.

### 3.5. Thẩm quyền phù hợp

Người cung cấp tri thức có thể giải thích, nhưng quyền xác nhận quy tắc hoặc thay đổi phạm vi phải được kiểm tra riêng. Một chuyên gia nói thường xử lý khác chưa tạo ngoại lệ hợp lệ.

### 3.6. Mức phụ thuộc giữa các nguồn

Hai nguồn có thật sự đưa thêm bằng chứng hay cùng lặp lại một nguồn? Cần xem chuỗi tạo dữ liệu và thông tin. Một bảng tổng hợp, biểu đồ và lời kể dựa trên chính bảng đó có thể chỉ là ba cách trình bày cùng một bằng chứng.

Không cần biến các chiều thành một điểm tổng tùy ý. Có thể ghi nhận điểm mạnh, giới hạn và mức dùng được của nguồn đối với phát biểu cụ thể.

## 4. Nhận diện nguồn phụ thuộc nhau

Ví dụ:

```text
Nhật ký nhận yêu cầu
  → Báo cáo tổng tiền
      → Bảng trình bày trong cuộc họp
          → Người tham gia nhắc lại con số
```

Nếu báo cáo dùng sai đơn vị, các nguồn phía sau có thể cùng đồng ý với một con số sai về ý nghĩa. Bốn nút không phải bốn xác nhận độc lập về tiền đã chuyển.

Cần tìm nguồn có cách tạo bằng chứng phù hợp khác, chẳng hạn sổ giao dịch đã đối soát hoặc hồ sơ xác nhận kết quả. Ngay cả nguồn đó cũng phải được kiểm tra phạm vi và quan hệ dữ liệu; đừng mặc định hai tệp khác tên là độc lập.

### Hỏi về quan hệ nguồn

- Con số này được tính từ đâu?
- Người nói trực tiếp thực hiện/quan sát hay đọc lại báo cáo?
- Hai báo cáo có dùng cùng nguồn, công thức hoặc bản xuất không?
- Nguồn đối soát được tạo từ giao dịch thật hay sao chép yêu cầu ban đầu?
- Có bước lọc, nối hoặc chuyển đổi nào làm thay đổi đơn vị không?

Các câu hỏi này giúp xác định phần bằng chứng mới, thay vì chỉ thu thêm bản sao.

## 5. Lập ma trận phát biểu–nguồn

Một ma trận có thể ghi mức hỗ trợ, bác bỏ, chưa trả lời hoặc chưa so sánh được. Luôn có giải thích ngắn; ký hiệu đơn lẻ dễ che điều kiện.

| Phát biểu | Nguồn A | Nguồn B | Nguồn C | Kết luận hiện tại |
|---|---|---|---|---|
| Có ba lần nhận yêu cầu | Có ba dòng nhận, đơn vị rõ | Không trả lời câu hỏi này | Báo cáo có thể lấy từ A | Được A xác nhận trong phạm vi |
| Có ba giao dịch thành công | Chưa chứng minh | Chỉ hai giao dịch trong sổ đầy đủ | Báo cáo tổng không thay giao dịch | Bị bác bỏ trong phạm vi mẫu |
| Báo cáo cộng lần gửi lại | Tổng dòng của A phù hợp con số | B cho số tiền khác | Cần công thức của báo cáo | Còn là giả thuyết nếu chưa có công thức |

Ma trận không phải biểu quyết. Một nguồn đúng phạm vi có thể bác bỏ một phát biểu dù nhiều nguồn phụ thuộc nhau nhắc lại nó.

### Mức kết luận nên diễn đạt cụ thể

Thay “tin cậy cao” không có lý do bằng “được xác nhận từ sổ đã đối soát đầy đủ của O900 tại T0; không kết luận về đơn khác”. Nếu dùng nhãn mức độ, phải đi cùng căn cứ và giới hạn.

## 6. Xử lý khi nguồn khác nhau

Có thể dùng trình tự:

1. **Giữ riêng các phát biểu:** ghi nguồn, điều kiện và mức khẳng định, không gộp thành câu mơ hồ.
2. **Kiểm tra cùng đối tượng:** có cùng mã, loại hồ sơ hoặc cấp tổng hợp không?
3. **Kiểm tra định nghĩa:** đếm lần gửi, yêu cầu, giao dịch hay trạng thái?
4. **Kiểm tra thời gian:** cùng kỳ, mốc chốt và múi giờ không; có cập nhật muộn không?
5. **Kiểm tra biến đổi:** công thức, lọc, nối, loại trùng và phạm vi xuất có khớp không?
6. **Kiểm tra hiệu lực/thẩm quyền:** nguồn nào áp dụng cho quyết định đang xét?
7. **Xác định phần vẫn mâu thuẫn:** đặt câu hỏi và hành động để có bằng chứng phân biệt.
8. **Cập nhật kết luận:** nêu điều được xác nhận, bị bác bỏ hoặc chưa đủ dữ kiện.

Không tự chọn giá trị trung bình giữa hai con số mâu thuẫn. Nếu một báo cáo ghi 700.000 và sổ ghi 500.000, lấy 600.000 không tạo ra thông tin đúng.

### Khi nào sự vắng mặt là bằng chứng?

Không có bản ghi chỉ có ý nghĩa mạnh khi biết sự kiện nếu xảy ra thì phải được ghi ở nguồn, nguồn đầy đủ, đúng phạm vi và đã qua thời gian chờ phù hợp. Nếu chưa biết các điều kiện này, chỉ nên nói chưa tìm thấy trong nguồn đã xem.

Điều này đặc biệt quan trọng với API có gửi lại, trễ hoặc thất lạc. Cần phân biệt không có ở đích tại mốc chốt với khẳng định sự kiện chưa xảy ra ở nguồn.

## 7. Thực hành A: nhiều nguồn cùng nói về tiền hoàn

### Dữ kiện giả lập

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Hai yêu cầu hoàn là `R01` với **300.000 đồng**, `R02` với **200.000 đồng**.
- **R02 được gửi trùng** một lần, cùng định danh và nội dung.
- Cặp `(order_id, request_id)` nhận diện một yêu cầu nghiệp vụ trong bài.

Các nguồn tại cùng mốc đối soát T0:

| Mã nguồn | Nội dung và cách tạo |
|---|---|
| S1 — Nhật ký nhận | Ba dòng: O900–R01, 300.000; O900–R02, 200.000; O900–R02, 200.000. Mỗi dòng là một lần nhận |
| S2 — Báo cáo | Hiển thị “tiền đã hoàn: 700.000 đồng”. Bài cung cấp công thức: cộng amount_vnd trên từng dòng S1 của O900, không dùng trạng thái giao dịch |
| S3 — Trang tổng hợp | Chép trực tiếp con số của S2, không tính từ nguồn khác |
| S4 — Lời kể | Người hỗ trợ nhìn S3 rồi nói “chắc đã hoàn thừa 200.000 đồng” |
| S5 — Sổ giao dịch đã đối soát | F01 cho R01, 300.000, SUCCEEDED; F02 cho R02, 200.000, SUCCEEDED. Mỗi mã giao dịch có một dòng; trạng thái xác nhận thành công |

S5 được xác nhận đầy đủ trong phạm vi bài tại T0: không có giao dịch hoàn, khoản đang chờ hoặc điều chỉnh nào khác. Phần giá trị đơn chưa hoàn bằng giá trị đơn trừ tổng hoàn thành công; không tự xác định quyền hoàn tiếp theo chính sách thực tế.

### Đề bài

Hãy thực hiện:

1. Vẽ quan hệ nguồn và chỉ ra nguồn nào không tạo thêm xác nhận độc lập về tiền đã hoàn.
2. Lập ma trận cho bốn phát biểu: có ba lần nhận; có hai yêu cầu; đã hoàn 700.000 đồng; báo cáo cộng lần gửi lại.
3. Tính tổng tiền hoàn thành công và phần giá trị đơn chưa hoàn.
4. Giải thích vì sao không chọn kết luận bằng số nguồn đồng ý.
5. Phân biệt cơ chế sai số báo cáo đã xác định với nguyên nhân nền tảng còn chưa biết.
6. Viết kết luận và hai việc cần kiểm tra tiếp.

### Tự đối chiếu A: quan hệ và bằng chứng

Quan hệ được đề bài cung cấp là `S1 → S2 → S3 → S4`. S2/S3/S4 không phải ba bằng chứng độc lập về tiền đã chuyển. S1 chỉ ghi nhận yêu cầu; S5 xác nhận kết quả giao dịch theo phạm vi và trạng thái đã cho.

| Phát biểu | Bằng chứng phù hợp | Kết quả |
|---|---|---|
| Có ba lần nhận | Ba dòng S1, đơn vị đã rõ | Được xác nhận |
| Có hai yêu cầu nghiệp vụ | S1 và khóa cặp mã đã cho | Được xác nhận; R02 nhận lại |
| Đã hoàn 700.000 đồng | S2 chỉ cộng lần nhận; S5 có tổng 500.000 | Bị bác bỏ trong phạm vi S5 đầy đủ |
| Báo cáo cộng lần gửi lại | Công thức S2 được cung cấp, dùng từng dòng S1 | Được xác nhận là cơ chế trực tiếp của số 700.000 trong báo cáo mẫu |

```text
Tiền hoàn thành công = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn chưa hoàn = 900.000 − 500.000 = 400.000 đồng
Sai lệch số báo cáo so với tiền hoàn = 700.000 − 500.000 = 200.000 đồng
```

Bốn nguồn đầu có quan hệ phụ thuộc và không đo cùng kết quả với S5. Không dùng số nguồn để ghi nhận đã chuyển 700.000. Chênh lệch báo cáo không tự là tổn thất tài chính thực tế bằng 200.000 đồng.

### Tự đối chiếu A: nguyên nhân và việc tiếp theo

Đã xác định S2 lấy sai đơn vị để diễn đạt “tiền đã hoàn”: cộng lần nhận, gồm lần gửi lại, không dựa vào giao dịch thành công. Chưa biết vì sao định nghĩa/công thức này được chọn, việc rà soát và nghiệm thu đã diễn ra thế nào hoặc lỗi có xuất hiện ở báo cáo khác không.

Một kết luận phù hợp:

> Trong phạm vi O900 tại T0, có ba lần nhận và hai yêu cầu. Sổ đã đối soát xác nhận hai giao dịch thành công tổng 500.000 đồng. Báo cáo 700.000 đồng cộng từng dòng nhận, nên đếm thêm lần gửi lại R02; trang tổng hợp và lời kể đều dựa trên báo cáo đó. Dữ kiện không hỗ trợ kết luận đã hoàn thừa tiền. Cần làm rõ định nghĩa, phạm vi các nơi dùng công thức và cách kiểm chứng trước khi chọn biện pháp xử lý.

Hai việc tiếp theo có thể là xác nhận định nghĩa và nguồn chuẩn cho chỉ số với chủ báo cáo/người có thẩm quyền; kiểm tra công thức, phép nối, dữ liệu nghiệm thu và các báo cáo phụ thuộc để đánh giá mức ảnh hưởng. Không mặc định phải thay toàn bộ hệ thống từ một mẫu.

Nếu S5 chưa được xác nhận đầy đủ, phải hạ mức kết luận xuống “tổng các giao dịch thành công có trong nguồn đã cung cấp là 500.000”; không dùng sự thiếu bản ghi để khẳng định không còn khoản khác. Bài hiện đã cho điều kiện đầy đủ nên kết luận mẫu có căn cứ.

## 8. Thực hành B: đối chiếu sự kiện API giao hàng

### Đề bài

Bộ dữ liệu này độc lập với A. Mốc chốt là **12:00 cùng ngày**, các thời điểm cùng múi giờ. Bản xuất nguồn được xác nhận đầy đủ trong phạm vi ba sự kiện sau:

| Mã vận đơn | Mã sự kiện | Loại sự kiện | Thời điểm nghiệp vụ |
|---|---|---|---|
| V01 | E01 | Nhận hàng từ người gửi | 09:00 |
| V01 | E02 | Giao thành công | 11:00 |
| V02 | E01 | Nhận hàng từ người gửi | 09:10 |

Nhật ký nhận ở đích đến cùng mốc:

| Lần nhận | Mã vận đơn | Mã sự kiện | Thời điểm nhận |
|---:|---|---|---|
| 1 | V01 | E02 | 11:02 |
| 2 | V01 | E02 | 11:03 |
| 3 | V01 | E01 | 11:04 |

Cặp `(mã vận đơn, mã sự kiện)` nhận diện sự kiện trong bài; cùng mã sự kiện ở hai vận đơn là hai sự kiện khác nhau. Hai lần V01–E02 có nội dung nhất quán. Chưa có độ trễ cho phép hoặc kết quả kiểm tra truyền lại.

Một báo cáo chỉ so số dòng, thấy mỗi bên có ba dòng và kết luận “đồng bộ đủ”. Người vận hành cũng nhắc lại báo cáo đó.

Hãy thực hiện:

1. Kiểm tra phát biểu “đồng bộ đủ” bằng khóa phù hợp.
2. Chỉ ra bản tin trùng, sai thứ tự và khóa chưa có ở đích.
3. Nêu nguồn nào cho biết thời điểm nghiệp vụ, nguồn nào cho biết thời điểm nhận.
4. Viết kết luận không vượt quá dữ kiện; phân biệt chưa nhận với đã thất lạc.
5. Nêu dữ liệu cần thêm trước khi xác định nguyên nhân hoặc cập nhật trạng thái nghiệp vụ.

### Tự đối chiếu B

Hai bên đều có ba dòng nhưng nguồn có ba khóa sự kiện khác nhau, đích chỉ có hai. V01–E02 nhận hai lần; V02–E01 chưa có ở đích tại 12:00. Nếu chỉ dùng mã E01, việc V01–E01 có ở đích có thể che mất sự kiện cùng mã của V02.

Nguồn xác nhận thứ tự nghiệp vụ E01 của V01 trước E02. Đích nhận E02 trước E01, nên thứ tự nhận khác thứ tự xảy ra. Không dùng E01 đến cuối để mặc định vận đơn quay về trạng thái trước giao thành công.

Báo cáo số dòng và lời kể dựa trên báo cáo không tạo xác nhận mới. Dữ liệu khóa bác bỏ kết luận “đồng bộ đủ” theo nghĩa đã nhận tất cả sự kiện nguồn trong phạm vi.

Một kết luận phù hợp là:

> Đến 12:00, nhật ký đích có một sự kiện nhận lặp V01–E02, nhận các sự kiện V01 sai thứ tự nghiệp vụ và chưa ghi nhận V02–E01 dù nguồn có sự kiện đó. Tổng số dòng bằng nhau không chứng minh đầy đủ. Chưa có căn cứ xác định V02–E01 thất lạc thay vì đến muộn hoặc thành phần nào tạo ra sai lệch.

Cần thêm dấu vết gửi, phản hồi, định danh và nội dung qua các điểm trung gian nếu có; phạm vi trích xuất; độ trễ/cơ chế thử lại được thống nhất; ý nghĩa và quy tắc chuyển trạng thái. Không suy ra V02 đã giao thành công hoặc giao thất bại từ việc sự kiện nhận hàng đang thiếu tại đích.

## 9. Chuyển kết quả xác minh thành công việc BA

| Kết quả đối chiếu | Công việc tiếp theo có thể phù hợp |
|---|---|
| Nguồn khác đơn vị hoặc định nghĩa | Thống nhất thuật ngữ, công thức và điều kiện đo |
| Quy tắc và cách làm thực tế khác nhau | Đi qua trường hợp, xác nhận thẩm quyền và đánh giá nhu cầu thay đổi |
| Thiếu dữ liệu để kiểm chứng | Bổ sung nguồn hoặc yêu cầu ghi nhận, nêu giới hạn quyết định |
| Đã có cơ chế trực tiếp gây sai | Mô tả yêu cầu sửa và tiêu chí nghiệm thu theo đúng phạm vi |
| Nhiều báo cáo phụ thuộc một nguồn | Đánh giá tác động và phối hợp cập nhật nơi sử dụng |
| Sự kiện trùng/sai thứ tự/chưa nhận | Làm rõ định danh, quy tắc, đối soát và trách nhiệm nguồn–đích |

Khi xác nhận quy tắc phiếu chi trong một tình huống khác, cách đối chiếu cũng phải giữ dữ kiện: kiểm tra số tiền là số nguyên dương trước; thiếu chứng từ trả lại trước chọn cấp; chỉ phiếu hợp lệ, đủ chứng từ mới giao trưởng bộ phận dưới 20 triệu hoặc giám đốc từ 20 triệu. Một hướng dẫn hoặc lời kể trái điều kiện cần được kiểm tra, không được lấy số người đồng ý để thay quy tắc.

Đối với thời gian chờ và tỷ lệ sai cấp, phải xác nhận định nghĩa, tập đo, mẫu số và nguồn mốc trước khi so các báo cáo. Nếu một bên đo từ nộp đến hoàn tất, bên kia đo từ giao đến bắt đầu xử lý, khác biệt số liệu chưa chứng minh một bên sai; trước hết chúng đang đo hai đại lượng khác nhau.

## 10. Tự kiểm tra trước khi gắn nhãn phát hiện đã xác minh

- Phát biểu có đối tượng, điều kiện và thời điểm đủ rõ không?
- Mỗi nguồn xác nhận trực tiếp phần nào, giới hạn là gì?
- Các nguồn có cùng định nghĩa, đơn vị, trạng thái và kỳ chốt không?
- Có nguồn nào chỉ sao chép hoặc nhắc lại nguồn khác không?
- Nguồn được coi là đầy đủ dựa trên căn cứ nào?
- Sự vắng mặt của bản ghi đã đủ điều kiện để dùng làm bằng chứng chưa?
- Mâu thuẫn còn lại có câu hỏi và cách kiểm tra phân biệt không?
- Kết luận có tách sự kiện, phép tính, cơ chế và nguyên nhân nền tảng không?

Độ tin cậy đến từ sự phù hợp giữa phát biểu và bằng chứng, cùng khả năng truy lại cách kết luận. Đối chiếu nhiều nguồn hữu ích khi nó làm rõ điều đã biết và điều chưa biết, thay vì tạo một lớp đồng thuận che cùng một sai lệch gốc.