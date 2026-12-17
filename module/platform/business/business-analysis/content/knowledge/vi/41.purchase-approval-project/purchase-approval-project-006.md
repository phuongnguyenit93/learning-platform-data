# Kiểm tra biểu thức FEEL ở ngưỡng 20 triệu đồng và khi thiếu chứng từ

## Mục tiêu và phạm vi

Trong dự án phê duyệt mua hàng, một dấu bằng bị bỏ sót có thể đưa phiếu đúng 20 triệu đồng đến sai cấp duyệt. Một điều kiện chứng từ bị đặt sai chỗ có thể khiến phiếu chưa đủ hồ sơ vẫn được giao cho người duyệt. BA cần biến chính sách thành biểu thức kiểm tra được, rồi giữ bằng chứng từ yêu cầu đến kết quả chạy thử.

Sau bài này, bạn có thể:

- Phân biệt điều kiện FEEL trong ô đầu vào của bảng DMN với biểu thức FEEL đầy đủ.
- Kiểm tra đúng ba giá trị dưới, bằng và trên ngưỡng 20 triệu đồng.
- Chứng minh phiếu thiếu chứng từ được trả bổ sung trước khi chọn cấp duyệt.
- Tách kiểm tra dữ liệu, chọn cấp duyệt và kiểm tra quyền của người thực hiện.
- Ghi ca kiểm thử có kết quả mong đợi, kết quả thực tế và bằng chứng truy vết.

Bài tập chỉ kiểm tra logic của chính sách gốc, không thay ngưỡng và không lập báo cáo KPI. Mục tiêu chung của dự án là giảm ít nhất 30% thời gian chờ trung bình và không chuyển sai cấp trong mẫu nghiệm thu; kiểm thử biểu thức là một phần bằng chứng về tính đúng, chưa chứng minh được hiệu quả thời gian chờ.

## 1. Đề bài và dữ liệu thực hành

### Chính sách phải giữ nguyên

1. Kiểm tra số tiền trước khi gọi bảng quyết định. Số tiền phải là số nguyên dương, đơn vị đồng. Thiếu số tiền, số tiền không nguyên hoặc không dương đều phải dừng và yêu cầu sửa, kể cả khi đồng thời thiếu chứng từ.
2. Khi số tiền hợp lệ, nếu thiếu chứng từ thì trả bổ sung, chưa chuyển đến người duyệt.
3. Khi số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ đúng 20.000.000 đồng trở lên do giám đốc duyệt.
4. Người đề nghị không được tự duyệt. Nếu người dự kiến duyệt trùng người đề nghị, bộ phận mua hàng phải xử lý ủy quyền trước khi tiếp tục giao quyền thao tác.

Không diễn giải “từ 20 triệu” thành “trên 20 triệu”. Không dùng thứ tự dòng của bảng để che một điều kiện bị chồng lấn.

### Dữ liệu để tự làm

Các mã dưới đây thuộc tình huống giả lập. Dùng số tiền nguyên, không nhập dấu chấm phân cách vào giá trị số của biểu thức.

| Phiếu | Số tiền (đồng) | Chứng từ tại lần thử | Thông tin thêm |
|---|---:|---|---|
| P05 | 19.999.999 | Đủ | Dưới ngưỡng một đồng |
| P06 | 20.000.000 | Đủ | Đúng ngưỡng |
| P07 | 20.000.001 | Đủ | Trên ngưỡng một đồng |
| P09 | 20.000.000 | Thiếu | Kiểm tra thiếu chứng từ ngay tại ngưỡng |
| P10 | 0 | Đủ | Kiểm tra điều kiện đầu vào |
| P11 | 12.000.000 | Đủ | Người đề nghị cũng là trưởng bộ phận dự kiến duyệt |
| P12, lần đầu | 0 | Thiếu | Hai lỗi xuất hiện đồng thời |
| P12, lần hai | 20.000.000 | Thiếu | Chỉ sửa số tiền, chưa bổ sung chứng từ |
| P12, lần cuối | 20.000.000 | Đủ | Đã sửa số tiền và bổ sung chứng từ |

P12 là ba lần gửi của cùng một phiếu, không phải ba phiếu độc lập. Các ca biên riêng P09–P12 không được cộng vào mẫu đo thời gian của dự án.

### Sản phẩm cần bàn giao

Trước khi đọc phần tự đối chiếu ở cuối bài, hãy tạo:

1. Một hợp đồng đầu vào ngắn, nêu tên biến, kiểu dữ liệu, đơn vị và điều kiện để được gọi bảng.
2. Bảng DMN với chính sách khớp Unique và một biểu thức FEEL đầy đủ biểu diễn cùng quyết định.
3. Danh sách ca kiểm thử cho dữ liệu trên, cùng các ca bổ sung tự thiết kế: thiếu số tiền, số tiền âm, số tiền có phần lẻ và thiếu chứng từ ở hai phía của ngưỡng.
4. Nhật ký thử gồm kết quả mong đợi, kết quả thực tế, mã dòng khớp, bằng chứng và kết luận đạt/chưa đạt. Với ca dừng trước bảng, ghi rõ bảng không được gọi.

## 2. Chốt hợp đồng dữ liệu trước khi viết FEEL

FEEL là ngôn ngữ biểu thức dùng trong DMN để diễn đạt điều kiện và kết quả quyết định. Biểu thức đúng cú pháp vẫn có thể cho kết quả sai nghiệp vụ nếu dữ liệu đầu vào sai kiểu hoặc sai đơn vị.

| Thành phần | Quy ước trong bài | Kiểm tra cần có |
|---|---|---|
| `soTien` | Giá trị số, đơn vị đồng | Có giá trị, là số nguyên và lớn hơn 0 |
| `duChungTu` | Boolean `true` hoặc `false` | `true` là đủ, `false` là thiếu |
| Ngưỡng gốc | Số `20000000` | Không dùng `20`, không dùng chuỗi `"20.000.000"` |
| Kết quả quyết định | Một trong ba chuỗi kết quả | Trả bổ sung, Trưởng bộ phận, Giám đốc |
| Người đề nghị/người dự kiến duyệt | Định danh người dùng dùng để kiểm tra quyền | Không suy ra từ riêng tên chức danh |

Giao diện có thể hiển thị “20.000.000 đồng”, nhưng bảng nhận số `20000000`. Không tự coi chuỗi có dấu phân cách là một giá trị số hợp lệ nếu chưa có quy tắc chuyển đổi và xác thực rõ ràng. Tương tự, số có phần lẻ không được tự làm tròn để lọt vào một cấp duyệt.

Bài này dùng hai trạng thái chứng từ xác định. Nếu cờ `duChungTu` bị thiếu hoặc không phải Boolean, đó là lỗi hợp đồng dữ liệu cần làm rõ trước khi gọi bảng; không âm thầm biến dữ liệu không biết thành “đủ chứng từ”. Việc này không thay đổi thứ tự ưu tiên: luôn kiểm tra số tiền trước.

Luồng bao ngoài dưới đây là **mã giả**, không phải cú pháp FEEL cần sao chép vào công cụ:

```text
NHẬN phiếu
NẾU số tiền thiếu, sai kiểu, không nguyên hoặc <= 0
    DỪNG, yêu cầu sửa số tiền
    KHÔNG gọi bảng quyết định
NẾU trạng thái chứng từ chưa xác định rõ là đủ hay thiếu
    DỪNG, yêu cầu làm rõ dữ liệu chứng từ
GỌI bảng quyết định với soTien và duChungTu
NẾU kết quả là Trả bổ sung
    TRẢ về người đề nghị, KHÔNG giao cấp duyệt
NGƯỢC LẠI
    XÁC ĐỊNH người duyệt thuộc cấp được chọn
    KIỂM TRA không trùng người đề nghị
    NẾU trùng: CHỜ bộ phận mua hàng xử lý ủy quyền
    NẾU không trùng: GIAO quyền thao tác đúng thẩm quyền
```

Đặc biệt, `soTien = 0` và thiếu chứng từ phải dừng vì số tiền, không được trả kết quả BR-01 rồi xem như đã xử lý xong lỗi đầu vào.

## 3. Viết điều kiện FEEL không nhầm ngữ cảnh

### 3.1. Ô đầu vào của bảng DMN

Một ô điều kiện đầu vào thường dùng phép thử đơn ngôi: giá trị của cột đã được xác định ở tiêu đề, nên ô chỉ viết phần kiểm tra.

| Giá trị đầu vào được kiểm tra | Nội dung ô FEEL | Cách đọc |
|---|---|---|
| `soTien` | `< 20000000` | Số tiền nhỏ hơn 20 triệu |
| `soTien` | `>= 20000000` | Số tiền lớn hơn hoặc bằng 20 triệu |
| `duChungTu` | `false` | Chứng từ thiếu |
| `duChungTu` | `true` | Chứng từ đủ |
| `soTien` | `-` | Không ràng buộc thêm giá trị của cột này trong dòng đó |

Dấu `-` không có nghĩa là số âm, không có nghĩa là “không có số tiền” và không thay cho bước xác thực. Trong bài này, nó chỉ được áp dụng cho miền số tiền đã hợp lệ.

### 3.2. Biểu thức đầy đủ

Khi viết biểu thức độc lập, phải chỉ rõ biến:

```feel
soTien < 20000000
```

```feel
soTien >= 20000000
```

Không đặt riêng `< 20000000` vào nơi yêu cầu một biểu thức Boolean đầy đủ. Ngược lại, khi điền bảng, hãy kiểm tra công cụ đang yêu cầu phép thử đầu vào hay một biểu thức tổng quát; đừng đổi ngữ cảnh chỉ vì hai cách viết nhìn giống nhau.

Tên biến phải khớp với hợp đồng đầu vào. Chuỗi kết quả cần dấu ngoặc kép; các số dùng trong so sánh không có dấu ngoặc kép và không có dấu phân cách hàng nghìn.

### 3.3. Bảng quyết định của chính sách gốc

Bảng sau **chỉ được gọi sau khi số tiền đã hợp lệ** và cờ chứng từ đã có kiểu Boolean rõ ràng.

**Hit policy: Unique (U).** Mỗi bộ đầu vào trong miền hợp lệ phải khớp đúng một dòng.

| Mã quy tắc | `duChungTu` | `soTien` | Kết quả |
|---|---|---|---|
| BR-01 | `false` | `-` | `"Trả bổ sung"` |
| BR-02 | `true` | `< 20000000` | `"Trưởng bộ phận"` |
| BR-03 | `true` | `>= 20000000` | `"Giám đốc"` |

Tại sao không cần thêm điều kiện số tiền cho BR-01? Sau xác thực, mọi số tiền đều là số nguyên dương. Khi chứng từ thiếu, quyết định duy nhất cần trả là bổ sung hồ sơ, không phải thử ngưỡng để chọn cấp.

Tại sao Unique phù hợp?

- Với `duChungTu = false`, chỉ BR-01 có thể khớp. BR-02 và BR-03 yêu cầu `true`.
- Với `duChungTu = true`, BR-01 không khớp. Mọi số nguyên dương hoặc nhỏ hơn ngưỡng, hoặc lớn hơn hay bằng ngưỡng; không thể đồng thời thuộc cả hai nhóm.
- Vì vậy không có khoảng trống ở đúng 20 triệu và không có trường hợp hai dòng cùng khớp trong miền đầu vào đã xác thực.

Unique không thay cho việc thiết kế điều kiện. Nếu đổi BR-02 thành `<= 20000000` nhưng giữ BR-03 là `>= 20000000`, phiếu đúng ngưỡng sẽ khớp hai dòng; không được chuyển sang “lấy dòng đầu” chỉ để bài thử chạy qua.

### 3.4. Một biểu thức FEEL đầy đủ để kiểm tra chéo

Với cùng tiền điều kiện đầu vào, biểu thức sau phải trả cùng kết quả như bảng:

```feel
if duChungTu = false then
  "Trả bổ sung"
else if soTien < 20000000 then
  "Trưởng bộ phận"
else
  "Giám đốc"
```

Nhánh cuối bao gồm đúng 20 triệu vì nhánh trước chỉ nhận số tiền nhỏ hơn 20 triệu. Biểu thức này không chứa kiểm tra số tiền không hợp lệ và không xác định người duyệt cụ thể. Hai trách nhiệm đó vẫn thuộc luồng bao ngoài.

Biểu thức kiểm tra chéo giúp phát hiện sai khác giữa hai cách thể hiện, nhưng không phải một nguồn chính sách độc lập. Vẫn phải so cả hai với quy tắc nghiệp vụ và kết quả mong đợi do người có thẩm quyền xác nhận.

## 4. Thiết kế ca kiểm thử để phát hiện lỗi

### Ba điểm sát ngưỡng

Dùng 19.999.999, 20.000.000 và 20.000.001 đồng với cùng điều kiện đủ chứng từ. Khoảng cách một đồng làm rõ chính xác ranh giới. Các giá trị 10 triệu và 30 triệu có thể đều chạy đúng dù dấu bằng tại ngưỡng bị viết sai.

Ca đúng ngưỡng cần kiểm tra cả hai mặt: giám đốc nhận phiếu và trưởng bộ phận không được thao tác duyệt thay. Kết quả trên màn hình ghi đúng cấp chưa đủ nếu quyền thực tế vẫn sai.

### Thiếu chứng từ không phải một biến thể của chọn cấp

Thử thiếu chứng từ ở dưới, bằng và trên ngưỡng. Cả ba đều phải trả bổ sung, không có người duyệt được giao. Riêng P09 bắt được lỗi chỉ xử lý thiếu chứng từ ở nhánh dưới 20 triệu.

Khi người đề nghị bổ sung hồ sơ rồi gửi lại, kiểm tra lại các dữ liệu cần thiết và gọi quyết định với trạng thái mới. Không giữ kết quả “Trả bổ sung” của lần trước như một quyết định bất biến.

### Đầu vào không hợp lệ và xung đột vai trò

P10 kiểm tra lớp xác thực. P11 kiểm tra lớp phân quyền. Không coi P11 là lỗi FEEL chỉ vì biểu thức chọn “Trưởng bộ phận”: cấp được chọn đúng, nhưng cá nhân dự kiến duyệt không được tự duyệt. Kết quả toàn luồng phải là chờ xử lý ủy quyền.

P12 kiểm tra thứ tự xử lý qua ba lần gửi. Chỉ nhìn lần cuối có thể bỏ sót lỗi gọi bảng quá sớm ở lần đầu.

### Thử làm sai có kiểm soát

Trên bản sao thử nghiệm, đổi riêng BR-03 từ `>= 20000000` thành `> 20000000`, giữ BR-02 là `< 20000000`, rồi chạy lại P06. Bảng Unique sẽ không có dòng khớp tại đúng ngưỡng. Nếu bộ thử vẫn báo đạt, hãy xem lại việc so kết quả và bằng chứng.

Sau đó khôi phục chính sách gốc và chạy lại ca đã phát hiện lỗi. Không sửa bản đang vận hành để thực hiện phép thử này. Với biểu thức đầy đủ, cũng phải kiểm tra nhánh cuối thực sự bao gồm dấu bằng, thay vì chỉ nhìn ký hiệu trong bảng.

## 5. Ghi bằng chứng và truy vết

Mỗi ca cần ghi tối thiểu: mã ca, mã phiếu/lần gửi, phiên bản chính sách, đầu vào thực tế, tiền điều kiện, mong đợi, thực tế, có gọi bảng hay không, dòng khớp, tình trạng giao quyền và tham chiếu bằng chứng.

| Mã ca | Quy tắc/yêu cầu | Bằng chứng cần giữ |
|---|---|---|
| TC-06: P06 đủ hồ sơ, đúng 20 triệu | BR-03 → REQ-04 → UAT-03 | Đầu vào, BR-03 khớp, kết quả giám đốc, hàng chờ giám đốc và kiểm tra trưởng bộ phận không thể duyệt |
| TC-09: P09 thiếu hồ sơ | BR-01 và yêu cầu kiểm tra chứng từ trước chọn cấp | Kết quả trả bổ sung, không tạo giao việc duyệt |
| TC-10: P10 bằng 0 | Yêu cầu xác thực số tiền trước bảng | Thông báo yêu cầu sửa, bằng chứng không gọi bảng và không giao duyệt |
| TC-11: P11 trùng người | Yêu cầu không tự duyệt | Cấp được chọn, trạng thái chờ ủy quyền, thao tác tự duyệt bị ngăn |
| TC-12A/B/C: ba lần gửi P12 | Thứ tự xác thực → chứng từ → chọn cấp | Ba bản đầu vào và ba kết quả, không ghi đè mất lần trước |

REQ-04 và UAT-03 là mã truy vết đã có trong tình huống cho BR-03. Các mã TC trong bài là nhãn đề xuất cho bộ thử của bạn, không thay đổi mã phiếu nguồn. Với yêu cầu khác, dùng mã trong danh mục dự án hoặc đặt mã mới có giải thích rõ, không gán tất cả vào REQ-04.

Nếu mới đánh giá thủ công biểu thức trên giấy, ghi “đối chiếu thủ công”, không ghi “đã chạy trên hệ thống”. Khi có môi trường thực thi, ghi công cụ/phiên bản, phiên bản mô hình và đầu vào thực tế để người khác lặp lại được. Ca dừng trước bảng không có dòng khớp; ghi “không áp dụng”, không ghi BR-01.

## 6. Tự đối chiếu sau khi hoàn thành

### Kết quả của dữ liệu đề bài

| Phiếu/lần gửi | Có gọi bảng? | Dòng khớp | Kết quả quyết định hoặc lỗi đầu vào | Kết quả toàn luồng cần kiểm tra |
|---|---|---|---|---|
| P05 | Có | BR-02 | Trưởng bộ phận | Giao đúng cấp, sau kiểm tra không tự duyệt |
| P06 | Có | BR-03 | Giám đốc | Không cho trưởng bộ phận duyệt thay |
| P07 | Có | BR-03 | Giám đốc | Giao đúng cấp, sau kiểm tra không tự duyệt |
| P09 | Có | BR-01 | Trả bổ sung | Chưa giao cấp duyệt |
| P10 | Không | Không áp dụng | Yêu cầu sửa số tiền | Không tạo giao việc duyệt |
| P11 | Có | BR-02 | Trưởng bộ phận | Chờ bộ phận mua hàng xử lý ủy quyền, không cho tự duyệt |
| P12, lần đầu | Không | Không áp dụng | Yêu cầu sửa số tiền | Chưa chạy bảng dù chứng từ cũng thiếu |
| P12, lần hai | Có | BR-01 | Trả bổ sung | Chưa giao giám đốc dù số tiền đã đúng ngưỡng |
| P12, lần cuối | Có | BR-03 | Giám đốc | Giao đúng cấp sau kiểm tra quyền |

Không suy luận rằng P09 phải chuyển giám đốc chỉ vì số tiền đúng 20 triệu. Điều kiện đủ chứng từ là điều kiện bắt buộc để đến bước chọn cấp.

### Kết quả của ca bổ sung tự thiết kế

Các giá trị sau là ca kiểm thử bổ sung, không phải phiếu mới trong mẫu đo hiệu quả:

| Đầu vào | Mong đợi |
|---|---|
| Thiếu `soTien`, đủ chứng từ | Dừng xác thực, không gọi bảng |
| `soTien = -1`, đủ chứng từ | Dừng xác thực, không gọi bảng |
| `soTien = 19999999.5`, đủ chứng từ | Dừng xác thực, không làm tròn |
| `soTien = 19999999`, thiếu chứng từ | BR-01, trả bổ sung |
| `soTien = 20000001`, thiếu chứng từ | BR-01, trả bổ sung |
| `soTien = 1`, đủ chứng từ | BR-02, trưởng bộ phận; tiếp tục kiểm tra quyền |

Nếu thiếu số tiền và thiếu chứng từ cùng lúc, kết quả vẫn phải ưu tiên yêu cầu sửa số tiền. Ca `soTien = 1` giúp xác nhận giá trị nguyên dương nhỏ nhất được chấp nhận, khác với 0.

### Những lỗi cần sửa ngay

| Lỗi | Dấu hiệu kiểm thử | Cách sửa đúng phạm vi |
|---|---|---|
| Dùng `> 20000000` thay cho `>= 20000000` ở BR-03 | P06 không có dòng khớp | Khôi phục dấu bằng, chạy lại ca đúng ngưỡng |
| Dùng `<=` ở BR-02 cùng `>=` ở BR-03 | P06 khớp hai dòng | Làm hai miền loại trừ nhau, giữ Unique |
| Bỏ điều kiện đủ chứng từ ở dòng chọn cấp | P09 có thể khớp cả dòng trả bổ sung lẫn dòng chọn cấp | Bổ sung điều kiện `true`, kiểm tra ba mức tiền khi thiếu chứng từ |
| Đưa số tiền 0 vào BR-02 vì nhỏ hơn ngưỡng | P10 được chọn trưởng bộ phận | Chặn trước bảng, kiểm tra bằng chứng không gọi quyết định |
| Chỉ sửa nhãn cấp, không kiểm tra quyền | P11 tự duyệt được | Chặn giao quyền và thao tác tự duyệt, chờ ủy quyền |
| Chỉ lưu lần gửi cuối của P12 | Không chứng minh được ưu tiên xử lý | Lưu đầu vào/kết quả cho từng lần gửi và thử lại đủ chuỗi |

## 7. Tiêu chí hoàn thành bài thực hành

Chấm mỗi tiêu chí từ 0 đến 2: 0 nếu thiếu; 1 nếu có nhưng chưa đủ bằng chứng; 2 nếu người khác kiểm tra lại được. Mỗi tiêu chí chưa đạt tối đa cần một ghi chú sửa cụ thể.

1. **Phạm vi và trách nhiệm:** tách được xác thực, quyết định và phân quyền; xác định bộ phận mua hàng xử lý ủy quyền, người có thẩm quyền xác nhận chính sách.
2. **Tính nhất quán:** bảng và biểu thức cùng trả kết quả đúng tại ba điểm ngưỡng; chứng từ thiếu không chọn cấp; số tiền sai không vào bảng.
3. **Truy vết và bằng chứng:** nối BR-03 → REQ-04 → UAT-03; có dữ liệu và kết quả thực tế cho từng ca, gồm ba lần gửi P12 và tình trạng giao quyền.
4. **Giải thích và giới hạn:** chỉ ra ca phát hiện lỗi mất dấu bằng, nêu phần nào mới đối chiếu thủ công, không dùng kết quả bài này để tuyên bố đã đạt KPI hoặc được phép triển khai.

Dù tổng điểm cao, bài chưa được chấp nhận nếu vẫn cho phiếu đúng 20 triệu vào sai cấp, đưa phiếu thiếu chứng từ đi duyệt hoặc cho người đề nghị tự duyệt. Sửa quy tắc rồi chạy lại chính ca đã để lọt lỗi; giữ bằng chứng trước và sau sửa.

## Ghi nhớ

Xác thực số tiền trước. Thiếu chứng từ thì trả bổ sung. Chỉ khi đủ điều kiện mới so `< 20000000` với `>= 20000000`. Bảng quyết định chọn cấp, còn việc giao quyền phải bảo đảm người đề nghị không tự duyệt. Bộ thử tốt không chỉ cho thấy ví dụ chạy đúng mà còn phát hiện được một thay đổi nhỏ làm sai chính sách.
