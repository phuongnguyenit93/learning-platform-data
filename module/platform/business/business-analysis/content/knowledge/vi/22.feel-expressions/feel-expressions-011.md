# Kiểm tra biểu thức bằng dữ liệu mẫu và thông báo lỗi công cụ

Một biểu thức FEEL được công cụ đánh dấu hợp lệ chưa chắc trả đúng kết quả nghiệp vụ. Nó có thể so sánh đúng cú pháp nhưng bỏ giá trị bằng ngưỡng, nhận sai đơn vị tiền hoặc tạo cấp duyệt trước khi chứng từ đủ. Ngược lại, một thông báo lỗi có thể bắt nguồn từ JSON của dữ liệu mẫu, không phải từ biểu thức.

BA cần kiểm tra từng lớp: dữ liệu đầu vào, cú pháp, kết quả đánh giá, quy tắc nghiệp vụ và cách quy trình sử dụng đầu ra. Bài học hướng dẫn chuẩn bị ca mẫu, đọc chẩn đoán và ghi bằng chứng để người khác tái hiện được.

Các biểu thức và kết quả dưới đây được dùng để phân tích, chưa được chạy trên một engine FEEL trong bài. Mọi mô tả thông báo lỗi đều là **nhóm chẩn đoán hoặc tình huống minh họa**, không phải nhật ký thực tế được thu thập từ công cụ.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chuẩn bị biểu thức, ngữ cảnh dữ liệu và đáp án kỳ vọng riêng biệt.
- Phân biệt lỗi định dạng dữ liệu, cú pháp, kiểu, tên biến và logic nghiệp vụ.
- Đọc giá trị kết quả cùng thông báo cảnh báo, không chỉ trạng thái màu.
- Kiểm tra ca thuận lợi, giá trị biên, dữ liệu chưa xác nhận và đầu vào không hợp lệ.
- Gỡ lỗi bằng các bước nhỏ có căn cứ.
- Phân biệt kiểm tra biểu thức với kiểm tra bảng DMN, tích hợp BPMN và vận hành.
- Lưu bằng chứng đủ để kiểm chứng lại sau sửa.

## 2. Năm lớp cần kiểm tra

| Lớp | Câu hỏi | Ví dụ vấn đề |
|---|---|---|
| Dữ liệu thử | Công cụ đã nhận đúng cấu trúc, tên, kiểu và giá trị chưa? | Số tiền là chuỗi thay vì number |
| Cú pháp/ngữ cảnh biểu thức | Nội dung có đúng cách viết và đúng vị trí sử dụng không? | Thiếu else, đặt unary test vào chỗ cần biểu thức đầy đủ |
| Đánh giá | Biểu thức có tạo kết quả trong ngữ cảnh này không? | Không tìm được tên biến, trả null hoặc có cảnh báo |
| Nghĩa nghiệp vụ | Kết quả có khớp quy tắc nguồn không? | Đúng 20 triệu bị trả trưởng bộ phận |
| Sử dụng kết quả | Đầu ra có được dùng đúng trong quy trình không? | FEEL trả giám đốc nhưng công việc đến trưởng bộ phận |

Một trạng thái hợp lệ ở lớp trước chưa chứng minh lớp sau đạt. “Chạy được” khác “trả đúng”, còn “trả đúng” khác “đã được phân công đúng”.

Nội dung cần kiểm tra phụ thuộc câu hỏi. Nếu chỉ đang kiểm tra điều kiện số tiền, không tuyên bố đã kiểm chứng cả quy trình duyệt chi.

## 3. Chốt căn cứ trước khi tạo đáp án

### 3.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn hoặc phân công cấp chưa phải chấp thuận khoản chi. Bài chưa cung cấp danh mục chứng từ cụ thể, SLA, ủy quyền hoặc chính sách tự duyệt.

### 3.2. Giả định của mô hình thực hành

- Mỗi phiếu có mã và phiên bản/lần gửi.
- Người đề nghị sửa/bổ sung, kế toán xác nhận đầu vào; hệ thống có thể hỗ trợ đánh giá cấp.
- Số tiền không hợp lệ được phản hồi để sửa.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Kết quả chứng từ dùng các mã DU, THIEU và CHUA_XAC_NHAN.
- Phạm vi kết thúc ở quyết định của cấp phù hợp, chưa gồm thanh toán.

Các mã và cách phân công là lựa chọn cho bài học. Chúng cần được xác nhận nếu đưa vào sản phẩm thực tế.

### 3.3. Đáp án phải độc lập với kết quả đang thử

Với 20.000.000 đồng và chứng từ đủ, đáp án là giám đốc vì căn cứ nói từ 20 triệu. Không lấy kết quả trưởng bộ phận của một bản đang lỗi rồi chép vào cột “mong đợi”.

Nếu chưa có căn cứ cho một trường hợp, ghi câu hỏi cần xác nhận. Đừng đổi dữ liệu hoặc đáp án để ô kết quả chuyển sang màu xanh.

## 4. Chuẩn bị ba phần riêng

### 4.1. Biểu thức cần kiểm tra

Ví dụ chỉ chọn cấp, với điều kiện đầu vào **đã đủ điều kiện**:

```feel
if amountVnd < 20000000
then "TRUONG_BO_PHAN"
else "GIAM_DOC"
```

Nó không tự kiểm tra số tiền nguyên dương hoặc chứng từ. Nếu dùng nó với đầu vào ngoài phạm vi, vẫn có thể tạo vai trò không phù hợp.

### 4.2. Ngữ cảnh dữ liệu

Nếu công cụ nhận context dưới dạng JSON, một mẫu có thể là:

```json
{
  "voucherId": "PC-20",
  "submissionVersion": 1,
  "amountVnd": 20000000,
  "documentStatus": "DU"
}
```

Cần phân biệt JSON của công cụ với biểu thức FEEL. Context JSON dùng tên thuộc tính có ngoặc kép và không có dấu phẩy thừa cuối cùng. FEEL context có cú pháp riêng, không phải mọi đoạn FEEL đều dán được vào một ô JSON.

Ví dụ FEEL context:

```feel
{
  voucherId: "PC-20",
  submissionVersion: 1,
  amountVnd: 20000000,
  documentStatus: "DU"
}
```

Công cụ nhận dạng nào phải được kiểm tra trong hướng dẫn của chính công cụ đó. Không coi thông báo lỗi JSON là bằng chứng biểu thức ngưỡng đã sai.

### 4.3. Kết quả mong đợi

Hồ sơ của ca phải ghi:

- Phạm vi đang kiểm tra.
- Điều kiện đầu vào.
- Kết quả và kiểu mong đợi.
- Quy tắc làm căn cứ.
- Có được chọn cấp ở ca đó không.

Với mẫu đủ điều kiện ở trên, biểu thức chọn cấp phải trả chuỗi GIAM_DOC. Nó chưa chứng minh đã tạo công việc hoặc có quyết định chấp thuận.

## 5. Ghi môi trường để có thể tái hiện

Cần lưu:

| Thông tin | Mục đích |
|---|---|
| Công cụ, engine và phiên bản nếu biết | Hiểu môi trường đánh giá |
| Chế độ expression hay unary test | Biết cú pháp và đầu vào ngầm định |
| Nơi sử dụng | Literal expression, input entry, output entry hoặc thuộc tính quy trình |
| Cách nhập context | JSON, FEEL context hoặc ánh xạ do công cụ cung cấp |
| Tên/kiểu input | Không phụ thuộc việc tự sinh dữ liệu mẫu |
| Nội dung biểu thức/bảng | Tái hiện đúng bản đã thử |
| Cảnh báo và kết quả thô | Không chỉ giữ ảnh trạng thái màu |

Trong FEEL Playground của Camunda Web Modeler, dữ liệu mẫu ở phần Context là JSON, còn Result có thông tin kiểm tra. Tài liệu cũng lưu ý phiên bản engine dùng trong Playground có thể khác môi trường triển khai. Vì vậy, cần xác minh trên môi trường đích khi kết luận hành vi triển khai. [Hướng dẫn FEEL Playground](https://docs.camunda.io/docs/8.9/components/modeler/feel/feel-playground/).

Đây là ví dụ theo một sản phẩm, không phải bố cục bắt buộc của mọi công cụ. Không đoán tên nút, mã lỗi hoặc mức hỗ trợ của engine khác.

## 6. Xây bộ ca mẫu theo điều kiện và miền

### 6.1. Ca nghiệp vụ trên dữ liệu số

| Mã | amountVnd | documentStatus | Mong đợi theo căn cứ |
|---|---:|---|---|
| TC-01 | 0 | CHUA_XAC_NHAN | Số tiền không hợp lệ, chưa chọn cấp |
| TC-02 | -1000 | CHUA_XAC_NHAN | Số tiền không hợp lệ, chưa chọn cấp |
| TC-03 | 19500000.5 | CHUA_XAC_NHAN | Không nguyên dương; không làm tròn, chưa chọn cấp |
| TC-04 | 19999999 | DU | Đủ điều kiện, trưởng bộ phận |
| TC-05 | 20000000 | DU | Đủ điều kiện, giám đốc |
| TC-06 | 20000001 | DU | Đủ điều kiện, giám đốc |
| TC-07 | 20000000 | THIEU | Bổ sung trước chọn cấp |
| TC-08 | 25000000 | CHUA_XAC_NHAN | Làm rõ chứng từ, chưa chọn cấp |
| TC-09 | 1 | DU | Đủ điều kiện, trưởng bộ phận; chưa có mức tối thiểu khác |

TC-04, TC-05 và TC-06 phân biệt điều kiện ngay dưới, đúng và ngay trên ngưỡng. Chỉ thử 25 triệu sẽ không bắt được lỗi dùng > thay >=.

TC-07 kiểm tra điều kiện gọi, không chỉ phép so sánh ngưỡng. Không đưa nó vào biểu thức chỉ chọn cấp rồi chấp nhận kết quả giám đốc như đáp án đúng.

Các giá trị chứng từ trong dữ liệu mẫu là phần chuẩn bị để kiểm tra. Chúng không tự chứng minh quy trình thật đã kiểm tra chứng từ sau số tiền; thứ tự thực hiện cần bằng chứng riêng.

### 6.2. Ca hợp đồng dữ liệu

| Mã | Dữ liệu bất thường | Kỳ vọng ở mức hợp đồng |
|---|---|---|
| CT-01 | amountVnd là chuỗi `"20000000"` | Phát hiện sai kiểu hoặc chuyển đổi bằng quy tắc đã xác nhận trước khi đánh giá số |
| CT-02 | amountVnd là null | Phát hiện chưa có dữ liệu, không tự chọn cấp |
| CT-03 | Không có tên amountVnd | Phát hiện ánh xạ/tên thiếu, không coi như một số hợp lệ |
| CT-04 | Có AmountVnd nhưng biểu thức dùng amountVnd | Kiểm tra đúng tên và ánh xạ |
| CT-05 | documentStatus là null hoặc mã không hiểu được | Làm rõ, không coi là DU |
| CT-06 | Giá trị 20 nhưng nguồn dùng đơn vị triệu đồng | Phát hiện khác hợp đồng VND; không tự đoán hoặc đổi ngầm |

Không cần dự đoán một thông báo giống nhau ở mọi engine. Kết quả kiểm tra là có ngăn việc tạo cấp trên đầu vào chưa đủ căn cứ hay không, cùng chẩn đoán thực tế của môi trường.

CT-01 không được “sửa” bằng cách đổi mọi ca thành số nếu nguồn thực tế vẫn gửi chuỗi. Cần quyết định hợp đồng nhận dữ liệu và xác minh nơi chuyển đổi.

## 7. Một biểu thức điều phối để học cách kiểm tra nhánh

Biểu thức dưới đây giả định:

- amountVnd **đã được cung cấp là number, không null** theo hợp đồng tiếp nhận.
- documentStatus là một mã trạng thái có nghĩa được định nghĩa.
- Cả hai thuộc cùng phiếu và lần gửi.

Nó kết hợp kiểm tra giá trị số và điều phối kết quả:

```feel
if amountVnd > 0 and floor(amountVnd) = amountVnd
then
  if documentStatus = "THIEU"
  then {
    resultCode: "CAN_BO_SUNG",
    approverRole: null
  }
  else if documentStatus = "DU"
  then {
    resultCode: "CAP_DA_XAC_DINH",
    approverRole:
      if amountVnd < 20000000
      then "TRUONG_BO_PHAN"
      else "GIAM_DOC"
  }
  else {
    resultCode: "CAN_LAM_RO_CHUNG_TU",
    approverRole: null
  }
else {
  resultCode: "SO_TIEN_KHONG_HOP_LE",
  approverRole: null
}
```

Đây là biểu thức minh họa có thể đưa vào bài thực hành, chưa phải bằng chứng đã chạy thành công trên engine.

Floor chỉ được dùng để so sánh xem số đã nguyên chưa. Không dùng kết quả floor thay đầu vào để hợp lệ hóa TC-03.

### 7.1. Đầu ra mong đợi của một số ca

TC-05:

```feel
{
  resultCode: "CAP_DA_XAC_DINH",
  approverRole: "GIAM_DOC"
}
```

TC-07:

```feel
{
  resultCode: "CAN_BO_SUNG",
  approverRole: null
}
```

TC-03:

```feel
{
  resultCode: "SO_TIEN_KHONG_HOP_LE",
  approverRole: null
}
```

Hợp đồng này dùng null ở trường approverRole để nói chưa có cấp, còn resultCode giữ nguyên nhân. Một kết quả **toàn bộ bằng null kèm cảnh báo** không tương đương context hợp lệ có trường approverRole bằng null.

### 7.2. Giới hạn biểu thức

Biểu thức không xử lý toàn bộ giao tiếp dữ liệu số thô, không tự kiểm tra nội dung chứng từ và không chứng minh thứ tự các task đã diễn ra.

Các ca sai kiểu/null của amountVnd phải được kiểm tra tại hợp đồng tiếp nhận hoặc một lớp bảo vệ được thiết kế rõ. Không dựa vào một vế and để coi mọi hàm số ở vế khác luôn an toàn trên mọi kiểu.

Chỉ có vai trò đầu ra chưa tạo phân công, chưa xác nhận người nhận và chưa có quyết định về khoản chi.

## 8. Thực hiện kiểm tra từng bước

### Bước 1. Lưu bản gốc

Giữ biểu thức, dữ liệu mẫu, môi trường và đáp án. Nếu sửa nhiều thứ cùng lúc, khó biết thay đổi nào tạo ra khác biệt.

### Bước 2. Kiểm tra dữ liệu có nạp được không

Đọc lỗi Context/JSON trước. Sửa dấu ngoặc, dấu phẩy hoặc cấu trúc dữ liệu theo định dạng công cụ. Chưa nạp được dữ liệu thì chưa có một phép thử nghiệp vụ hoàn tất.

### Bước 3. Kiểm tra đúng vị trí cú pháp

- Expression đầy đủ: `amountVnd < 20000000`.
- Unary test trong input entry của cột amountVnd: `< 20000000`.
- Output entry chuỗi: `"GIAM_DOC"`.

Nếu công cụ có chế độ riêng cho unary test, phải cung cấp giá trị đầu vào và chế độ đúng.

### Bước 4. Chạy một ca có kết quả dễ đối chiếu

Bắt đầu bằng TC-05 đủ điều kiện đúng ngưỡng. Đọc kiểu và cấu trúc kết quả, không chỉ dòng chữ có chứa GIAM_DOC.

### Bước 5. Chạy ca biên và đường chưa được chọn cấp

Chạy ngay dưới, đúng, ngay trên; số 0, âm, thập phân; chứng từ thiếu và chưa xác nhận. Theo dõi sự khác nhau giữa biểu thức chỉ chọn cấp và biểu thức điều phối.

### Bước 6. Ghi chẩn đoán cùng kết quả

Một kết quả có vẻ đúng vẫn cần xem cảnh báo. Một kết quả null cần truy nguyên, không tự gán nghĩa.

### Bước 7. Sau sửa, chạy lại vùng ảnh hưởng

Nếu sửa điều kiện ngưỡng, chạy lại ba ca biên và ca thiếu chứng từ. Nếu sửa kiểu/ánh xạ, xem lại cả đầu vào hợp lệ và sai kiểu liên quan.

### Bước 8. Kiểm tra nơi dùng

Đưa kết quả vào hợp đồng bảng/quy trình phù hợp, xác minh có tạo đúng công việc và giữ lịch sử hay không. Thành công ở biểu thức chưa khép toàn bộ liên kết.

## 9. Phân loại thông báo để tìm đúng lớp

Các dòng sau là **tình huống chẩn đoán minh họa**. Tên, câu chữ và mức độ cảnh báo thật phụ thuộc công cụ; không dùng chúng làm danh sách mã lỗi phổ quát.

| Nhóm chẩn đoán | Ví dụ nguyên nhân | Kiểm tra đầu tiên | Cách xử lý đúng hướng |
|---|---|---|---|
| Dữ liệu mẫu sai định dạng | JSON có dấu phẩy cuối hoặc thiếu ngoặc kép ở khóa | Nội dung Context và vị trí báo lỗi | Sửa định dạng dữ liệu; chưa đổi quy tắc |
| Cú pháp FEEL | Thiếu then/else, thừa ngoặc | Đoạn quanh vị trí parser nêu | Sửa cấu trúc, giữ nghĩa nguồn |
| Sai tên/phạm vi biến | amountVnd không có trong context | Tên thật, cấp lồng context và input mapping | Sửa ánh xạ hoặc tham chiếu đúng |
| Sai kiểu | Chuỗi tiền được so với number | Giá trị thô và kiểu thực nhận | Làm rõ hợp đồng, không ép kiểu tùy tiện |
| Gọi hàm không phù hợp | Sai tên hàm, sai số lượng hoặc kiểu tham số | Hàm và các giá trị truyền | Dùng hàm/cú pháp được hỗ trợ đúng nghĩa |
| Kết quả null/cảnh báo | Dữ liệu thiếu hoặc biểu thức không đánh giá được | Kết quả thô và chẩn đoán | Tìm nguồn, không tự chuyển thành cấp mặc định |
| Đầu ra sai hợp đồng | Trả Boolean nhưng nơi nhận cần vai trò chuỗi | Output clause và người dùng đầu ra | Sửa nghĩa/kiểu đúng yêu cầu |
| Lỗi hit policy | Nhiều rule khớp dưới Unique | Input entry, rule khớp, policy | Sửa logic theo căn cứ, không đổi policy để che |
| Không có rule khớp | Bỏ đúng ngưỡng hoặc dữ liệu ngoài miền | Miền và điều kiện các dòng | Phân biệt gap hợp lệ với lỗi gọi bảng |
| Gián đoạn đánh giá | Không kết nối evaluator, hết tài nguyên/thời gian | Trạng thái dịch vụ và môi trường | Xử lý vận hành, không suy kết quả nghiệp vụ |

Thông báo chỉ dẫn nơi bắt đầu điều tra. Nó chưa luôn xác định nguyên nhân gốc.

Một vị trí parser chỉ ra có thể là chỗ công cụ phát hiện không tiếp tục đọc được; lỗi mở ngoặc hoặc cấu trúc có thể nằm trước đó. Cần đọc ngữ cảnh gần lỗi, không sửa ngẫu nhiên.

## 10. Đọc null cùng cảnh báo và hợp đồng

Tài liệu FEEL của Camunda mô tả một số trường hợp không đánh giá được, như thiếu tên hoặc phép toán không phù hợp, có thể cho null. Đây là hành vi cần được đọc theo engine và nơi sử dụng, không phải một kết quả nghiệp vụ mặc định. [Tài liệu xử lý lỗi và null](https://docs.camunda.io/docs/8.8/components/modeler/feel/language-guide/feel-error-handling/).

Phải phân biệt:

| Trường hợp | Nghĩa trong bài |
|---|---|
| Context có resultCode CAN_BO_SUNG và approverRole null | Đầu ra có chủ đích: chưa chọn cấp vì thiếu chứng từ |
| Toàn bộ kết quả null kèm chẩn đoán thiếu biến | Chưa tạo được kết quả theo hợp đồng |
| Boolean false | Điều kiện đã được đánh giá là không đúng, trong phạm vi dữ liệu phù hợp |
| Chuỗi `"null"` | Một chuỗi, không phải giá trị null |
| Danh sách `[]` | Danh sách không có phần tử, không tự là lỗi hoặc chưa đánh giá |

Không có thông báo lỗi nổi bật cũng chưa chứng minh kết quả đúng. Phải so giá trị, kiểu, cảnh báo và đáp án.

### 10.1. Nguy cơ nhánh else nhận đầu vào chưa xác định

Trong Camunda FEEL được tài liệu minh họa, điều kiện if không là true có thể dẫn tới nhánh else, kể cả ví dụ điều kiện null. Không được dùng else như một cách mặc định cho cấp giám đốc khi dữ liệu chưa xác nhận. [Hướng dẫn if conditions của Camunda](https://docs.camunda.io/docs/8.9/components/modeler/feel/language-guide/feel-control-flow/).

Ví dụ ngắn:

```feel
if amountVnd < 20000000
then "TRUONG_BO_PHAN"
else "GIAM_DOC"
```

chỉ hợp lệ về nghiệp vụ khi amountVnd đã được xác thực và phiếu đủ chứng từ. Dữ liệu thiếu không được lấp bằng việc nhánh else trả một vai trò.

Hành vi engine cụ thể cần được kiểm tra trong môi trường đích. Điều kiện nghiệp vụ vẫn là chỉ chọn cấp khi có bằng chứng đủ điều kiện.

## 11. Gỡ lỗi bằng cách thu nhỏ phép thử

Giả sử TC-05 không cho giám đốc.

Có thể kiểm tra theo thứ tự:

1. Hiển thị/lấy đúng amountVnd để biết giá trị thực nhận.
2. Xác nhận kiểu number và đơn vị VND.
3. Kiểm tra `amountVnd = 20000000`.
4. Kiểm tra `amountVnd < 20000000` và `amountVnd >= 20000000` riêng.
5. Xem documentStatus có đúng mã DU không.
6. Kiểm tra biểu thức chọn cấp trên đầu vào đã đủ điều kiện.
7. Xem có dùng đúng bản biểu thức hoặc bảng không.
8. Xem nơi nhận có giữ đúng kiểu/cấu trúc đầu ra không.

Đây là chiến lược gỡ lỗi, không phải một chuỗi task nghiệp vụ mới.

### 11.1. Mỗi lần đổi một giả thuyết có thể kiểm tra

Nếu sửa đồng thời tên biến, điều kiện ngưỡng và dữ liệu mẫu, kết quả mới chưa cho biết nguyên nhân ban đầu.

Có thể giữ một ca tối thiểu chỉ gồm amountVnd để kiểm tra so sánh. Sau đó đưa lại documentStatus và context kết quả. Mỗi lần ghi phần đã xác nhận và phần chưa kiểm tra.

Không xóa dữ liệu khó vì nó làm phép thử lỗi. Ca sai kiểu, null và phần thập phân là bằng chứng cần giữ để kiểm tra hợp đồng.

### 11.2. Đừng sửa bằng cách làm đáp án dễ đạt hơn

Các “cách sửa” chưa phù hợp:

- Làm tròn số tiền thập phân.
- Đổi THIEU thành DU trong dữ liệu mẫu.
- Đổi đáp án đúng 20 triệu thành trưởng bộ phận.
- Thay mọi null bằng GIAM_DOC.
- Đổi Unique thành First chỉ để không còn báo nhiều rule khớp.
- Bỏ cảnh báo khỏi hồ sơ vì đã có một giá trị kết quả.

Cần sửa đúng lớp và theo căn cứ, rồi kiểm tra lại các ca liên quan.

## 12. Ghi hồ sơ một lần kiểm tra

Mẫu đề xuất:

| Trường | Nội dung |
|---|---|
| Mã ca | TC-05 |
| Căn cứ | Từ 20 triệu, đủ điều kiện → giám đốc |
| Biểu thức/mô hình | Mã và phiên bản cụ thể |
| Môi trường | Công cụ, engine/chế độ, phiên bản nếu có |
| Dữ liệu | Context nguyên vẹn, đã thay dữ liệu thật bằng mã giả khi cần |
| Mong đợi | Giá trị, kiểu, cấu trúc và hành động chưa được phép |
| Quan sát | Giá trị thô, chẩn đoán, có hoàn tất đánh giá không |
| Kết luận | Đạt trong phạm vi, không đạt, chưa kết luận hoặc chưa chạy |
| Phát hiện | Khác biệt và giả thuyết nguyên nhân |
| Sau sửa | Phiên bản sửa, ca chạy lại và kết quả thực tế |

Trong bài này, các ca chưa được chạy nên không điền kết quả “PASS trên engine”. Phần kết quả mong đợi chỉ là đáp án để người học đối chiếu khi thực hành.

Nếu công cụ tự sinh context, cần kiểm tra nó có giữ đúng kiểu và nghĩa không. Không mặc định dữ liệu tự sinh đã đại diện các trường hợp cần xét.

### 12.1. Một ca đạt không chứng minh mọi dữ liệu đều đúng

Một ca 25 triệu đủ chứng từ trả giám đốc chưa kiểm tra:

- Đúng 20 triệu.
- Thiếu chứng từ.
- Chuỗi số hoặc null.
- Bản gửi lại.
- Nơi phân công.
- Vai trò người thực tế quyết định.

Cần báo phạm vi ca đã chạy, không dùng một trạng thái hợp lệ cho cả mô hình.

### 12.2. Phân biệt chưa chạy và không đạt

Công cụ không kết nối được evaluator khiến chưa có kết quả thực thi. Không ghi là đã chứng minh quy tắc sai.

Ngược lại, nếu đã nhận đúng dữ liệu đủ điều kiện và biểu thức trả sai cấp, đó là sai khác cần xử lý, không chỉ là “công cụ chưa ổn”.

Chưa đủ bằng chứng phải được nhìn thấy, không gộp với đạt hoặc bỏ âm thầm khỏi báo cáo.

## 13. Từ biểu thức đến bảng và quy trình

Có thể có ba tình huống độc lập:

| Tình huống | Lớp cần điều tra |
|---|---|
| Đầu vào đúng, FEEL trả trưởng bộ phận cho đúng 20 triệu đủ chứng từ | Logic, phiên bản và cấu hình biểu thức/bảng |
| FEEL trả giám đốc, công việc đến trưởng bộ phận | Ánh xạ đầu ra và cơ chế phân công |
| Chỉ thấy cấp hiện tại sau sửa, không truy được lần đầu | Ghi nhận/truy xuất lịch sử, dữ liệu đối chiếu |

Nếu biểu thức riêng đúng nhưng input entry đặt sai vị trí hoặc hit policy không phù hợp, bảng DMN vẫn có thể sai. Nếu bảng đúng nhưng được gọi trước khi chứng từ đủ, quy trình vẫn vi phạm.

Cần giữ mã phiếu/lần gửi, dữ liệu thực nhận, decision/bảng/phiên bản, rule khớp nếu có, đầu ra và phân công đầu. Thời điểm và vai trò người thực hiện giúp đối chiếu hành vi thực tế.

Một prototype có thể giúp hiểu thông báo và trạng thái. Nó chưa chứng minh phía thực thi không tạo cấp sớm. Không dùng dữ liệu dựng sẵn như bằng chứng tích hợp.

## 14. Kiểm tra kết quả đo bằng dữ liệu mẫu

Quy ước bài:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa sai đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số bằng 0 thì tỷ lệ chưa xác định.

Phiếu chưa bắt đầu tại chốt báo tuổi hàng đợi. Phiếu đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Không gán bằng 0, không dùng mốc hoàn tất thay bắt đầu. Thời gian chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

### Dữ liệu mẫu độc lập

Tính theo giờ lịch cùng ngày, chốt 10:00. Tất cả năm phiếu dưới đây đủ điều kiện tại phân công đầu:

| Phiếu | Số tiền, đồng | Cấp đầu | Phân công đầu | Bắt đầu |
|---|---:|---|---|---|
| M01 | 19000000 | Trưởng bộ phận | 09:00 | 09:10 |
| M02 | 20000000 | Trưởng bộ phận | 09:05 | 09:25 |
| M03 | 25000000 | Giám đốc | 09:10 | 09:40 |
| M04 | 12000000 | Trưởng bộ phận | 09:20 | Chưa bắt đầu |
| M05 | 21000000 | Giám đốc | 09:30 | Đã bắt đầu, thiếu mốc |

M02 sửa sang giám đốc lúc 09:15; chưa ai thực tế xem xét trước 09:25.

Đáp án kỳ vọng:

- Sai cấp đầu: M02, nên 1/5 = 20%.
- Chờ đủ hai mốc: 10, 20, 30 phút; trung bình 20 phút trên ba phiếu.
- M04 đang chờ tuổi 40 phút.
- M05 thiếu mốc, không coi như chưa bắt đầu.
- Nếu có thêm phiếu thiếu chứng từ bị phân công, báo lỗi đầu vào riêng.

Khi kiểm tra công thức FEEL hoặc báo cáo, giữ cùng đáp án và mẫu số. Một kết quả trung bình 12 phút do đưa thêm hai số 0 không phải cải thiện thời gian.

Bài chưa có SLA, nên không kết luận đạt hoặc vi phạm cam kết từ các số phút này.

## 15. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Chuẩn bị hồ sơ kiểm tra

Chọn TC-05 và TC-07:

1. Viết context JSON đúng định dạng.
2. Ghi biểu thức hoặc phần logic cần kiểm tra.
3. Ghi đầu ra mong đợi và kiểu/cấu trúc.
4. Nêu điều kiện được chọn cấp.
5. Phân biệt kết quả kỳ vọng với bằng chứng đã chạy.
6. Nêu giới hạn của phép thử trên biểu thức so với quy trình.

### Bài 2. Phân loại chẩn đoán

Các tình huống độc lập, câu mô tả chỉ là minh họa:

| Mã | Hiện tượng |
|---|---|
| E01 | Công cụ báo context chưa đọc được; JSON có dấu phẩy cuối |
| E02 | Parser dừng ở else, biểu thức có hai else thừa |
| E03 | Context có AmountVnd, biểu thức dùng amountVnd |
| E04 | amountVnd là chuỗi, phép so sánh với số có cảnh báo/null |
| E05 | Công cụ chấp nhận biểu thức nhưng đúng 20 triệu trả trưởng bộ phận |
| E06 | Phiếu thiếu chứng từ trả giám đốc mà không có cảnh báo cú pháp |
| E07 | FEEL trả giám đốc, công việc lại đến trưởng bộ phận |
| E08 | Evaluator không kết nối, chưa có kết quả |
| E09 | Toàn bộ kết quả null, người dùng coi như CAN_BO_SUNG |

Yêu cầu: xác định lớp cần điều tra, bằng chứng cần giữ và kết luận hiện có. Không tự tạo mã lỗi nguyên văn hoặc coi mọi null cùng một nghĩa.

### Bài 3. Sửa logic theo căn cứ

Biểu thức giả lập:

```feel
if amountVnd > 20000000
then "GIAM_DOC"
else "TRUONG_BO_PHAN"
```

Yêu cầu:

1. Giới hạn biểu thức này đang không kiểm tra điều kiện nào?
2. Ca nào phát hiện lỗi tại ngưỡng?
3. Sửa phần chọn cấp trong phạm vi đầu vào đủ điều kiện.
4. Nêu cách bảo vệ trước số 0, thập phân và chứng từ thiếu.
5. Vì sao không chỉ sửa dữ liệu TC-05 thành 25 triệu để nó trả giám đốc?
6. Những ca nào cần chạy lại sau sửa?

### Bài 4. Phân biệt null có chủ đích và lỗi

Xét:

- A: Context trả resultCode CAN_BO_SUNG và approverRole null.
- B: Toàn bộ kết quả null, có cảnh báo tên biến không tồn tại.
- C: Chuỗi `"null"`.
- D: Boolean false.
- E: Danh sách rỗng.

Yêu cầu:

1. Nêu ý nghĩa của mỗi trường hợp trong phạm vi đã định nghĩa.
2. Trường hợp nào chưa đủ để coi là một kết quả nghiệp vụ hợp lệ?
3. Có được thay mọi trường hợp bằng GIAM_DOC không?
4. Nêu thông tin cần để xử lý một kết quả ngoài hợp đồng.

### Bài 5. Kiểm tra chỉ số

Dùng M01–M05:

1. Tính tỷ lệ sai cấp và chờ trung bình.
2. Nêu cách báo M04/M05.
3. Nếu chỉ dùng cấp sau sửa của M02, kết quả sai cấp bị ảnh hưởng thế nào?
4. Nếu gán M04/M05 bằng 0, trung bình sai là bao nhiêu?
5. Nêu vì sao thời điểm FEEL trả vai trò không phải mốc bắt đầu xem xét.

## 16. Tự đối chiếu

### Đối chiếu Bài 1

Context TC-05 có amountVnd là số 20000000 và documentStatus là DU; TC-07 cùng số tiền nhưng THIEU.

Trong biểu thức điều phối mục 7, TC-05 phải trả CAP_DA_XAC_DINH với GIAM_DOC; TC-07 trả CAN_BO_SUNG và chưa có cấp. Chỉ biểu thức chọn cấp hẹp không đủ kiểm tra việc chặn TC-07.

Kết quả trên là đáp án theo quy tắc, chưa phải bản ghi thực thi. Muốn có bằng chứng cần chạy đúng môi trường, lưu đầu vào, phiên bản, đầu ra và chẩn đoán. Muốn xác nhận quy trình cần thêm sự kiện kiểm tra, chọn cấp và phân công thực tế.

### Đối chiếu Bài 2

| Hiện tượng | Lớp và kết luận phù hợp |
|---|---|
| E01 | Định dạng dữ liệu; chưa có phép đánh giá nghiệp vụ hoàn tất |
| E02 | Cú pháp; kiểm tra vùng cấu trúc liên quan, giữ nghĩa mong đợi |
| E03 | Tên/ánh xạ; kiểm tra tên chính xác và phạm vi dữ liệu |
| E04 | Kiểu/hợp đồng; không tự coi chuỗi là số |
| E05 | Logic nghiệp vụ sai tại biên dù cú pháp được chấp nhận |
| E06 | Điều kiện áp dụng/thứ tự; không có cảnh báo cú pháp không làm chọn sớm hợp lệ |
| E07 | Nơi sử dụng/ánh xạ hoặc phân công |
| E08 | Chưa có kết quả chạy; không gọi là đạt hoặc bằng chứng quy tắc sai |
| E09 | Chưa có kết quả đúng hợp đồng; cần đọc chẩn đoán và dữ liệu trước khi diễn giải |

Mỗi trường hợp cần biểu thức, context, môi trường, kết quả thô và thông báo thực tế. Không sửa một lớp bằng cách đổi tùy ý căn cứ của lớp khác.

### Đối chiếu Bài 3

Biểu thức chỉ so ngưỡng, chưa kiểm tra nguyên dương và chứng từ đủ. Với đúng 20 triệu đủ điều kiện, nó trả trưởng bộ phận, trái căn cứ.

Có thể sửa phần chọn cấp thành:

```feel
if amountVnd < 20000000
then "TRUONG_BO_PHAN"
else "GIAM_DOC"
```

với hợp đồng chỉ dùng sau xác nhận số tiền nguyên dương và chứng từ đủ. Có thể thêm lớp bảo vệ/điều phối như mục 7, còn sai kiểu/null phải được xử lý đúng hợp đồng đầu vào.

Đổi TC-05 thành 25 triệu làm mất ca phát hiện lỗi, không khép lỗi. Sau sửa cần đúng ngưỡng, ngay dưới, ngay trên; các ca số tiền không hợp lệ, chứng từ thiếu/chưa xác nhận và ca nơi sử dụng liên quan.

### Đối chiếu Bài 4

A là đầu ra có cấu trúc và có chủ đích theo hợp đồng minh họa. B chưa phải kết quả điều phối hợp lệ; cần sửa nguồn/tên và đánh giá lại. C là chuỗi. D là Boolean. E là danh sách không có phần tử.

C, D hoặc E có thể hợp lệ cho một hợp đồng khác, nhưng không tự là kết quả chọn cấp của biểu thức đang xét. Không ép mọi giá trị thành vai trò mặc định.

Cần tên/phiên bản hợp đồng, kiểu/giá trị mong đợi, dữ liệu thực nhận, biểu thức và chẩn đoán để xử lý đúng. Quy tắc không cho phép giám đốc là đầu ra thay thế cho mọi lỗi.

### Đối chiếu Bài 5

Sai cấp là **1/5 = 20%**. Chờ trung bình là **20 phút** trên M01–M03.

M04 đang chờ 40 phút; M05 đã bắt đầu thiếu mốc. Không gán cả hai bằng 0.

Nếu chỉ lấy cấp sau sửa của M02, báo cáo có thể thành 0/5 = 0%, che lỗi đầu. Nếu thêm hai số 0 vào trung bình, kết quả sai là:

```text
(10 + 20 + 30 + 0 + 0) / 5 = 12 phút
```

Thời điểm FEEL trả vai trò là lúc có kết quả tính. Công việc có thể chưa được phân công và người duyệt chưa bắt đầu. Cần sự kiện thực tế, không lấy tốc độ đánh giá biểu thức làm thời gian nghiệp vụ.

## 17. Hoàn thiện một kết luận kiểm tra có căn cứ

Một kết luận tốt nói rõ biểu thức nào, dữ liệu nào, môi trường nào và điều kiện nào đã được đối chiếu. Nó ghi cả giá trị kết quả, chẩn đoán và phần chưa kiểm chứng.

Khi sửa, giữ ca gây lỗi và chạy lại vùng bị ảnh hưởng thay vì bỏ dữ liệu khó. Khi chuyển từ playground sang triển khai, kiểm tra phiên bản, mapping, hit policy và nơi sử dụng.

Kiểm tra biểu thức giúp tìm sai lệch sớm. Giá trị của nó nằm ở đáp án có căn cứ, dữ liệu đại diện và bằng chứng có thể tái hiện; một trạng thái công cụ hợp lệ chỉ là một phần của kết luận đó.
