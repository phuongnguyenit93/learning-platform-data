# Đánh giá tính tương thích khi chuyển mô hình giữa các DMN engine

Một mô hình DMN mở được trong công cụ mới chưa chắc đánh giá được đầy đủ; đánh giá được chưa chắc tạo cùng kiểu hoặc cùng ý nghĩa kết quả. Khác biệt có thể nằm ở phiên bản mô hình, ngôn ngữ biểu thức, hàm mở rộng, ánh xạ dữ liệu hoặc cách hệ thống gọi và nhận quyết định.

BA cần xác định phạm vi tương thích bằng bằng chứng: mô hình nào, engine/build nào, cấu hình nào, bộ đầu vào nào và kết quả nghiệp vụ nào. Việc chuyển đổi không chỉ là sửa namespace XML hoặc đổi một ký tự hit policy để công cụ thôi báo lỗi.

Bài học dùng các engine nguồn/đích hư cấu và dữ liệu phân luồng phiếu giả lập. Những bảng kết quả thử trong bài là tình huống học tập được cung cấp, chưa phải kết quả thực chạy trên sản phẩm cụ thể hoặc khuyến nghị lựa chọn nhà cung cấp.

## 1. Tách các lớp tương thích

| Lớp | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Đọc/nhập mô hình | Công cụ có đọc được cấu trúc, tên, quan hệ và biểu thức không? | Kết quả import, cảnh báo và đối chiếu mô hình trước/sau |
| Biên tập/xuất lại | Mở rồi lưu có giữ phần cần thiết không? | So các phần tử, kiểu, logic, imports và phần mở rộng liên quan |
| Đánh giá logic | Runtime có hiểu biểu thức và tính kết quả theo hợp đồng không? | Ca có kiểu, giá trị và kết quả cụ thể |
| Tích hợp | Bên gọi truyền/nhận đúng dữ liệu và chọn đúng quyết định/phiên bản không? | Payload, ánh xạ, định danh, dấu vết gọi |
| Vận hành | Có thể quản lý phiên bản, lỗi, dữ liệu và trách nhiệm trong phạm vi không? | Phương án chuyển tiếp, đối soát, theo dõi và bằng chứng sẵn sàng |

Không dùng một kết quả “import thành công” để đánh dấu cả năm lớp đạt. Một công cụ vẽ có thể hiển thị phần tử mà runtime của môi trường đó không thực thi; một runtime có thể chạy logic nhưng bản xuất lại làm mất thông tin cần quản lý.

Khả năng trao đổi XML là mục tiêu của DMN, còn các mức conformance phân biệt phạm vi ký pháp/ngôn ngữ được yêu cầu hỗ trợ. Phải đọc tuyên bố theo đúng phiên bản và phạm vi, không chỉ nhãn “hỗ trợ DMN”. [OMG DMN, scope và conformance](https://www.omg.org/spec/DMN/1.5/PDF#page=9).

## 2. Đánh giá tương thích và đúng nghiệp vụ theo hai chiều

Có hai câu hỏi độc lập:

1. Engine đích có giữ hành vi nguồn trong phạm vi cần giữ không?
2. Hành vi đó có đáp ứng quy tắc nghiệp vụ đang áp dụng không?

| Nguồn và đích | So với đáp án nghiệp vụ | Cách kết luận |
|---|---|---|
| Cùng kết quả đúng | Đạt trong ca/phạm vi đã kiểm | Có bằng chứng giữ hành vi và đúng quy tắc cho ca đó |
| Cùng kết quả sai | Không đạt quy tắc | So sánh hai engine không bắt được lỗi đã có ở nguồn |
| Khác nhau, đích đúng | Nguồn có thể sai hoặc hợp đồng thay đổi | Phải xác nhận đây là sửa lỗi/thay đổi được quản lý, không gọi là giữ nguyên mọi hành vi |
| Khác nhau, chưa có đáp án | Chưa đủ căn cứ | Làm rõ nguồn quy tắc và hợp đồng trước kết luận |
| Khác nhau, đích sai | Không đạt ở ca tương ứng | Khoanh vùng lỗi mô hình, dữ liệu, cấu hình hoặc tích hợp |

Không lấy engine nguồn làm đáp án tuyệt đối. Nó là đường cơ sở hành vi quan trọng để tìm khác biệt, nhưng có thể đang chứa lỗi hoặc một mặc định không đúng điều kiện nghiệp vụ.

Nếu sửa lỗi nguồn trong cùng đợt chuyển, cần tách ca mong đợi thay đổi khỏi ca cần giữ nguyên và giữ lý do. Không đổi đáp án sau khi xem kết quả chỉ để báo hết chênh lệch.

## 3. Đóng băng thông tin cần tái hiện

Trước khi so sánh, cần một hồ sơ phiên bản:

| Nội dung | Điều cần ghi |
|---|---|
| Mô hình | File/định danh, phiên bản nội dung, decision/BKM cần đánh giá |
| Đặc tả/ngôn ngữ | Phiên bản DMN, namespace, ngôn ngữ biểu thức ở phạm vi liên quan |
| Engine | Tên/build cụ thể, cấu hình, thư viện/hàm được đăng ký |
| Công cụ biên tập | Phiên bản dùng để mở, chuyển và xuất lại |
| Dữ liệu | Bộ đầu vào gốc, kiểu, đơn vị, phiên bản và cách mã hóa |
| Bên gọi | Định danh quyết định, imports, ánh xạ tham số và cách đọc kết quả |
| Thời gian | Múi giờ/cơ sở thời gian và mốc chốt được cung cấp |
| Bằng chứng | Kết quả, lỗi/cảnh báo và phần chưa thực hiện được |

Không cần đưa các chi tiết này vào luồng người dùng sản phẩm. Chúng phục vụ hồ sơ kỹ thuật và khả năng kiểm chứng của nhóm thay đổi.

Các hướng dẫn hoặc báo cáo tương thích phải gắn phiên bản. Một tính năng của phiên bản mới không tự có trong build đích đang được triển khai; một tài liệu cũ cũng không đủ để kết luận hành vi hiện tại.

## 4. Lập danh mục tính năng mô hình thực sự dùng

Không cần kiểm mọi tính năng DMN nếu mô hình không sử dụng chúng. Cũng không chỉ kiểm các dòng ngưỡng rồi bỏ cấu trúc/hàm bao bên ngoài.

| Nhóm cần kiểm kê | Ví dụ câu hỏi |
|---|---|
| Decision/input/BKM | Tên, định danh, kiểu và lời gọi có được giữ đúng không? |
| Imports/namespace | Các mô hình được tham chiếu có được tìm đúng và cùng phiên bản không? |
| Boxed expressions | Context, function, invocation, relation, filter/iterator đang dùng có được hỗ trợ ở thiết kế và runtime không? |
| Decision table | Hit policy, kiểu input/output, điều kiện, default và thứ tự cần thiết có được giữ không? |
| FEEL | Hàm chuẩn, chữ ký, phép toán, scope và kiểu kết quả nào được dùng? |
| Extension | Hàm riêng, tên escape, ngôn ngữ khác, tích hợp Java hoặc thành phần ngoài nào? |
| Dữ liệu | Số, chuỗi, Boolean, null/vắng, list/context và thời gian được ánh xạ thế nào? |
| Kết quả/API | Một giá trị, danh sách hay context; có lớp bao thông báo/lỗi nào? |

Một mô hình dùng Priority không nên bị đổi sang First chỉ vì runtime đích không hỗ trợ policy nguồn. Hai policy có ý nghĩa khác: ưu tiên giá trị đầu ra không đồng nghĩa thứ tự dòng. Tính năng hỗ trợ phải được kiểm theo sản phẩm/phiên bản cụ thể; các tài liệu engine có thể liệt kê một tập policy hữu hạn. [Ví dụ tài liệu hit policy của một engine](https://docs.camunda.io/docs/components/modeler/dmn/decision-table-hit-policy/).

Nếu phải viết lại logic, đó là công việc chuyển đổi có thể chấp nhận sau khi chứng minh tương đương trong phạm vi. Không coi nó là thay đổi vô hại chỉ vì đầu ra của một ca giống nhau.

## 5. Kiểm tra ngôn ngữ và phần mở rộng

### FEEL, S-FEEL và dialect

Cần xác định biểu thức đang được hiểu bằng ngôn ngữ nào. Một nơi hỗ trợ bảng với các phép kiểm đơn giản chưa tự đủ cho hàm, context hoặc biểu thức lặp đầy đủ.

Không đổi FEEL sang một dialect khác rồi mặc định mọi kết quả thiếu/sai kiểu giữ nguyên. B-FEEL có những khác biệt ngữ nghĩa với FEEL, đặc biệt ở các thao tác gặp null hoặc sai kiểu. Nếu một môi trường dùng dialect đó, phải giữ cấu hình ngôn ngữ và ca phân biệt rõ. [Tài liệu phân biệt FEEL và B-FEEL](https://www.ibm.com/docs/en/ibamoe/9.4.x?topic=reference-decision-model-notation-dmn).

Bài này chọn hợp đồng FEEL cho các ví dụ; không triển khai hoặc tự đổi dialect để loại kết quả null khỏi báo cáo.

### Tên hàm giống nhau chưa đủ

Một hàm được ghi là extension có thể không có ở đích hoặc đổi nghĩa giữa phiên bản. Ví dụ tài liệu `is defined` của một phiên bản cũ mô tả null được cung cấp vẫn là đã định nghĩa, trong khi tài liệu mới mô tả hành vi khác và ghi thay đổi không tương thích. [Tài liệu phiên bản cũ](https://unsupported.docs.camunda.io/8.1/docs/components/modeler/feel/builtin-functions/feel-built-in-functions-boolean/), [tài liệu hàm hiện được mô tả](https://docs.camunda.io/docs/components/modeler/feel/builtin-functions/feel-built-in-functions-boolean/).

Ví dụ này chỉ cho thấy phải kiểm phiên bản và hợp đồng, không khẳng định mọi engine có cùng hàm. Nếu mô hình cần phân biệt trường không tồn tại với trường có giá trị null, không tự thay bằng `x != null` rồi coi tương đương. Có thể phải giữ thông tin có mặt từ lớp tiếp nhận hoặc dùng cơ chế khác đã được kiểm chứng.

Cần phân loại từng extension: thay bằng logic có cùng nghĩa, cung cấp cơ chế tương ứng, thiết kế lại có xác nhận hoặc ghi chưa chuyển được. Không xóa lời gọi gây lỗi rồi gán một cấp mặc định.

## 6. Kiểu dữ liệu và lớp tích hợp có thể làm đổi kết quả

| Dữ liệu | Ca cần giữ | Rủi ro khi chuyển |
|---|---|---|
| Tiền | Số nguyên dương, 0, âm, phần lẻ, chuỗi số | Chuỗi được ép thành số ngầm; mất độ chính xác hoặc đơn vị |
| Boolean | true, false và trường hợp chưa có giá trị | null bị ép thành false rồi dùng nhánh nghiệp vụ khác |
| Mã trạng thái | COMPLETE/MISSING/UNVERIFIED và mã chưa biết | Cắt khoảng trắng/đổi mã không được xác nhận hoặc mặc định đủ |
| Context | Thuộc tính có, null, vắng và lồng nhau | Đổi tên/đường dẫn hoặc làm mất trạng thái có mặt |
| Danh sách | Rỗng, một, nhiều phần tử; phần tử null | Danh sách một phần tử bị gỡ lớp; không có dữ liệu bị biến thành [] |
| Thời gian | Mốc có ngày/offset, qua ngày, thời lượng | Đổi múi giờ/kiểu hoặc dùng chuỗi thay giá trị thời gian |
| Đầu ra | Chuỗi cấp, context hoặc danh sách | Bên gọi lấy nhầm thuộc tính hoặc coi null là cấp mặc định |

Tên field có thể vẫn giống nhưng ý nghĩa đã đổi. `amountVnd = 20` không bằng 20 triệu nếu đơn vị hợp đồng là đồng. Cấp yêu cầu trong kết quả mô hình khác cấp thực tế đã được giao.

Đối với số tiền, cần kiểm điều kiện nguyên trên giá trị. `20000000.0` vẫn nguyên về giá trị; `20000000.5` không nguyên. Không dùng định dạng hiển thị hoặc làm tròn tự động để sửa dữ liệu rồi coi đáp ứng quy tắc.

Khi API bọc đầu ra, so sánh cả kiểu/kết cấu có ý nghĩa. Một bên trả `"DIRECTOR"`, bên khác trả `{"requiredLevel":"DIRECTOR"}` có thể cần adapter rõ. Không gọi hai payload tương đương chỉ vì có cùng từ DIRECTOR ở bên trong.

## 7. Bảo vệ quy tắc của bài khi chuyển engine

Căn cứ giả lập:

1. Kiểm tra tiền là số nguyên dương trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước chọn cấp.
3. Hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng.

Phần kiểm tiền có thể được mô tả bằng FEEL:

```feel
if amountVnd instance of number
then amountVnd > 0 and floor(amountVnd) = amountVnd
else false
```

Phần ngưỡng chỉ gọi sau tiền hợp lệ và chứng từ đủ:

```feel
if amountVnd < 20000000
then "HEAD"
else "DIRECTOR"
```

Các biểu thức là minh họa, chưa thực chạy trong bài. Kiểm tương thích cần cả miền gọi; gọi biểu thức thứ hai với tiền 0 hoặc hồ sơ thiếu rồi nhận một cấp không phải hành vi được phép dùng.

Nếu chuyển context/conditional sang dạng khác, không tính sẵn cấp trong mọi nhánh. Nếu tách BKM, phải giữ ánh xạ tham số đúng phiên bản dữ liệu. Nếu bảng dùng U, không đổi sang F để che chồng lấn tại mốc 20 triệu.

BPMN/cách gọi phải giữ thứ tự tiền trước, chứng từ sau khi tiền đạt, chọn cấp sau đủ. DMN engine chạy cùng logic ngưỡng không tự chứng minh quy trình bên ngoài giữ thứ tự đó.

## 8. Xây bộ ca có đáp án và quy tắc so sánh

Một ca cần ghi:

- Mô hình/decision/phiên bản và engine/cấu hình.
- Đầu vào gốc cùng kiểu, đơn vị, dữ liệu có mặt/vắng.
- Đáp án nghiệp vụ hoặc hợp đồng được xác nhận cho ca.
- Kết quả nguồn, kết quả đích và lỗi/cảnh báo nếu có.
- Quy tắc so sánh: điều gì phải bằng, điều gì được phép khác về biểu diễn.
- Kết luận, nguyên nhân đã xác minh hay còn giả thuyết.

Bộ ca nên gồm:

| Nhóm | Ca phân biệt cần có |
|---|---|
| Giá trị bình thường/biên | Dưới, đúng, trên 20 triệu; tiền nhỏ nhất hợp lệ |
| Điều kiện tiền | 0, âm, dương không nguyên, số biểu diễn có `.0` |
| Hồ sơ | Đủ, thiếu, chưa xác minh; không kiểm tra khi tiền sai theo process |
| Dữ liệu | Chuỗi/number, null/vắng, mã lạ, thuộc tính lồng |
| Hit policy | Không hit, một hit, nhiều hit nếu miền/policy cho phép |
| List/Collect | Thứ tự có/không ý nghĩa, hai giá trị bằng nhau độc lập, kiểu một/nhiều kết quả |
| Function/BKM | Tham số theo tên/vị trí, imports và scope |
| Thời gian | Qua ngày, offset, khoảng 0/âm, mốc chốt và trạng thái mở |
| Tích hợp | Định danh quyết định/bản chạy, ánh xạ input/output và phản hồi không đánh giá được |

Có thể tham khảo các mô hình, đầu vào và kết quả mong đợi trong [DMN Technology Compatibility Kit](https://github.com/dmn-tck/tck). Bộ tham khảo không thay ca nghiệp vụ, cấu hình và API thật của mô hình đang chuyển; kết quả cần gắn với phiên bản/phạm vi được kiểm.

Không cần nhân mọi tổ hợp vô nghĩa thành ca. Cần đủ ca để phân biệt các khác biệt ảnh hưởng mô hình, cùng phần chưa được bao phủ.

## 9. So kết quả theo nghĩa, không chỉ chuỗi JSON

Một quy tắc so sánh có thể là:

| Kết quả | Cách so cần thống nhất |
|---|---|
| Chuỗi cấp | Mã/ý nghĩa phải đúng hợp đồng; không tự chuẩn hóa mã lạ |
| Số tiền | So giá trị và đơn vị, không chỉ định dạng `.0` hoặc chữ số hiển thị |
| Khoảng chờ | Cùng mốc và đơn vị; phân biệt tổng phút với thành phần phút |
| Context | So các thành phần/kiểu cần thiết; thứ tự tên thuộc tính không phải ý nghĩa mặc định |
| C không có thứ tự | So phần tử và số lần xuất hiện theo hợp đồng, không ép thứ tự dòng |
| R hoặc danh sách có thứ tự nghiệp vụ | Giữ thứ tự như một phần kết quả |
| Null/lỗi/không đánh giá | So cả ý nghĩa/trạng thái, không đổi tất cả thành 0 hoặc [] |

Hai đầu ra 2 bằng nhau trong Collect có thể là hai đóng góp riêng. Không dùng tập giá trị phân biệt để so rồi bỏ mất số lần xuất hiện. Ngược lại, nếu chỉ có thứ tự khác trong C không toán tử, đó không tự là sai nghiệp vụ khi hợp đồng không cam kết thứ tự.

Có thể cần một lớp chuẩn hóa trình bày để so sánh, nhưng không được che khác biệt ngữ nghĩa. Mọi chuyển đổi giữa dữ liệu nguồn và kết quả so nên có thể truy vết.

## 10. Tình huống thử giả lập: giống nguồn nhưng chưa đúng quy tắc

Bảng dưới là kết quả hư cấu được cung cấp để luyện đánh giá, không phải kết quả chạy thật. Các ca có tiền theo đơn vị đồng và trạng thái chứng từ có căn cứ theo mô tả. HEAD/DIRECTOR là mã cấp; SUPPLEMENT là kết luận cần bổ sung, không phải thông báo đã gửi.

| Ca | Dữ liệu | Mong đợi theo căn cứ | Engine nguồn giả lập | Engine đích sau chuyển giả lập |
|---|---|---|---|---|
| C1 | 19.999.999, đủ | HEAD | HEAD | HEAD |
| C2 | 20.000.000, đủ | DIRECTOR | HEAD | HEAD |
| C3 | 25.000.000, thiếu | SUPPLEMENT, chưa có cấp | SUPPLEMENT, cấp null | SUPPLEMENT, cấp DIRECTOR |
| C4 | 0, chưa kiểm chứng từ | Tiền không đạt, chưa có cấp | Không đạt, cấp null | Không đạt, cấp HEAD |
| C5 | 20.000.000,5 là giá trị số, đủ đã được cung cấp trong fixture | Tiền không nguyên, chưa chọn cấp | Không đạt, cấp null | Không đạt, cấp null |
| C6 | Tiền hợp lệ, chứng từ UNVERIFIED | Chưa đủ căn cứ chọn cấp | Chưa đánh giá cấp | Chưa đánh giá cấp |

C5 có trạng thái chứng từ được cung cấp như dữ liệu ca; điều đó không cho phép thực hiện công việc kiểm chứng từ trước kiểm tra tiền. Logic cấp vẫn không được gọi cho tiền không nguyên.

### Kết luận từng ca

- C1 có bằng chứng giống nguồn và đúng trong ca này.
- C2 giữ cùng kết quả nhưng cả hai sai mốc. Không thể kết luận nghiệp vụ đạt từ so nguồn/đích.
- C3 khác về việc đã tạo cấp cho nhánh thiếu; trạng thái SUPPLEMENT không che vi phạm điều kiện chọn trước.
- C4 có cấp ở nhánh tiền sai, không đáp ứng hợp đồng. Cần tìm nơi tạo mặc định hoặc gọi sai, chưa tự kết luận lỗi nằm trong engine.
- C5/C6 có bằng chứng kết quả trong ca, nhưng các hành vi xử lý cuối chưa được cung cấp đầy đủ ngoài điều không chọn cấp.

C2 có thể là lỗi hiện có cần sửa; nếu sửa trong đợt chuyển thì ghi kết quả đích dự kiến khác nguồn ở ca này và căn cứ. C3/C4 có thể do adapter, mô hình chuyển, thứ tự gọi hoặc runtime; phải khoanh vùng trước khi kết luận nguyên nhân.

## 11. Khoanh vùng khác biệt theo chuỗi thực thi

Khi có khác biệt, so lần lượt:

1. Có đang gọi cùng decision và đúng bản mô hình không?
2. Đầu vào tới engine có cùng giá trị, kiểu, đơn vị và cấu trúc không?
3. Cấu hình ngôn ngữ/extension có đúng như đã kiểm kê không?
4. Các biểu thức và bảng sau import/export có giữ điều kiện, output và policy không?
5. Tham số BKM/imports và scope có được ánh xạ đúng không?
6. Kết quả thô từ engine là gì, có cảnh báo/lỗi nào?
7. Lớp tích hợp có gỡ danh sách, đổi null, điền cấp hoặc sửa thời gian không?
8. Process có gọi logic ở cùng điểm và điều kiện trước không?

Giữ một ca tối thiểu tái hiện khác biệt, rồi thêm ngữ cảnh cần để xác nhận ảnh hưởng. Không sửa nhiều lớp cùng lúc rồi mất khả năng biết điều gì làm kết quả đổi.

Nếu tính năng đích chưa hỗ trợ, có thể chọn cách diễn đạt tương đương, giữ một thành phần phù hợp hoặc điều chỉnh phạm vi có xác nhận. Mỗi cách cần ca và bằng chứng; không đưa mô hình tới trạng thái “không báo lỗi” bằng cách bỏ điều kiện bắt buộc.

## 12. Chuyển đổi và chạy đối chiếu mà không tạo tác động trùng

Có thể chạy hai cơ chế để đối chiếu kết quả nếu môi trường và phạm vi cho phép. Phải xác định cơ chế nào chỉ tính/ghi quan sát và cơ chế nào có quyền tạo tác động thật.

Không để cùng một lượt phân công hai lần vì cả engine nguồn và đích đều được nối vào tác vụ giao việc. Một kết quả decision không có tác động bên ngoài tự thân vẫn có thể kích hoạt tác động qua lớp tích hợp.

Tại thời điểm chuyển cần giữ:

- Lượt/phiếu, lần phân công và dữ liệu đầu vào tương ứng.
- Bản mô hình/quy tắc/engine dùng cho từng lần quyết định.
- Lịch sử sai lần đầu và các lần sửa, không ghi đè quá khứ.
- Việc đang mở, người/cấp đang nhận và trách nhiệm tiếp tục được xác nhận.
- Cách đối soát số lượng/trạng thái và phương án khi thử nghiệm không đạt.

Không tự đóng việc đang chờ để bản đích chỉ có case mới. Không áp quy tắc hiện tại ngược vào lịch sử rồi đổi mọi kết quả cũ thành đúng. Quyền sửa/cách áp dụng cho việc mở cần quyết định thực tế, chưa được cung cấp trong bài.

## 13. Ví dụ độc lập về dữ liệu gửi lại khi chuyển

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả định hai yêu cầu duy nhất đã thành công đúng một lần, không có giao dịch khác.

Chuyển engine/hệ thống không được biến lịch sử bản nhận thành ba yêu cầu hoàn mới. Tổng hoàn nghiệp vụ đúng là 500.000 đồng, còn 400.000 đồng. Nếu replay dữ liệu phục vụ đối chiếu, cần xác định nó chỉ tính lại kết quả hay tạo giao dịch thực tế; không để xử lý lại gây hoàn thêm 200.000 đồng.

Khóa yêu cầu, event vòng đời và lần nhận khác nhau. Không khử trùng theo số tiền hoặc mã đơn hàng đơn độc; cùng khóa khác nội dung cần đối soát. Đây là yêu cầu dữ liệu/tác động lặp, không tự được một engine DMN giải quyết chỉ vì mô hình import thành công.

API giao hàng là ví dụ độc lập khác: sự kiện đến sai thứ tự, trùng hoặc thất lạc, đối soát theo mã vận đơn + mã sự kiện. Giữ khóa, nội dung và nguồn thời gian khi chuyển; khác vận đơn không gộp; cùng khóa khác nội dung phải đối soát. Không lấy thứ tự replay/nhận làm thứ tự nghiệp vụ hoặc coi thiếu event là chưa từng có hoạt động.

Hai ví dụ không cộng vào mẫu số phân luồng phiếu dưới đây. Chúng minh họa sự cần thiết phải kiểm cả lớp dữ liệu và tác động bên ngoài decision.

## 14. Bài thực hành phần A: hồ sơ tương thích

### Đề bài

Chuẩn bị một hồ sơ đánh giá cho hai engine hư cấu S và T, chưa có kết quả thực chạy. Không điền tên/version sản phẩm thật. Hãy:

1. Liệt kê thông tin phiên bản, cấu hình, mô hình, ngôn ngữ và tích hợp cần có.
2. Lập ma trận các tính năng thực dùng: input, bảng U, context, function/BKM, invocation và hàm thời gian.
3. Thêm một hàm extension cần xác minh, giữ riêng không hỗ trợ với chưa có bằng chứng.
4. Chọn ca tiền sai, đúng mốc, thiếu/chưa xác minh chứng từ, null/vắng và thời gian.
5. Đặt quy tắc so scalar/context/list, gồm C không cam kết thứ tự và số lần xuất hiện phần tử.
6. Đánh giá C1–C6 theo hai trục giống nguồn/đúng nghiệp vụ.
7. Chọn một khác biệt và nêu chuỗi dữ liệu cần thu để khoanh vùng trước sửa.
8. Viết phạm vi kết luận có thể đưa ra khi mới import được nhưng chưa chạy ca/tích hợp.

### Gợi ý tự đối chiếu

Hồ sơ cần build/cấu hình cụ thể, mô hình và ngôn ngữ, phụ thuộc, payload/kiểu/đơn vị, đầu ra và mốc thời gian. Ma trận nên có trạng thái hỗ trợ theo tài liệu, đã minh chứng trên ca, chưa minh chứng, cần chuyển đổi hoặc chưa hỗ trợ. Không trộn một tuyên bố tính năng với kết quả thực thi đã đạt.

C2 là ví dụ giống nguồn nhưng sai nghiệp vụ. C3/C4 không đáp ứng hợp đồng/miền dù có một trạng thái báo lỗi/bổ sung; cần so mô hình, dữ liệu, lời gọi, kết quả thô và adapter. Không mặc định engine gây lỗi. C5/C6 hỗ trợ kết luận ca tương ứng nhưng chưa bổ sung chính sách xử lý cuối còn thiếu.

Import được mới chứng minh phần đọc trong phạm vi đã xem. Chưa có cơ sở gọi tương thích hành vi, tích hợp hoặc sẵn sàng vận hành. Không sửa hit policy/ngôn ngữ/default chỉ để bỏ cảnh báo rồi mở rộng kết luận.

## 15. Bài thực hành phần B: giữ chỉ số khi chuyển môi trường

### Đề bài

Có bảy lượt giả lập khác nhau. Tiền là giá trị số, đơn vị đồng. Các mốc đều ngày 2026-12-15, offset +07:00; mốc chốt 10:00. Tiền/chứng từ/cấp lần đầu đủ căn cứ đối chiếu trong phạm vi; riêng nguồn mốc bắt đầu V07 chưa đủ xác minh. Dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| V01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| V02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| V03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| V04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| V05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| V06 | 18.000.000 | Đủ; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | Chưa bắt đầu, đã xác nhận |
| V07 | 19.000.000 | Đủ; nguồn mốc bắt đầu thiếu | Trưởng bộ phận | 09:30 | Chưa rõ |

Không có mốc đúng cấp bắt đầu sau chuyển lại V02. Chưa có ai đã duyệt cuối cùng.

Dùng định nghĩa:

> Sai cấp lần đầu = lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên đã xác minh.

> Chờ hoàn tất = lúc người nhận cùng lần đầu bắt đầu − lúc phân công lần đầu.

Thực hiện:

- Tính tỷ lệ sai cấp, trung bình chờ hoàn tất, tuổi chờ mở đã xác nhận và số chưa đủ dữ liệu chờ.
- Nêu dữ liệu/kiểu nào phải được giữ khi chuyển để phép tính cùng nghĩa.
- Đánh giá adapter tự đổi startedAt trống thành mốc chốt, và adapter sửa cấp đầu của V02 thành cấp đúng.
- Nêu ca để phát hiện đổi offset, mất định danh lần phân công hoặc scalar/list bị ánh xạ sai.
- Giải thích vì sao đầu ra decision đúng không tự sửa dữ liệu lịch sử hoặc chứng minh quyền duyệt cuối.

### Gợi ý tự đối chiếu

**Mẫu số và cấp.** V01/V02/V05/V06/V07 là năm lượt hợp lệ, đủ chứng từ có phân công đầu tiên đã xác minh. V02 sai, tỷ lệ 1/5 = 20%. V07 đủ dữ liệu cấp dù chưa đủ dữ liệu chờ. V03/V04 không thuộc mẫu số này; sửa sau không xóa sai lần đầu.

**Chờ.** Ba chờ hoàn tất 10,20,30 phút, trung bình 20 phút. V06 có tuổi chờ mở 40 phút tại 10:00. V07 là một lượt chưa đủ dữ liệu chờ, không tự coi mở 30 phút hoặc điền 0. Báo ba nhóm riêng. Chưa có SLA để gọi 40 phút là vi phạm thời hạn.

**Giữ nghĩa dữ liệu.** Cần khóa lượt/lần phân công, tiền/chứng từ tại quyết định, cấp thực tế/lịch sử, ngày giờ/offset và trạng thái nguồn. Mốc chốt không phải startedAt. Đổi ô vắng thành mốc chốt tạo sự kiện bắt đầu giả; sửa cấp cũ làm mất bằng chứng chất lượng lần đầu. Chỉ số sau đó không còn so được cùng định nghĩa.

**Ca tích hợp.** Dùng mốc qua ngày/có offset với số phút mong đợi; hai lần phân công của cùng lượt có mốc riêng; một kết quả đơn và danh sách một/nhiều phần tử để kiểm lớp bao. Không dựa vào cùng số dòng hoặc từ DIRECTOR xuất hiện trong payload để kết luận ánh xạ đúng.

**Giới hạn.** Chưa có mốc đúng cấp bắt đầu sau chuyển V02 hoặc dữ liệu người/quyền lúc duyệt để kết luận thêm. Mô hình đúng chỉ cho kết quả mong đợi, không tự tạo các bằng chứng thực tế còn thiếu.

## 16. Viết kết luận tương thích có phạm vi

Một mẫu kết luận phù hợp là:

> Với mô hình, engine/build, cấu hình và bộ dữ liệu đã ghi nhận, các ca được liệt kê cho kết quả đúng kiểu/giá trị theo hợp đồng, ngoại trừ các khác biệt còn mở. Phần import, logic, tích hợp và vận hành được kết luận riêng. Những nhánh, extension hoặc dữ liệu chưa kiểm chứng không được coi là đạt. Lỗi đã có ở nguồn được quản lý theo căn cứ nghiệp vụ, không lấy việc hai kết quả giống nhau làm bằng chứng đúng.

Hồ sơ cần giữ danh mục ca, kết quả, khác biệt, quyết định xử lý, phiên bản và phần chưa đủ bằng chứng. Nếu thay engine/build, dialect, adapter hoặc mô hình, xem lại các ca bị tác động theo rủi ro và phụ thuộc thực tế.

Không nhất thiết mọi khác biệt trình bày đều ngăn chuyển; cũng không bỏ qua khác biệt làm đổi điều kiện, kiểu, mặc định hoặc lịch sử. Điều cần là giải thích được vì sao một thay đổi giữ hoặc thay ý nghĩa và ai có căn cứ xác nhận trong phạm vi.

Đánh giá tương thích có giá trị khi bảo vệ cùng kết quả nghiệp vụ qua mô hình, dữ liệu và cách gọi. Import thành công là một bằng chứng ban đầu; kết luận sử dụng cần các ca đúng nghĩa, nguồn đáp án và kiểm soát chuyển tiếp phù hợp.