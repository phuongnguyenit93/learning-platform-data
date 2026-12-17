# Phân biệt Decision Requirements Diagram và logic quyết định

Một mô hình DMN có thể cho thấy quyết định nào cần dữ liệu hoặc kết quả nào, nhưng người đọc vẫn chưa biết cách tính ra câu trả lời. Ngược lại, một bảng quy tắc có thể tính đúng cấp duyệt nhưng chưa cho thấy nó thuộc quyết định nào, dùng nguồn nào và được quy trình gọi khi nào.

BA cần phân biệt sơ đồ yêu cầu quyết định với nội dung logic bên trong. Bài học sử dụng duyệt phiếu đề nghị chi để làm rõ Decision Requirements Diagram (DRD), logic quyết định và mối liên hệ với luồng BPMN. Các tên trường, mã quyết định và cấu trúc kết quả là quy ước thực hành, không phải một mô hình DMN đã được xuất để thực thi.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Giải thích DRD thể hiện điều gì và không thể hiện điều gì.
- Phân biệt input data, decision, business knowledge model và knowledge source.
- Đọc các quan hệ phụ thuộc cơ bản.
- Tách yêu cầu thông tin khỏi biểu thức hoặc bảng tính kết quả.
- Phân biệt phụ thuộc logic với thứ tự công việc trong BPMN.
- Giữ điều kiện đầu vào trước khi tạo kết quả cấp duyệt.
- Kiểm chứng cả sơ đồ, logic và nơi sử dụng kết quả.

## 2. Ba câu hỏi thuộc ba lớp khác nhau

| Lớp | Câu hỏi chính | Ví dụ |
|---|---|---|
| DRD | Quyết định cần thông tin, kết quả hoặc tri thức nào? | “Cấp duyệt?” cần số tiền và kết quả đủ điều kiện |
| Logic quyết định | Từ đầu vào, xác định kết quả như thế nào? | Đủ điều kiện và từ 20 triệu → giám đốc |
| Quy trình | Ai thực hiện, vào lúc nào, chờ và bàn giao ra sao? | Kiểm tra số tiền trước, chứng từ sau, rồi mới chọn và phân công cấp |

DRD là một cách thể hiện mô hình yêu cầu quyết định. Nó giúp thấy cấu trúc và quan hệ phụ thuộc; không phải toàn bộ nội dung logic của mô hình.

Một mũi tên từ quyết định A đến quyết định B nói B cần kết quả của A. Nó không tự mô tả một người phải hoàn tất task nào, thời gian chờ hay việc hệ thống được phép tạo phân công vào lúc nào.

## 3. DMN và vai trò của DRD

DMN — Decision Model and Notation — hỗ trợ mô hình hóa quyết định và logic liên quan. Trong đó, DRD giúp tổ chức các thành phần cần cho quyết định. Logic có thể được diễn đạt bằng bảng quyết định, biểu thức hoặc cấu trúc được mô hình hỗ trợ.

Có thể hình dung:

```text
DRD: bản đồ các nhu cầu và phụ thuộc
Logic: nội dung xác định kết quả trong các thành phần
BPMN/quy trình: cách công việc được tổ chức và sử dụng kết quả
```

Đây là cách giải thích khái niệm, không phải ba phần thay thế cho nhau. Một DRD rõ vẫn có thể chứa logic sai ngưỡng. Một bảng tính đúng vẫn có thể bị gọi trước khi đầu vào được phép dùng.

## 4. Các thành phần cơ bản của DRD

### 4.1. Decision — quyết định

Decision biểu diễn một câu hỏi nghiệp vụ cần câu trả lời. Trong ký pháp, nó thường được thể hiện bằng hình chữ nhật.

Ví dụ:

- Phiếu đã đủ điều kiện chọn cấp chưa?
- Cấp nào phải xem xét phiếu?

Tên quyết định nên diễn đạt kết quả cần xác định. Không đặt tên quá chung như “Xử lý hồ sơ” nếu chưa biết câu hỏi là gì.

Một decision có logic bên trong hoặc liên kết tới logic cần thiết. Vẽ hình chữ nhật chưa tự xác định cách tính kết quả.

### 4.2. Input data — dữ liệu đầu vào

Input data biểu diễn thông tin được cung cấp cho quyết định, thường có hình bo tròn trong DRD.

Ví dụ:

- Số tiền đã xác thực, tính bằng đồng Việt Nam.
- Kết quả kiểm tra số tiền.
- Kết quả xác nhận chứng từ.

Input data không tự là hoạt động kiểm tra. Một nút tên “Kết quả chứng từ” chỉ nói quyết định cần thông tin đó, chưa mô tả ai kiểm tra chứng từ hoặc tiêu chí nào đã dùng.

Cần từ điển dữ liệu để hiểu kiểu, đơn vị, trạng thái và phiên bản.

### 4.3. Business knowledge model — BKM

BKM biểu diễn tri thức nghiệp vụ có thể được sử dụng để thực hiện quyết định, thường theo dạng logic có tham số.

Ví dụ, một BKM **Phân cấp theo ngưỡng** nhận số tiền đã xác thực và trả vai trò. Decision **Cấp duyệt của phiếu** có thể sử dụng BKM đó sau khi điều kiện đánh giá đã đạt.

BKM không mặc nhiên là một API bên ngoài. Nó là thành phần mô hình tri thức/logic; việc triển khai được tổ chức ở đâu là vấn đề thiết kế giải pháp.

Không bắt buộc tạo BKM riêng cho mọi biểu thức ngắn. Nên dùng khi sự phân tách giúp hiểu, dùng lại hoặc quản lý logic.

### 4.4. Knowledge source — nguồn tri thức/căn cứ

Knowledge source thể hiện nguồn có vai trò làm căn cứ hoặc thẩm quyền cho nội dung liên quan.

Trong bài, có thể đặt một knowledge source tên **Căn cứ duyệt chi của bài thực hành**, tham chiếu các dữ kiện đã được giao. Không tự đặt tên văn bản chính sách thật, người ký hoặc ngày hiệu lực khi chưa có.

Knowledge source khác input data:

- Input data cung cấp giá trị cho một lần đánh giá.
- Knowledge source chỉ căn cứ của cách quyết định hoặc tri thức liên quan.

Nguồn tri thức không tự đưa một số tiền vào biểu thức và không tự trở thành logic thực thi.

## 5. Các quan hệ cần đọc đúng

| Quan hệ | Ý nghĩa cơ bản trong ví dụ | Không nên hiểu thành |
|---|---|---|
| Information requirement | Decision cần input data hoặc kết quả decision khác | Sequence flow giữa các task |
| Knowledge requirement | Decision hoặc logic liên quan sử dụng một BKM | Một bên gửi hồ sơ qua mạng |
| Authority requirement | Thành phần có căn cứ/thẩm quyền từ nguồn tri thức | Giá trị đầu vào hoặc lệnh thực hiện công việc |

Khi vẽ bằng công cụ, dùng đúng ký hiệu quan hệ và loại phần tử được hỗ trợ. Bài tập trung vào ý nghĩa, không dùng một đường nối bất kỳ để thay cho quan hệ DMN.

### 5.1. Hướng quan hệ thông tin

Nếu **Đủ điều kiện?** cung cấp kết quả cho **Cấp duyệt?**, quan hệ thông tin hướng từ quyết định đủ điều kiện đến quyết định cấp duyệt.

Đó là phụ thuộc: quyết định cấp cần biết kết quả đủ điều kiện. Nó chưa tự nói phải tạo một công việc cho người duyệt hoặc chờ người nào.

### 5.2. Quan hệ tri thức không phải dữ liệu trường hợp

Một BKM có thể được gọi với dữ liệu của phiếu để tính kết quả. Quan hệ knowledge requirement nói quyết định sử dụng tri thức đó, còn các giá trị cụ thể vẫn cần được cung cấp đúng.

Vẽ BKM **Phân cấp** không thay cho việc khai báo số tiền, đơn vị và điều kiện được gọi.

## 6. Căn cứ duyệt chi phải giữ trong mô hình

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp không đồng nghĩa đồng ý khoản chi. Bài chưa có danh mục chứng từ, SLA, ủy quyền hoặc chính sách tự duyệt.

### 6.1. Phạm vi mô hình quyết định của bài

Mô hình minh họa nhận kết quả kiểm tra đầu vào đã được xác nhận trong quy trình:

- Kiểm tra số tiền đã diễn ra trước.
- Chỉ khi số tiền hợp lệ mới kiểm tra chứng từ.
- Các kết quả gắn với cùng phiếu và lần gửi.
- Mô hình quyết định không tự xác minh mọi nội dung chứng từ.

Người đề nghị sửa/bổ sung và kế toán xác nhận đầu vào là giả định tổ chức thực hành. Sau gửi lại, dùng dữ liệu hiện tại và kiểm tra lại từ số tiền trước.

Cách giới hạn này giúp không nhầm một input data trong DRD với công việc thực tế tạo ra nó.

## 7. DRD minh họa cho hai quyết định

### 7.1. Thành phần

| Mã | Loại | Tên | Nội dung cần hiểu |
|---|---|---|---|
| I1 | Input data | Kết quả kiểm tra số tiền | Hợp lệ/không hợp lệ/chưa xác nhận, theo cùng lần gửi |
| I2 | Input data | Kết quả xác nhận chứng từ | Đủ/thiếu/chưa xác nhận, theo cùng lần gửi |
| I3 | Input data | Số tiền đã xác thực, VND | Số nguyên dương dùng cho ngưỡng |
| D1 | Decision | Phiếu đủ điều kiện chọn cấp chưa? | Xác định mức sẵn sàng từ các kết quả đầu vào |
| D2 | Decision | Cấp duyệt của phiếu là gì? | Chỉ tạo cấp khi đủ điều kiện |
| K1 | BKM, nếu tách để quản lý | Phân cấp theo ngưỡng | Logic dưới 20 triệu/từ 20 triệu |
| S1 | Knowledge source | Căn cứ duyệt chi của bài | Nguồn các quy tắc đã được cung cấp |

I3 không được tạo bằng cách làm tròn một số tiền không hợp lệ. Nếu giá trị hoặc kết quả xác thực mâu thuẫn, cần xử lý hợp đồng dữ liệu, chưa chọn cấp.

### 7.2. Phác thảo quan hệ

Sơ đồ chữ dưới đây là **minh họa quan hệ khái niệm, không phải bản vẽ đầy đủ ký pháp DRD**:

```text
I1: Kết quả kiểm tra số tiền ---- information ----+
                                                  +--> D1: Đủ điều kiện?
I2: Kết quả xác nhận chứng từ -- information ----+

D1: Đủ điều kiện? -------------- information ----+
                                                  +--> D2: Cấp duyệt?
I3: Số tiền đã xác thực -------- information ----+

K1: Phân cấp theo ngưỡng -------- knowledge ---------> D2
S1: Căn cứ duyệt chi ------------ authority ---------> K1
```

Nếu không tách K1, logic ngưỡng có thể được đặt trực tiếp trong D2. Khi đó vẫn cần biết căn cứ và các đầu vào. Không thêm BKM chỉ để sơ đồ có đủ loại hình.

DRD trả lời D2 cần gì. Nó chưa hiển thị các điều kiện bên trong D1, ngưỡng cụ thể bên trong K1 hoặc cơ chế không tạo cấp khi chưa đủ điều kiện. Những nội dung đó phải nằm trong logic và hợp đồng tương ứng.

## 8. Logic của D1: xác định đủ điều kiện

Logic D1 sử dụng kết quả kiểm tra, không thay các hoạt động kiểm tra thực tế trong quy trình.

Một bảng diễn đạt nghiệp vụ:

| Kết quả số tiền | Kết quả chứng từ | Kết quả D1 |
|---|---|---|
| Không hợp lệ | Không cần dùng để xác định đủ điều kiện | Chưa đủ điều kiện |
| Chưa xác nhận | Bất kỳ kết quả hiện có | Chưa xác nhận đủ điều kiện |
| Hợp lệ | Thiếu | Chưa đủ điều kiện |
| Hợp lệ | Chưa xác nhận | Chưa xác nhận đủ điều kiện |
| Hợp lệ | Đủ | Đủ điều kiện |

Bảng minh họa nghĩa nghiệp vụ, chưa bao gồm toàn bộ khai báo kiểu và cấu hình để thực thi DMN.

Cụm “không cần dùng” ở hàng số tiền không hợp lệ không có nghĩa được phép kiểm tra chứng từ trước. Nó chỉ cho biết kết quả đủ điều kiện đã không đạt do số tiền. Quy trình vẫn phải giữ thứ tự kiểm tra đã cho.

Cần phân biệt:

- **Chưa đủ:** đã có kết quả cho thấy điều kiện chưa đạt.
- **Chưa xác nhận:** chưa có đủ kết quả để kết luận.
- **Đủ:** cả số tiền và chứng từ đã được xác nhận phù hợp.

Hai trạng thái đầu đều chưa được tạo cấp duyệt, nhưng nguyên nhân và hành động tiếp theo có thể khác.

## 9. Logic của D2 và K1: chọn đúng cấp

### 9.1. Điều kiện bảo vệ trước phần phân cấp

Một mô tả logic bằng mã giả:

```text
Nếu D1 chưa phải "Đủ điều kiện":
    Không đánh giá phần phân cấp để tạo vai trò.
    Chưa có cấp duyệt.

Nếu D1 là "Đủ điều kiện":
    Xác nhận số tiền thuộc dữ liệu đã kiểm tra của cùng lần gửi.
    Áp dụng bảng phân cấp theo ngưỡng.
```

Đây là mã giả giải thích ý nghĩa, không phải biểu thức FEEL hoặc mã DMN thực thi.

Luồng đúng chỉ gọi phần chọn cấp sau khi đủ điều kiện. Nếu một điểm vào cho phép yêu cầu đánh giá mô hình rộng hơn, logic/hợp đồng vẫn phải bảo đảm không phát ra vai trò cho phiếu chưa đủ. Mũi tên từ D1 sang D2 không tự thay điều kiện này.

Trong dữ liệu kết quả, có thể dùng một trạng thái “chưa đánh giá cấp” và giá trị cấp chưa có theo hợp đồng thiết kế. Không coi đó là một vai trò mặc định.

### 9.2. Logic ngưỡng

Chỉ với phiếu đủ điều kiện:

| Số tiền đã xác thực | Cấp theo quy tắc |
|---:|---|
| < 20.000.000 đồng | Trưởng bộ phận |
| >= 20.000.000 đồng | Giám đốc |

Nếu K1 là thành phần có tham số, nó nhận số tiền đã xác thực và trả vai trò. D2 chỉ sử dụng K1 trong điều kiện cho phép.

Không dùng “mọi trường hợp còn lại → giám đốc” để xử lý đầu vào thiếu hoặc sai. Các giá trị ngoài hợp đồng cần được làm rõ, không có căn cứ tự cấp một vai trò.

### 9.3. Cùng DRD nhưng logic khác có thể cho kết quả khác

Giữ nguyên I1, I2, I3, D1, D2 và các quan hệ:

| Phiên bản logic giả lập | Điều kiện nhánh giám đốc | Với 20 triệu đủ điều kiện |
|---|---|---|
| L1 đúng căn cứ | >= 20.000.000 | Giám đốc |
| L2 sai tại biên | > 20.000.000 | Có thể rơi sang trưởng bộ phận |

DRD không đổi nhưng một logic sai. Vì vậy, nhìn sơ đồ có đủ hình và mũi tên chưa chứng minh tính đúng của kết quả.

Ngược lại, bảng ngưỡng đúng chưa chứng minh D1 đã được dùng làm điều kiện, dữ liệu đúng phiên bản hoặc nơi gọi thực sự phân công đúng.

## 10. DRD không phải sơ đồ thứ tự thực hiện

### 10.1. Phụ thuộc kết quả khác công việc theo thời gian

Quan hệ D1 → D2 cho biết D2 cần kết quả D1. Nó không tự tạo:

- Task kiểm tra số tiền.
- Task kiểm tra chứng từ.
- Hàng đợi người duyệt.
- Thông báo bổ sung.
- Cơ chế nhắc việc.
- Quyền người thực tế ra quyết định.

Một công cụ thực thi có thể xử lý phụ thuộc để có kết quả cần thiết. Tuy nhiên, các hoạt động con người, điều kiện dữ liệu và tác động nghiệp vụ vẫn cần được tổ chức đúng trong giải pháp.

### 10.2. Không dùng DRD để chứng minh đã kiểm tra chứng từ sau số tiền

Trong mô hình bài, I1 và I2 là dữ liệu kết quả. Vẽ cả hai đi vào D1 không cho biết ai tạo chúng hoặc thời điểm nào trước.

Muốn kiểm chứng thứ tự bắt buộc, cần luồng và bằng chứng sự kiện: số tiền hợp lệ trước khi kiểm tra chứng từ, chứng từ đủ trước khi chọn cấp. Logic không được coi kết quả cũ của bản trước là kết quả của lần gửi mới.

### 10.3. Không tự chọn cấp sớm rồi giải thích là “chỉ tính thử”

Nếu kết quả giám đốc đã được tạo cho phiếu thiếu chứng từ và có ý nghĩa chọn cấp, việc chưa tạo công việc duyệt không làm hành vi đó đáp ứng yêu cầu.

Cần mô tả ranh giới rõ: trước đủ điều kiện chỉ có kết quả kiểm tra/làm rõ; sau đủ điều kiện mới có cấp được xác định.

## 11. Nối DMN với BPMN và dữ liệu

Một luồng thực hành có thể là:

```text
Gửi phiếu
  -> Kiểm tra số tiền
     -> Không hợp lệ: trả sửa
     -> Hợp lệ: xác nhận chứng từ
        -> Thiếu/chưa rõ: bổ sung hoặc làm rõ
        -> Đủ: sử dụng quyết định chọn cấp
           -> Phân công theo vai trò đầu ra
           -> Cấp phù hợp xem xét và quyết định
```

Sơ đồ chữ là minh họa luồng, không phải bản BPMN đầy đủ.

BPMN có thể thể hiện bước sử dụng quyết định bằng activity phù hợp, chẳng hạn business rule task khi giải pháp thiết kế như vậy. Cần hợp đồng đầu vào, đầu ra và phiên bản được áp dụng.

Decision D2 trả **cấp theo quy tắc**. Activity phân công tạo **cấp thực nhận và thời điểm**. Người thực tế ra quyết định tạo **kết quả về phiếu**. Ba thông tin cần được phân biệt.

Một đầu ra giám đốc chưa chứng minh công việc đã đến giám đốc; phân công giám đốc cũng chưa chứng minh người thực tế quyết định có đúng vai trò.

## 12. Kiểm chứng ba lớp bằng ba nhóm câu hỏi

| Lớp | Câu hỏi cần đối chiếu |
|---|---|
| DRD | D2 có những đầu vào và kết quả nào? Có thiếu phụ thuộc? Nguồn và BKM có đúng nghĩa không? |
| Logic | Điều kiện đầy đủ không? Có bỏ sót đúng ngưỡng? Có tạo cấp khi chưa đủ không? |
| Tích hợp/quy trình | Dữ liệu đúng bản không? Được gọi đúng lúc không? Kết quả có đưa đến đúng nơi và được ghi nhận không? |

Bộ ca dữ liệu tối thiểu:

| Ca | Dữ kiện | Kết quả cần thấy |
|---|---|---|
| T01 | 19.999.999 đồng, số tiền hợp lệ, chứng từ đủ | D1 đủ; cấp trưởng bộ phận |
| T02 | 20.000.000 đồng, số tiền hợp lệ, chứng từ đủ | D1 đủ; cấp giám đốc |
| T03 | 20.000.000 đồng, chứng từ thiếu | D1 chưa đủ; chưa có cấp |
| T04 | Số tiền 0 | Kiểm tra số tiền không hợp lệ trước; chưa chọn cấp |
| T05 | 19.500.000,5 đồng | Không hợp lệ, không làm tròn; chưa chọn cấp |
| T06 | Số tiền hợp lệ, chứng từ chưa xác nhận | Chưa xác nhận đủ điều kiện; chưa có cấp |
| T07 | Kết quả chứng từ thuộc bản cũ, số tiền thuộc bản mới | Làm rõ hợp đồng/phiên bản, chưa dùng như đầu vào đủ điều kiện |

T07 là trường hợp thiết kế dữ liệu thực hành, không phải chính sách cho phép sửa ở mọi trạng thái. Mục tiêu là không kết hợp những kết quả không cùng phạm vi.

Một bảng thử chỉ dùng các đầu vào đã đủ điều kiện sẽ không kiểm tra được điều kiện bảo vệ. Một walkthrough chỉ đọc mũi tên cũng chưa kiểm tra logic ngưỡng.

## 13. Chỉ số nằm ngoài ý nghĩa của mũi tên DRD

Theo quy ước bài:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Chưa bắt đầu tại chốt thì báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc thì báo thiếu dữ liệu. Mốc hoàn tất không thay bắt đầu. Bổ sung ngoài hàng đợi cần đo riêng.

Ví dụ dữ liệu đo độc lập:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi được sửa: sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút: trung bình 20 phút trên đúng 3.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút: báo đang chờ.
- 1 phiếu đã bắt đầu nhưng thiếu thời điểm: báo thiếu dữ liệu.

DRD không tự cung cấp các dấu thời gian này và không cho biết năng lực người duyệt. Thời gian đánh giá một biểu thức cũng không bằng thời gian chờ nghiệp vụ.

Cần liên kết dữ liệu lần đánh giá, phiên bản logic, cấp đầu thực tế và sự kiện xem xét để phân tích sai ở nội dung hay nơi sử dụng.

## 14. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Phân loại thành phần và quan hệ

Với các nội dung sau, xác định loại thành phần hoặc loại thông tin:

1. Số tiền đã xác thực của phiếu.
2. Câu hỏi “Phiếu đủ điều kiện chọn cấp chưa?”.
3. Logic có tham số dùng để phân cấp theo ngưỡng.
4. Nguồn các quy tắc duyệt chi đã được cung cấp.
5. Quan hệ D2 cần kết quả D1.
6. Task kế toán kiểm tra chứng từ.
7. Thời điểm người duyệt bắt đầu xem xét.

Nêu phần nào thuộc DRD, phần nào thuộc logic hoặc quy trình/dữ liệu thực hiện.

### Bài 2. Cùng sơ đồ, khác logic

Một DRD có D2 phụ thuộc D1 và số tiền như mục 7. Hai bảng logic dùng >= 20 triệu và > 20 triệu.

Yêu cầu:

1. Chỉ ra dữ liệu làm hai phiên bản khác kết quả.
2. Nêu kết quả đúng theo căn cứ.
3. Giải thích vì sao chỉ xem DRD không phát hiện đủ lỗi.
4. Nêu một lỗi mà bảng ngưỡng đúng vẫn chưa ngăn được.

### Bài 3. Hoàn thiện điều kiện bảo vệ

Đề xuất:

> “D2 nhận số tiền, luôn tính cấp; nếu chứng từ thiếu thì phía giao diện tạm giấu kết quả.”

Yêu cầu:

1. Đối chiếu với quy tắc bổ sung trước chọn cấp.
2. Viết lại điều kiện được đánh giá cấp.
3. Nêu đầu vào và trạng thái chưa đủ/chưa xác nhận.
4. Phân biệt logic bảo vệ với việc chỉ có mũi tên D1 → D2.
5. Nêu bằng chứng cần khi kiểm chứng thực thi.

### Bài 4. Chọn lớp cần điều tra

Các ca độc lập:

| Ca | Quan sát |
|---|---|
| X1 | DRD đủ quan hệ, nhưng đúng 20 triệu đủ điều kiện trả trưởng bộ phận |
| X2 | Logic trả giám đốc, công việc thực tế được tạo cho trưởng bộ phận |
| X3 | Chứng từ thiếu nhưng đã có cấp giám đốc |
| X4 | Sơ đồ có input kết quả chứng từ nhưng không biết ai tạo hoặc bản nào |
| X5 | Báo cáo lấy thời điểm hoàn tất làm bắt đầu để tính chờ |
| X6 | BKM được vẽ như thể chính nó là một đối tác gửi thông điệp |

Với mỗi ca, nêu lớp cần kiểm tra, dữ liệu cần và tiêu chí sửa phù hợp.

## 15. Tự đối chiếu

### Đối chiếu Bài 1

1. Input data.
2. Decision.
3. BKM nếu được tách thành logic dùng lại có tham số.
4. Knowledge source.
5. Information requirement.
6. Hoạt động quy trình, không phải bản thân input data.
7. Dữ liệu sự kiện phục vụ thực hiện/đo lường, không phải ý nghĩa của mũi tên phụ thuộc.

Logic bên trong các decision/BKM xác định câu trả lời. DRD tổ chức chúng và các nhu cầu. Quy trình tạo dữ liệu, gọi đúng lúc và sử dụng kết quả.

### Đối chiếu Bài 2

Đúng 20.000.000 đồng, đủ điều kiện, làm hai biểu thức khác nhau. Theo căn cứ, cấp là giám đốc.

DRD cho thấy cần số tiền, không tự hiển thị toán tử trong bảng bên trong. Phải đối chiếu logic và ca biên.

Bảng ngưỡng đúng vẫn có thể bị gọi trước khi đủ chứng từ, dùng dữ liệu bản cũ hoặc bị nơi sử dụng ánh xạ sai. Vì vậy cần kiểm chứng ba lớp.

### Đối chiếu Bài 3

Đề xuất đã chọn cấp trước khi chứng từ đủ, trái thứ tự. Giấu trên giao diện không thay đổi ý nghĩa nếu kết quả cấp đã được tạo.

Điều kiện đúng là số tiền đã xác nhận nguyên dương và chứng từ đủ cho cùng lần gửi. Chưa đủ hoặc chưa xác nhận thì chưa có cấp, tiếp tục xử lý đầu vào theo quy trình.

Mũi tên D1 → D2 chỉ biểu diễn cần kết quả. Logic/hợp đồng phải quy định kết quả nào cho phép phân cấp. Quy trình phải bảo đảm số tiền trước, chứng từ sau và tạo cấp sau cùng.

Bằng chứng thực thi gồm dữ liệu/phiên bản, kết quả D1, thời điểm chọn cấp, đầu ra D2 và công việc phân công. Không chỉ ảnh trường bị ẩn.

### Đối chiếu Bài 4

X1 cần kiểm tra logic và dữ liệu thực nhận, đặc biệt toán tử ngưỡng, phiên bản và điều kiện áp dụng. Ca đúng ngưỡng đủ điều kiện phải trả giám đốc.

X2 cần kiểm tra nơi sử dụng/ánh xạ đầu ra và cơ chế phân công. Logic đúng chưa chứng minh tác động đúng.

X3 cần kiểm tra điều kiện gọi và logic bảo vệ, không chỉ bảng ngưỡng.

X4 cần đặc tả dữ liệu, nguồn tạo và phiên bản; input data trên sơ đồ chưa chứng minh kết quả đủ tin cậy.

X5 cần sửa định nghĩa và nguồn mốc thời gian. DRD không cung cấp thay thế cho dấu bắt đầu thực tế.

X6 nhầm thành phần tri thức với participant. BKM có logic được sử dụng; đối tác và thông điệp cần được mô hình hóa theo phạm vi cộng tác phù hợp, không suy ra từ knowledge requirement.

## 16. Hoàn thiện mô hình có thể sử dụng

Một mô hình rõ nên cho người đọc đi từ câu hỏi quyết định đến dữ liệu, phụ thuộc, logic, nguồn và cách dùng kết quả. DRD và logic cần được đối chiếu cùng nhau, còn điều kiện gọi và tác động nghiệp vụ cần nối với quy trình.

Khi thay đổi, kiểm tra lớp bị ảnh hưởng: thêm đầu vào có thể đổi DRD và hợp đồng; đổi ngưỡng có thể chỉ đổi logic nhưng vẫn cần kiểm chứng; thêm vai trò hoặc bước duyệt có thể đổi cả luồng. Trong bài, ngưỡng vẫn là 20 triệu và điều kiện bổ sung trước chọn cấp vẫn bắt buộc.

Phân biệt đúng các lớp giúp tránh một kết luận quá sớm: sơ đồ đẹp chưa đủ, bảng đúng chưa đủ và kết quả mô phỏng chưa đủ. Cần bằng chứng phù hợp cho cấu trúc, nội dung và hành vi mà mình muốn xác nhận.
