# Nhận diện quyết định cần đưa ra từ câu hỏi nghiệp vụ

Một yêu cầu như “xử lý phiếu”, “ai duyệt?” hoặc “tự động hóa quy trình” thường chứa nhiều câu hỏi khác nhau. Có câu hỏi về dữ kiện, có câu hỏi về công việc, có câu hỏi cần suy ra một kết luận theo quy tắc. Trước khi dùng DMN, BA cần nhận diện chính xác quyết định nào phải được đưa ra và kết quả đó được dùng để làm gì.

DMN — Decision Model and Notation — hỗ trợ mô hình hóa quyết định và logic liên quan. Giá trị bắt đầu từ cách đặt câu hỏi, không phải từ việc tạo một bảng nhiều dòng. Nếu chọn sai câu hỏi, bảng có thể tính được nhưng trả lời khác điều người nghiệp vụ cần.

Bài học dùng tình huống phân luồng phiếu giả lập. Các tên quyết định, dữ liệu và ví dụ bổ sung là công cụ học tập, không phải thiết kế hệ thống hoặc chính sách thực tế đã được xác nhận.

## 1. Một câu hỏi quyết định cần xác định kết luận

Một câu hỏi quyết định hữu ích thường cho biết:

- Đối tượng/trường hợp nào đang được đánh giá.
- Kết luận hoặc giá trị cần tạo ra.
- Dữ liệu và điều kiện làm căn cứ.
- Phạm vi mà câu hỏi có ý nghĩa.
- Hoạt động hoặc người nào sử dụng kết quả tiếp theo.

Ví dụ rõ hơn câu “ai duyệt?” là:

> Với một lượt phiếu đã có số tiền hợp lệ và đủ chứng từ, cấp có thẩm quyền theo ngưỡng tiền là trưởng bộ phận hay giám đốc?

Câu này xác định đối tượng, điều kiện trước và loại kết quả. Nó chưa hỏi người dùng cụ thể, chưa hỏi đã ai thao tác và chưa hỏi phiếu có được chấp thuận cuối cùng không.

Quyết định không chỉ trả lời Có/Không. Kết quả có thể là một loại, cấp, tập lựa chọn hoặc giá trị tính theo logic nghiệp vụ. Điều quan trọng là kết quả có ý nghĩa và được suy ra từ dữ liệu/quy tắc trong phạm vi đã xác định.

## 2. Phân biệt câu hỏi quyết định, tác vụ, dữ kiện và chỉ số

| Phát biểu | Bản chất cần làm rõ | Cách xử lý ban đầu |
|---|---|---|
| Nhận phiếu | Công việc/sự kiện trong quy trình | Mô tả trong process và dữ liệu tiếp nhận |
| Số tiền là bao nhiêu? | Dữ kiện cần đọc/xác minh | Xác định nguồn, đơn vị và phiên bản |
| Số tiền có đạt điều kiện hợp lệ không? | Kết luận theo quy tắc | Ứng viên quyết định về tính hợp lệ |
| Gửi yêu cầu bổ sung | Công việc thực hiện hành động | Task sau kết luận cần bổ sung |
| Phiếu cần bổ sung trước khi đi tiếp không? | Kết luận xử lý dựa vào điều kiện | Ứng viên quyết định nếu đủ căn cứ |
| Cấp nào có thẩm quyền? | Kết luận phân loại/định tuyến | Ứng viên quyết định chọn cấp |
| Ai đã bấm duyệt? | Truy vấn sự kiện đã xảy ra | Dữ liệu lịch sử, không tự là quy tắc cho tương lai |
| Chờ trung bình bao nhiêu phút? | Câu hỏi đo lường | Định nghĩa chỉ số, nguồn và mẫu số |

Một dữ kiện hoặc chỉ số có thể là đầu vào cho quyết định khác. Nhưng không tự tạo ra hành động tiếp theo. Biết phiếu chờ 40 phút không có nghĩa phải tự chuyển cấp khi chưa có quy tắc thời hạn hoặc quyền tương ứng.

Tra cứu một dữ kiện có sẵn cũng không bắt buộc cần một mô hình DMN riêng. Cần xem có logic nghiệp vụ phải diễn đạt và kiểm chứng không. Ngược lại, một task như “Kiểm tra hồ sơ” có thể chứa câu hỏi quyết định quan trọng; phải tách câu hỏi và kết quả ra để hiểu rõ.

## 3. Làm rõ những câu hỏi ngắn nhưng đa nghĩa

### “Ai duyệt?”

Có thể là ít nhất bốn câu:

| Cách hiểu | Kết quả cần có | Dữ liệu/quy tắc cần |
|---|---|---|
| Cấp nào có thẩm quyền? | Trưởng bộ phận/giám đốc trong miền đủ điều kiện | Tiền, chứng từ và ngưỡng |
| Người dùng nào được giao? | Tài khoản/người/nhóm phù hợp | Cấp yêu cầu, dữ liệu tổ chức và cách ánh xạ |
| Ai được thao tác lúc này? | Quyền thao tác trong ngữ cảnh | Danh tính, quyền, đối tượng, trạng thái và dữ liệu hiện hành |
| Ai đã thực sự duyệt? | Người và hành vi lịch sử | Nhật ký quyết định thực tế |

Bốn câu có thể cùng xuất hiện trong một quy trình nhưng không dùng chung đầu vào/đầu ra. Chọn cấp đúng không tự chứng minh đã có người phù hợp hoặc thao tác duyệt đã xảy ra.

### “Phiếu có hợp lệ không?”

Có thể hỏi riêng số tiền, đủ chứng từ hoặc toàn bộ điều kiện để đi tiếp. Nếu không tách, một kết quả “hợp lệ” có thể bị dùng sai cho mọi bước sau.

### “Có được duyệt không?”

Có thể hỏi đủ điều kiện để đưa tới người duyệt, người đang thao tác có quyền không, hoặc nội dung phiếu có được chấp thuận không. Cần hỏi rõ trước khi đặt tên quyết định. Không dùng một giá trị Boolean để che ba kết luận khác nhau.

## 4. Khung nhận diện một quyết định

Có thể dùng một thẻ ngắn:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Mã/tên quyết định | Tên có phản ánh kết luận không? |
| Câu hỏi nghiệp vụ | Đối tượng nào cần kết luận điều gì? |
| Mục đích | Kết quả giúp người/hoạt động tiếp theo làm gì? |
| Miền áp dụng | Khi nào được hỏi và khi nào không nên đánh giá? |
| Đầu vào | Dữ kiện nào, từ nguồn nào, ở phiên bản/thời điểm nào? |
| Đầu ra | Một giá trị, loại hay tập kết quả; ý nghĩa từng kết quả là gì? |
| Căn cứ | Quy tắc, nguồn và người có thể xác nhận trong thực tế |
| Phần chưa biết | Dữ liệu, ngoại lệ hoặc chính sách còn thiếu |
| Kiểm chứng | Ca bình thường, biên và không đủ điều kiện nào phân biệt được cách hiểu? |

Đầu ra nên được đặt tên theo ý nghĩa nghiệp vụ. “Cấp duyệt yêu cầu” rõ hơn “kết quả xử lý”. Nếu đầu ra là “giám đốc”, không gọi nó là “đã duyệt”.

Không phải mọi câu hỏi ứng viên đều đủ dữ liệu để mô hình hóa ngay. Có thể giữ danh sách quyết định đã rõ, quyết định cần khảo sát thêm và câu hỏi thuộc dữ kiện/quy trình/đo lường.

## 5. Áp dụng vào tình huống phiếu

### 5.1. Căn cứ được cung cấp

Quy tắc giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, người dùng cụ thể, quyền duyệt thay hoặc tiêu chí chấp thuận cuối cùng.

### 5.2. Các câu hỏi được tách ra

| Mã ứng viên | Câu hỏi | Đã đủ căn cứ đến đâu? |
|---|---|---|
| D01 | Số tiền có phải số nguyên dương không? | Có điều kiện giá trị; cách xử lý đầu vào không đọc được còn cần đặc tả |
| D02 | Chứng từ đã đủ chưa? | Có nhu cầu phân biệt đủ/thiếu/chưa xác minh; chưa có danh mục để mô hình hóa toàn bộ cách đánh giá |
| D03 | Với lượt đã hợp lệ và đủ chứng từ, cấp yêu cầu là gì? | Có ngưỡng và hai kết quả rõ |
| D04 | Người dùng nào được phân công theo cấp? | Cần nguồn tổ chức, phạm vi và quy tắc ánh xạ |
| D05 | Phiếu có được chấp thuận cuối cùng không? | Chưa có tiêu chí quyết định nội dung, không suy ra từ ngưỡng |

D01/D03 có thể được làm rõ logic trong phạm vi đã biết. D02 là câu hỏi nghiệp vụ thật, nhưng chưa thể tự tạo danh mục chứng từ để hoàn thiện bảng. Có thể lấy kết quả kiểm tra từ một công việc/người có căn cứ làm đầu vào cho bước sau, trong khi tiếp tục khảo sát cách xác minh.

D04/D05 không nên được gộp vào D03. Hệ thống tự chọn giám đốc không đồng nghĩa tự động phê duyệt phiếu hoặc xác nhận một tài khoản cụ thể có quyền.

## 6. Xác định đầu vào, đầu ra và miền áp dụng của quyết định chọn cấp

### Thẻ D03 mẫu

| Thành phần | Nội dung trong bài |
|---|---|
| Tên | Xác định cấp duyệt yêu cầu |
| Câu hỏi | Lượt đã có tiền hợp lệ và đủ chứng từ thuộc cấp nào theo ngưỡng? |
| Mục đích | Làm căn cứ phân công đúng cấp |
| Miền áp dụng | Chỉ sau tiền nguyên dương và chứng từ đủ được xác minh |
| Đầu vào quyết định ngưỡng | Số tiền theo đơn vị đồng tại phiên bản áp dụng |
| Điều kiện trước | Kết quả tiền hợp lệ, chứng từ đủ |
| Đầu ra | Trưởng bộ phận hoặc giám đốc |
| Căn cứ | Quy tắc giả lập của bài |
| Ngoài phạm vi | Người dùng cụ thể, duyệt thay và chấp thuận cuối cùng |
| Ca biên | 19.999.999; 20.000.000; 20.000.001 đồng, đều đủ điều kiện |

Logic ngưỡng trong miền áp dụng:

| Số tiền | Cấp yêu cầu |
|---|---|
| <20.000.000 đồng | Trưởng bộ phận |
| ≥20.000.000 đồng | Giám đốc |

Một phiếu 25 triệu thiếu chứng từ không nhận kết quả giám đốc “để đó trước”. Nó phải đi nhánh trả bổ sung trước khi chọn cấp. Một số tiền 0 hoặc dương không nguyên cũng không được đưa vào bảng ngưỡng như đầu vào hợp lệ.

Có thể có kết quả chẩn đoán như “chưa đủ căn cứ để hỏi D03” trong thiết kế tổng thể, nhưng đó không phải một cấp duyệt thứ ba. Trạng thái và hành vi cụ thể phải được đặc tả có căn cứ.

## 7. Tách kết luận quyết định khỏi công việc thực hiện

Một luồng logic có thể được mô tả:

```text
Nhận lượt gửi
  → Kiểm tra điều kiện tiền (có thể dùng D01)
      Không đạt: không đi tới chọn cấp, cách xử lý cần xác nhận
      Đạt: Kiểm tra chứng từ theo nguồn/danh mục được xác nhận
          Thiếu: kết luận cần bổ sung → thực hiện việc trả bổ sung
          Chưa xác minh: chưa đủ căn cứ chọn cấp
          Đủ: hỏi D03 cấp yêu cầu
              → thực hiện phân công theo cấp và cách ánh xạ được xác nhận
```

Đây là mô tả logic, chưa phải sơ đồ BPMN hoặc DMN hoàn chỉnh. “Kết luận cần bổ sung” và “gửi thông báo/yêu cầu bổ sung” khác nhau: một phần tạo kết luận, phần kia thực hiện hành động.

Tương tự, D03 trả “giám đốc” là dữ liệu cho hoạt động phân công. Phân công xong chưa có nghĩa người nhận bắt đầu, và bắt đầu chưa có nghĩa phiếu được chấp thuận.

Các câu hỏi quyết định nên được nhận diện theo kết quả cần tạo, không chỉ theo số ô trên sơ đồ. Một task có thể dùng nhiều quyết định, và một quyết định có thể được dùng ở nhiều quy trình.

## 8. Không nhầm phụ thuộc thông tin với thứ tự thực hiện

Một mô hình quyết định có thể cho biết D03 phụ thuộc vào số tiền và điều kiện đủ để chọn cấp. Nhưng mũi tên phụ thuộc thông tin không phải sequence flow của BPMN.

Quy tắc “kiểm tra tiền trước” phải được bảo đảm trong cách tổ chức thực hiện. Không vẽ một sơ đồ phụ thuộc rồi kết luận tác vụ kiểm tra chứng từ chắc chắn không được gọi sớm.

Cần hỏi:

- Kết quả đầu vào đã được xác minh từ lúc nào?
- Người/hệ thống nào tạo kết quả đó?
- Quy trình gọi quyết định ở điểm nào?
- Điều gì xảy ra khi dữ liệu chưa có, không đọc được hoặc không còn đúng phiên bản?
- Có đường nào bỏ qua điều kiện trước không?

Nếu chứng từ chưa xác minh, không ép thành `false = thiếu` chỉ để có Boolean. “Thiếu” là một kết luận nghiệp vụ; “chưa biết” là trạng thái thông tin. Cách xử lý hai trạng thái có thể khác nhau và phải có căn cứ.

Việc danh mục chứng từ chưa được cung cấp cũng không làm D03 biến mất. Có thể xác định rõ D03 và miền áp dụng, đồng thời ghi phụ thuộc/câu hỏi cần làm rõ ở phần tạo đầu vào.

## 9. Nhận diện quyết định trong các tình huống độc lập

### Hoàn tiền: phân biệt tính giá trị với cấp quyền

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả định hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác.

Câu “giá trị còn lại sau các yêu cầu hoàn đã thực hiện duy nhất là bao nhiêu?” tạo kết quả tính toán nghiệp vụ: 900.000−300.000−200.000 = 400.000 đồng. Ba lần nhận thông điệp không tạo ba khoản hoàn; tổng hoàn duy nhất là 500.000 đồng.

Câu “có được phép hoàn một yêu cầu mới không?” lại cần chính sách hoàn, quyền và điều kiện chưa được cung cấp. Không suy ra được phép chỉ vì số dư còn đủ. Câu “yêu cầu này đã xử lý chưa?” cần định danh yêu cầu và lịch sử, không dùng số tiền hoặc mã đơn hàng đơn độc để coi mọi lần hoàn là trùng.

Kết quả tính toán có thể thuộc logic quyết định khi nó phục vụ hành vi nghiệp vụ. Tuy nhiên kiểm soát tác động lặp và hành động thực hiện hoàn vẫn cần được đặc tả, không tự được giải quyết bằng một biểu thức số học.

### Giao hàng: phân biệt thông tin nhận được và trạng thái cần kết luận

Sự kiện API có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Trong tình huống giả lập, đối soát theo mã vận đơn + mã sự kiện.

“Bản tin này đã được nhận/xử lý theo khóa chưa?” cần lịch sử đúng phạm vi; cùng cặp khóa khác nội dung phải được đối soát. “Trạng thái vận đơn hiện tại là gì?” cần ngữ nghĩa sự kiện, thông tin thứ tự đáng tin và quy tắc chuyển trạng thái. Không lấy lần nhận cuối hoặc số trong mã sự kiện làm kết luận mặc định.

Thiếu event chưa chứng minh bước nghiệp vụ không xảy ra. Các câu hỏi này độc lập với phân luồng phiếu, không cộng sự kiện hoặc thông điệp vào mẫu số đo phiếu.

### Lựa chọn phương án: làm rõ câu hỏi trước chấm điểm

Trong một bài Fit-Gap, câu hỏi có thể là mức đáp ứng của hai phương án CRM giả lập trên cùng yêu cầu và bằng chứng. Cần xác định tiêu chí, trạng thái đã chứng minh/chưa chứng minh và kết quả cần dùng, chưa thể chọn chỉ từ tên công cụ.

Một bài lựa chọn nhà cung cấp là ngữ cảnh khác: dùng ba hồ sơ độc lập với hai CRM, loại bên chưa chứng minh điều kiện bắt buộc trước khi chấm điểm. Câu hỏi đủ điều kiện và câu hỏi điểm/xếp hạng là các quyết định khác nhau. Không dùng điểm ưu thế để bù việc chưa đủ điều kiện bắt buộc.

Các ví dụ giúp thấy một câu “chọn ai/cái gì” thường cần được tách theo điều kiện và kết quả, không biến ngay thành một bảng điểm chung.

## 10. Kiểm tra câu hỏi bằng ví dụ và phản ví dụ

Một câu hỏi được hiểu rõ khi các bên có thể dùng cùng dữ liệu và đồng ý kết quả đang được yêu cầu, hoặc chỉ ra chính xác điều còn thiếu.

Với D03:

| Ca | Cách dùng để kiểm tra câu hỏi |
|---|---|
| 19.999.999 đồng, đủ chứng từ | Có đang hỏi cấp dưới ngưỡng không? |
| 20.000.000 đồng, đủ chứng từ | Biên thuộc giám đốc hay đang bị diễn đạt sai thành “không quá”? |
| 25.000.000 đồng, thiếu chứng từ | Có hiểu miền áp dụng và việc không chọn trước không? |
| 0 hoặc 1,5 đồng | Có bỏ qua điều kiện số nguyên dương không? |
| Tiền hợp lệ, chưa tra cứu được chứng từ | Có phân biệt chưa biết với thiếu/đủ không? |
| Cấp được xác định nhưng chưa có người nhận | Có nhầm cấp với người dùng không? |

Ở đây 1,5 là giá trị số thập phân; chưa có quy tắc định dạng chuỗi hoặc chuyển đơn vị. Không tự thêm ngoại lệ duyệt thay hoặc hành vi tiền sai để câu hỏi trông hoàn chỉnh.

Một ca có thể cho thấy câu hỏi đặt sai hơn là logic viết sai. Nếu người A trả tên cấp còn người B trả tên người, cần sửa định nghĩa đầu ra trước khi tranh luận bảng quyết định.

## 11. Bài thực hành phần A: chọn và viết lại câu hỏi

### Đề bài

Phân loại rồi viết lại khi cần:

1. “Xử lý phiếu.”
2. “Ai duyệt phiếu này?”
3. “Số tiền 0 có đạt điều kiện không?”
4. “Gửi yêu cầu bổ sung.”
5. “Phiếu 25 triệu thiếu chứng từ nên tới cấp nào trước?”
6. “Phiếu có được chấp thuận cuối cùng không?”
7. “Chờ bình quân bao nhiêu phút?”
8. “Đã có người dùng nào thao tác duyệt chưa?”
9. “Với phiếu hợp lệ, đủ chứng từ đúng 20 triệu, cấp yêu cầu là gì?”
10. “Khi người duyệt vắng thì ai thay?”

Với mỗi câu hỏi quyết định thật, ghi đối tượng, đầu ra, đầu vào, miền áp dụng, nguồn và phần chưa biết. Nêu câu nào đủ căn cứ mô hình hóa theo dữ liệu bài, câu nào cần khảo sát thêm và câu nào trước hết thuộc tác vụ/dữ kiện/đo lường.

### Gợi ý tự đối chiếu

Câu 1 là tên công việc quá rộng. Câu 2 cần tách cấp, người được giao, quyền lúc thao tác và người đã thực hiện. Câu 3 có thể thuộc D01; kết quả là không đạt điều kiện nguyên dương. Câu 4 là hành động sau kết luận. Câu 5 đặt sai tiền đề: khi thiếu chứng từ phải trả trước chọn cấp, không chọn sẵn một cấp. Câu 6 chưa có tiêu chí cuối cùng. Câu 7 là câu đo lường, chưa tự tạo hành động điều khiển. Câu 8 trước hết tra lịch sử. Câu 9 rõ và có đáp án giám đốc. Câu 10 là câu hỏi quyền/ngoại lệ chưa có chính sách, không tự điền người thay.

Một thẻ tốt cho câu 9 có thể theo D03 ở phần 6. Với câu 6/10, câu hỏi có giá trị nhưng trạng thái phù hợp là cần căn cứ thêm, không phải tự tạo logic.

## 12. Bài thực hành phần B: kết luận quyết định và dữ liệu đo

### Đề bài

Bảng sau là sáu lượt giả lập khác nhau. Các thời điểm cùng ngày, cùng múi giờ; mốc chốt 11:00. Số tiền có đơn vị đồng. Dữ liệu điều kiện và lần phân công đầu tiên được giả định đầy đủ trong phạm vi. Dấu “—” không phải 0.

| Lượt | Số tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| DM01 | 19.000.000 | Đủ | Trưởng bộ phận | 10:00 | 10:10 |
| DM02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 10:05 | 10:25 |
| DM03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| DM04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| DM05 | 25.000.000 | Đủ | Giám đốc | 10:10 | 10:40 |
| DM06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 11:00 | Trưởng bộ phận | 10:20 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của DM02. Bảng chưa cung cấp ai đã duyệt cuối cùng.

Thực hiện:

1. Nêu D03 có được hỏi cho từng lượt không và đầu ra mong đợi khi thuộc miền.
2. Chỉ ra kết quả quan sát nào không phải kết quả đúng theo căn cứ, dù hệ thống/người thực hiện đã tạo nó.
3. Định nghĩa mẫu số sai cấp lần đầu và tính tỷ lệ.
4. Định nghĩa chờ sau phân công, tính trung bình nhóm đã bắt đầu và tuổi chờ mở.
5. Nêu vì sao đầu ra D03 không đủ để tính chỉ số thực tế hoặc trả lời ai đã duyệt cuối cùng.
6. Nêu câu hỏi khác cần có dữ liệu nếu muốn đo tới khi đúng cấp bắt đầu.

### Gợi ý tự đối chiếu

**Miền và kết quả.** DM01/DM02/DM05/DM06 hợp lệ, đủ chứng từ nên D03 có ý nghĩa; kết quả mong đợi lần lượt trưởng bộ phận, giám đốc, giám đốc, trưởng bộ phận. DM03 không đạt điều kiện tiền; DM04 thiếu phải trả trước chọn cấp. Không dùng D03 cho hai lượt đó như thể đã đủ điều kiện. DM02 thực tế sai cấp; hành vi quan sát không sửa đáp án nghiệp vụ.

**Sai cấp lần đầu.** Định nghĩa dùng trong bài là số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp chia tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên. Mẫu số bốn lượt, một sai, tỷ lệ 1/4 = 25%. Sửa sau không xóa sai lần đầu. Không đưa DM03/DM04 vào mẫu số này.

**Chờ.** Chờ bằng lúc người nhận cùng lần phân công bắt đầu trừ lúc phân công. Ba chờ hoàn tất là 10, 20, 30 phút, trung bình 20 phút. DM06 có tuổi chờ mở 40 phút tại 11:00, báo riêng; không điền 0 hoặc đưa 40 vào trung bình như đã bắt đầu. Chưa có SLA để gọi 40 phút là vi phạm thời hạn.

**Dữ liệu thực tế.** D03 cho cấp yêu cầu, không cho cấp thực tế, thời điểm, người thao tác hoặc kết quả chấp thuận. Muốn đo cần dữ liệu thực thi liên kết đúng lượt/lần phân công. Muốn biết chờ tới khi đúng cấp bắt đầu phải có mốc bắt đầu tại đúng cấp sau chuyển; mốc người sai cấp bắt đầu của DM02 không thay thế được.

## 13. Đầu ra nhận diện quyết định nên để lại gì?

Trước khi xây mô hình chi tiết, BA nên có:

- Danh sách câu hỏi nghiệp vụ đã được tách rõ.
- Thẻ quyết định với đầu vào, đầu ra, miền áp dụng và người/hoạt động sử dụng kết quả.
- Thuật ngữ và dữ liệu được hiểu nhất quán.
- Nguồn quy tắc, trạng thái xác nhận và phần chưa có căn cứ.
- Ví dụ, ca biên và phản ví dụ để kiểm tra cách hiểu.
- Liên kết dự kiến tới quy trình mà không nhầm phụ thuộc thông tin với thứ tự hành động.
- Danh sách câu hỏi thuộc dữ kiện, tác vụ hoặc chỉ số để xử lý ở hiện vật phù hợp.

Không cần biến mọi câu hỏi thành một decision box ngay. Câu hỏi rõ giúp xác định phần nào nên mô hình hóa bằng DMN, phần nào cần dữ liệu/khảo sát và phần nào là việc quy trình thực hiện sau kết luận.

Nhận diện đúng quyết định là xác định kết quả cần suy ra trong điều kiện nào và nó được dùng để làm gì. Khi câu hỏi, miền áp dụng và loại kết quả rõ, việc xây logic và kiểm chứng sau đó có cơ sở để giữ đúng ý nghĩa nghiệp vụ.