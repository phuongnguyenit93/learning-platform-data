# Phân loại chủ đề bằng quy tắc hoặc mô hình có nhãn

> **Chương:** Phân tích văn bản  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** thiết kế bộ nhãn chủ đề có thể kiểm toán; phân loại văn bản tiếng Việt bằng từ khóa/biểu thức chính quy và bằng mô hình có nhãn; kiểm soát ưu tiên quy tắc, trường hợp không chắc chắn và đa chủ đề; chuẩn bị văn bản, bảo vệ dữ liệu cá nhân, chia train/test hợp lý, ngăn leakage; tính confusion matrix, precision/recall/F1, coverage; so sánh hiệu quả và chi phí vận hành; triển khai các ví dụ Python, R, SQL và bài tập độc lập có đáp án.

## 1. Bài toán nghiệp vụ: định tuyến yêu cầu đến đúng nhóm xử lý

Một ứng dụng đặt chỗ nhận các đoạn văn bản ngắn từ khách:

> “Đã hủy đặt chỗ nhưng vẫn chưa nhận được tiền hoàn lại.”

Hệ thống muốn gán **chủ đề chính** để nhóm chăm sóc xử lý nhanh và có thống kê:

- **`payment`:** lỗi thanh toán, thẻ, ví, hóa đơn, chuyển khoản.
- **`booking`:** tạo/sửa/xác nhận đặt chỗ, lịch và khả năng nhận phòng.
- **`cancellation_refund`:** hủy, chính sách phí hủy và hoàn lại tiền/cọc.
- **`login`:** đăng nhập, tài khoản, mật khẩu, OTP hoặc xác minh.

Trong câu ví dụ, cả “đặt chỗ”, “hủy” và “tiền” cùng xuất hiện. Nếu phân loại bằng keyword “đặt chỗ” đầu tiên, ticket có thể bị chuyển sang nhóm đặt chỗ, dù nhu cầu chính là **hoàn tiền sau hủy**. Nếu chỉ đếm từ “tiền”, hệ thống có thể chuyển nhầm sang thanh toán ban đầu.

Phân loại chủ đề không nhất thiết là một bài toán “câu có từ gì?”. Nó là **quy tắc ra quyết định có đối tượng, thời điểm, chi phí sai và luồng xử lý khi không chắc chắn**.

### 1.1. Ba sản phẩm phân tích khác nhau

| Mục đích | Đầu ra | Cách sử dụng |
|:--|:--|:--|
| **Phân loại để định tuyến** | Chủ đề chính hoặc `ABSTAIN` | Gợi ý đội phụ trách; cho phép người thật sửa nhãn. |
| **Thống kê nhu cầu** | Phân bố chủ đề theo tuần/kênh/cohort | Theo dõi xu hướng và vận hành; cần kiểm sai lệch mẫu. |
| **Khai phá chủ đề chưa biết** | Các cụm/nhóm nội dung gợi ý | Phát hiện nhãn mới; không đồng nghĩa phân loại có nhãn. |

Bài này tập trung vào **phân loại có bộ nhãn xác định trước** bằng **quy tắc** hoặc **mô hình giám sát có nhãn**, không đánh đồng với *topic modeling* không giám sát, phân tích cảm xúc (*sentiment*) hay dự đoán ý định mua.

### 1.2. Câu hỏi cần khóa trước khi triển khai

1. Một ticket bắt buộc **chỉ một nhãn chính** hay có thể **nhiều nhãn**?
2. Nhãn có ý nghĩa cho **định tuyến** hay cho **mô tả nội dung**? Có thể khác nhau.
3. Nếu câu khó hiểu, hệ thống được trả **`ABSTAIN`** hay phải đoán một nhãn?
4. Chi phí gửi nhầm nhóm so với chi phí chuyển cho người kiểm tra là bao nhiêu?
5. Người dùng viết tiếng Việt **có dấu, không dấu, viết tắt** và nhiều chủ đề thì xử lý ra sao?
6. Nhãn chuẩn (*ground truth*) do ai gán, trên mẫu nào và theo chính sách phiên bản nào?
7. Khi có thay đổi tên dịch vụ/luồng nghiệp vụ, ai cập nhật quy tắc và ai duyệt mô hình?

## 2. Thiết kế taxonomy và quy tắc gán nhãn chuẩn

### 2.1. Single-label trong ví dụ chính

Chúng ta đặt bài toán **một ticket → một chủ đề chính**, với bốn lớp và một trạng thái không tự gán:

| Giá trị kỹ thuật | Tên hiển thị | Ví dụ đúng phạm vi | Không tự đánh đồng |
|:--|:--|:--|:--|
| `payment` | Thanh toán | “Chuyển khoản rồi nhưng hệ thống chưa ghi nhận.” | Hoàn tiền khi hủy. |
| `booking` | Đặt chỗ | “Tôi muốn đổi ngày đặt chỗ.” | Câu hỏi điều kiện hủy. |
| `cancellation_refund` | Hủy/hoàn | “Hủy rồi, khi nào hoàn khoản cọc?” | Lỗi trả bằng thẻ khi đặt mới. |
| `login` | Đăng nhập | “Không nhận mã OTP để vào tài khoản.” | Xác nhận đặt chỗ sau khi thanh toán. |
| `ABSTAIN` | Chưa đủ căn cứ | “Ứng dụng không hoạt động, giúp tôi với.” | **Không phải nhãn nghiệp vụ thứ năm** trong bảng ground truth bốn lớp. |

Trong thực tế, cần cân nhắc thêm `other` hoặc `out_of_scope` **như một nhãn chuẩn riêng** nếu dữ liệu đủ và người gán nhãn có quy tắc. Còn `ABSTAIN` ở ví dụ là **hành vi của bộ phân loại** khi không đủ tín hiệu, không được đổi nghĩa thành “khách chọn other”.

### 2.2. Quy tắc gán nhãn khi câu chứa nhiều ý

Hướng dẫn cho chuyên viên gán nhãn:

- Nếu khách yêu cầu **hủy hoặc hoàn tiền của một giao dịch đã hủy**, gán `cancellation_refund` dù có nhắc “đặt chỗ”, “tiền” hoặc “thanh toán”.
- Nếu lỗi xảy ra tại **bước thanh toán của đơn đang tạo**, gán `payment`.
- Nếu khách cần **xác nhận, đổi ngày, đổi giờ** mà không thực sự yêu cầu hủy, gán `booking`.
- Nếu cần **khôi phục quyền truy cập/xác thực**, gán `login`.
- Nếu có hai yêu cầu độc lập và không có một yêu cầu chính, người gán nhãn **đánh dấu đa ý/đề nghị tách ticket** hoặc chuyển sang quy trình multi-label; không ép nhãn theo từ xuất hiện đầu tiên.
- Nếu chỉ có “không vào được app” và không rõ là lỗi đăng nhập hay lỗi ứng dụng, yêu cầu **làm rõ** thay vì tự suy diễn nguyên nhân.

**Ví dụ phủ định:** “Muốn đổi giờ nhận phòng, **không muốn hủy**” nên được nhãn chuẩn `booking`. Một quy tắc tìm keyword “hủy” sẽ mắc lỗi nếu **không đọc ngữ cảnh phủ định**.

### 2.3. Hợp đồng nhãn bắt buộc

Mỗi nhãn chuẩn cần:

```text
ticket_id            : khóa duy nhất theo đơn vị quan sát.
message_at           : thời điểm tiếp nhận văn bản.
message_text         : nội dung đã xử lý quyền riêng tư.
primary_topic        : một trong 4 nhãn.
label_source         : human_review / adjudicated / trusted_process.
annotator_id         : mã quản trị, không đưa thành feature.
label_at             : thời điểm nhãn được duyệt.
taxonomy_version     : phiên bản chính sách chủ đề.
label_guideline      : tài liệu ngắn mô tả ranh giới.
is_ambiguous         : cờ tranh chấp, nếu có.
annotation_status    : FINAL / REVIEW / UNKNOWN.
```

Không xem nhãn máy đã dự đoán là **nhãn chuẩn độc lập** cho chính mô hình đó. Nếu dùng nhãn vận hành vốn được định tuyến tự động để huấn luyện, cần kiểm **feedback loop và confirmation bias**: người xử lý có thể vô tình chấp nhận nhãn cũ dù sai.

### 2.4. Chọn single-label hay multi-label

Trong **single-label**, mô hình softmax/logistic nhiều lớp dự đoán một nhãn trong bốn nhóm. Trong **multi-label**, một ticket có thể mang `[booking, cancellation_refund]` nếu cả hai nhu cầu độc lập đều hiện diện; nhãn mục tiêu là một vector 0/1 theo từng nhóm, không phải một số nguyên duy nhất.

**Không trộn nhãn đa lớp với đa nhãn trong cùng phép đánh giá.** `accuracy_score` single-label, `f1_score(average="macro")` multiclass và `f1_score` multilabel có ý nghĩa/mẫu số khác nhau. Bài chính cố ý dùng **single-label**, còn lựa chọn multi-label được giải thích ở mục 13.

## 3. Hợp đồng dữ liệu, thời điểm và quyền riêng tư

### 3.1. Một bản ghi là một ticket, không phải một token

Đơn vị phân tích (*grain*) là **một yêu cầu/ticket** tại thời điểm phân loại. Nếu cùng ticket có ba tin nhắn follow-up, không được nối thành ba rows có cùng nhãn rồi để một phần vào train, phần khác vào test. Hoặc lấy **tin nhắn đầu tiên** ở thời điểm cần dự báo, hoặc xây aggregate theo một cửa sổ **có sẵn trước prediction origin**.

Một bản ghi còn cần nguồn/kênh, trạng thái dữ liệu, mã người dùng được bảo vệ và thời điểm nhãn có sẵn khi tái dựng đánh giá lịch sử. Khi so chính sách định tuyến, mẫu số là **ticket đủ điều kiện**, không phải số tokens/từ khóa.

### 3.2. Dữ liệu nào có ở thời điểm phân loại?

Nếu muốn phân loại ngay lúc khách gửi tin đầu:

\[
t_{\mathrm{text\ available}}\le t_{\mathrm{prediction\ origin}}.
\]

Không đưa vào model:

- Lịch sử phản hồi của nhân viên xảy ra **sau** tin đầu;
- Nhãn cuối cùng do đội xử lý sửa sau khi giải quyết;
- Thời gian hoàn thành yêu cầu;
- Trạng thái refund/chargeback cuối cùng nếu chưa có khi khách gửi tin;
- Đoạn tóm tắt được sinh từ **toàn bộ hội thoại tương lai**.

Những trường này có thể giúp phân tích hậu nghiệm ở bài toán khác, nhưng gây **time/target leakage** khi đo khả năng phân loại vào lúc tiếp nhận.

### 3.3. Bảo vệ PII và nội dung nhạy cảm

Tin nhắn hỗ trợ có thể chứa **số điện thoại, email, địa chỉ, mã đặt chỗ, tên và thông tin thanh toán**. Trước khi tạo bộ dữ liệu huấn luyện:

1. Hạn chế quyền đọc và export dữ liệu raw.
2. Dùng **redaction/tokenization có kiểm tra** cho dữ liệu không cần thiết; ví dụ `<EMAIL>`, `<PHONE>`, `<BOOKING_ID>`. Quy tắc regex không bảo đảm bắt hết mọi dạng PII.
3. Không dùng email/số điện thoại/các định danh gần duy nhất làm “từ khóa dự đoán” để tăng score.
4. Giữ manifest provenance và quyền truy cập nhãn; xây retention/deletion policy.
5. Khi hiển thị ví dụ lỗi, dùng **dữ liệu giả định/đã ẩn thông tin**, tránh chép nguyên lời người thật vào dashboard.
6. Với mô hình/ngôn ngữ dùng dịch vụ ngoài, kiểm chính sách xử lý dữ liệu, quyền lưu trữ/chia sẻ trước khi gửi văn bản.

Bộ ví dụ dưới đây hoàn toàn **tự tạo** và không chứa thông tin khách hàng thật.

### 3.4. Tiếng Việt và chuẩn hóa văn bản

Tối thiểu cần:

- Chuẩn hóa Unicode nhất quán, ví dụ `unicodedata.normalize("NFC", text)`;
- Lowercase/casefold nhất quán trước kiểm quy tắc;
- Gộp khoảng trắng lặp, chuẩn hóa xuống dòng nếu cần;
- Giữ dấu tiếng Việt khi chúng quan trọng để phân biệt từ;
- Không tự xóa tất cả dấu câu, stopwords, emoji hoặc phủ định **trước khi** kiểm tác động đến nhãn;
- Đánh dấu câu không dấu/viết tắt là một **phân khúc đánh giá riêng**;
- Kiểm liệu ký tự có form tổ hợp khác nhau hay không trước khi so keyword.

Ví dụ “**không muốn hủy**” chứa từ “hủy” nhưng ngữ nghĩa là **không hủy**. Bỏ token “không” như một stopword sẽ làm hỏng tín hiệu. “**hoàn tiền**” là cụm hai từ; tokenizer đơn giản theo dấu cách có thể không giữ toàn cụm khi dùng word n-grams. Vì vậy cần chọn representation phù hợp tiếng Việt và kiểm lỗi thật.

## 4. Bộ số giả định 32 ticket: tách quá khứ và tương lai

### 4.1. Mẫu và thời gian

Để dạy kỹ thuật và tự kiểm số học, ta dùng **32 ticket giả định**, một tin nhắn/ticket:

- `S001–S024`: 24 ticket làm **train/development** từ **01–24/11/2026**;
- `S025–S032`: 8 ticket tương lai làm **holdout** từ **25/11 đến 02/12/2026**;
- Mỗi ngày có một ticket, theo `Asia/Ho_Chi_Minh`;
- Nhãn do chuyên viên giả định đã thống nhất và **chốt trước thời điểm phát hành báo cáo 15/12/2026 00:00+07**;
- Giả định nhãn train đủ thời hạn để được biết trước khi làm các validation folds; trong hệ thống thực phải kiểm `label_available_at` ở từng cutoff.
- Có **4 nhãn**, đúng **6 train + 2 holdout** cho mỗi nhãn;
- Các câu được **sáng tác để minh họa**, không phải tập kiểm chứng hiệu suất của sản phẩm thật.

Các đoạn có tiếng Việt có dấu và ngôn ngữ khá rõ, vì vậy mô hình thật còn cần benchmark riêng cho câu thiếu dấu, lỗi chính tả, đa ngôn ngữ, nhiều ý và lời nhắn quá ngắn.

### 4.2. 24 ticket train/development

| ID | Ngày 11/2026 | Nhãn chuẩn | Văn bản giả định |
|:--|--:|:--|:--|
| S001 | 01 | `payment` | Thẻ ngân hàng bị từ chối khi thanh toán. |
| S002 | 02 | `booking` | Tôi muốn đặt chỗ cho cuối tuần. |
| S003 | 03 | `cancellation_refund` | Cần hủy đặt chỗ và hoàn tiền. |
| S004 | 04 | `login` | Không nhận được mã OTP để đăng nhập. |
| S005 | 05 | `payment` | Ứng dụng báo giao dịch thanh toán thất bại. |
| S006 | 06 | `booking` | Lịch đặt bị trùng với chuyến khác. |
| S007 | 07 | `cancellation_refund` | Phí hủy đơn được tính ra sao? |
| S008 | 08 | `login` | Quên mật khẩu tài khoản. |
| S009 | 09 | `payment` | Hóa đơn cho khoản thanh toán ở đâu? |
| S010 | 10 | `booking` | Đổi ngày đặt chỗ sang thứ sáu. |
| S011 | 11 | `cancellation_refund` | Muốn hoàn tiền sau khi hủy. |
| S012 | 12 | `login` | Tài khoản bị khóa sau nhiều lần đăng nhập. |
| S013 | 13 | `payment` | Chuyển khoản xong nhưng chưa ghi nhận. |
| S014 | 14 | `booking` | Không thấy xác nhận đặt chỗ. |
| S015 | 15 | `cancellation_refund` | Điều kiện hoàn trả sau khi hủy đơn. |
| S016 | 16 | `login` | Không thể xác thực tài khoản. |
| S017 | 17 | `payment` | Ví điện tử bị trừ tiền hai lần. |
| S018 | 18 | `booking` | Tìm chỗ còn trống vào ngày mai. |
| S019 | 19 | `cancellation_refund` | Hủy lịch đặt có mất phí không? |
| S020 | 20 | `login` | Mã OTP hết hạn khi đăng nhập. |
| S021 | 21 | `payment` | Đã thanh toán nhưng trạng thái vẫn chờ. |
| S022 | 22 | `booking` | Thay đổi giờ nhận phòng trong đặt chỗ. |
| S023 | 23 | `cancellation_refund` | Yêu cầu hoàn tiền do chủ chỗ hủy. |
| S024 | 24 | `login` | Đổi số điện thoại xác minh tài khoản. |

**Chú ý:** `S001–S024` được gán nhãn theo **ý định chính của câu** chứ không tự lấy keyword đầu tiên làm ground truth. Train có 6 ví dụ mỗi nhãn, nhưng quá ít để suy hiệu năng tổng quát cho thị trường thật.

### 4.3. Tám ticket holdout tương lai

| ID | Ngày | Nhãn chuẩn (*human gold*) | Tin nhắn | Ý đồ kiểm |
|:--|:--|:--|:--|:--|
| S025 | 25/11 | `payment` | Thanh toán bằng thẻ báo lỗi. | Từ khóa trực tiếp. |
| S026 | 26/11 | `booking` | Tôi cần xác nhận ngày đặt chỗ. | Từ khóa trực tiếp. |
| S027 | 27/11 | `cancellation_refund` | Đã hủy phòng, xin hoàn tiền. | Hai tín hiệu hủy/hoàn. |
| S028 | 28/11 | `login` | OTP không tới, tôi không đăng nhập được. | Viết tắt/đăng nhập. |
| S029 | 29/11 | `payment` | Khoản tiền chuyển khoản chưa hiện trên ứng dụng. | Cụm “chuyển khoản”. |
| S030 | 30/11 | `booking` | Cập nhật thời gian nhận phòng, không muốn hủy. | **Phủ định** gây false positive nếu thấy “hủy”. |
| S031 | 01/12 | `cancellation_refund` | Đã trả chỗ, bao giờ được nhận lại khoản đã cọc? | Diễn đạt gián tiếp, thiếu từ khóa. |
| S032 | 02/12 | `login` | Không mở được ứng dụng sau khi đổi máy. | Thiếu từ khóa đăng nhập rõ ràng. |

**Không được:** đọc nhãn S025–S032 để viết thêm keyword, chọn mô hình, chọn threshold rồi vẫn gọi điểm trên chính S025–S032 là “đánh giá ngoài mẫu chưa nhìn thấy”. Trong bài, ta **cố ý công bố luật và các câu** để dạy cách tính; đây là **demo số học**, không phải holdout mù dùng để tuyên bố hiệu quả sản xuất.

## 5. Phương pháp A: phân loại bằng quy tắc có thứ tự ưu tiên

### 5.1. Quy tắc thực thi trên bản text đã chuẩn hóa

Ta chọn một **baseline rule engine** đơn giản, deterministic, ưu tiên:

1. `cancellation_refund` nếu có cụm hủy/hoàn;
2. `payment` nếu có cụm thanh toán, ví, thẻ, hóa đơn, chuyển khoản;
3. `booking` nếu có đặt chỗ, lịch đặt, nhận phòng, xác nhận, đổi ngày;
4. `login` nếu có đăng nhập, OTP, mật khẩu, tài khoản hoặc xác thực;
5. Không khớp → `ABSTAIN`.

Bộ regex minh họa sau **không có semantic negation handling**; việc ưu tiên hủy trước đặt chỗ là **chủ ý** nhưng cũng tạo lỗi có thể dự đoán ở S030. Cùng text được chuẩn hóa bằng Unicode NFC, casefold và khoảng trắng.

| Thứ tự | Nhãn trả về | Các nhóm tín hiệu cơ bản |
|--:|:--|:--|
| 1 | `cancellation_refund` | `hủy`, `hoàn tiền`, `phí hủy`, `hoàn trả`, `hoàn cọc` |
| 2 | `payment` | `thanh toán`, `chuyển khoản`, `hóa đơn`, `ví điện tử`, `thẻ ngân hàng` |
| 3 | `booking` | `đặt chỗ`, `xác nhận`, `lịch đặt`, `nhận phòng`, `chỗ còn trống`, `đổi ngày` |
| 4 | `login` | `đăng nhập`, `otp`, `mật khẩu`, `tài khoản`, `xác thực`, `xác minh` |
| Không khớp | `ABSTAIN` | Chuyển chuyên viên hoặc yêu cầu làm rõ. |

**Vì sao thứ tự quan trọng?** `S003` có cả “hủy”, “đặt chỗ”, “hoàn tiền”; nếu kiểm đặt chỗ trước hủy, nó bị chuyển sai nhóm. Ngược lại `S030` có “không muốn hủy” nên rule chỉ dựa vào có/không có keyword sẽ chuyển sai sang hủy. Một engine thật cần quy tắc phủ định/phạm vi ngữ cảnh, khai báo ưu tiên, bộ kiểm hồi quy và review.

### 5.2. Ưu điểm, nhược điểm và điểm hòa

**Ưu điểm** của rule engine:

- Dễ kiểm toán: xác định được cụm nào và thứ tự nào gây ra dự đoán;
- Có thể dùng khi rất ít nhãn, chính sách phân loại hẹp và rõ;
- Có thể đặt `ABSTAIN` khi không khớp, tránh đoán bừa;
- Không cần thời gian huấn luyện, suy luận thường nhẹ;
- Dễ yêu cầu chuyên gia nghiệp vụ duyệt từng rule.

**Hạn chế**:

- Khó bao phủ diễn đạt gián tiếp, không dấu, sai chính tả, tiếng lóng;
- Keyword “hủy” trong câu phủ định hoặc trích dẫn dễ tạo false positive;
- Các rule xung đột phải được xử lý có chủ đích;
- Khi quy tắc lớn, việc bảo trì, test phạm vi và thay đổi ưu tiên có thể phức tạp;
- Regex matching không tự “hiểu” ý nghĩa ngữ cảnh;
- Từ khóa có thể phản ánh thay đổi cách viết/kênh hơn là thay đổi nhu cầu thực.

**Nguyên tắc không phá bài toán:** Một rule tốt không chỉ có `accuracy` trên các trường hợp nó tự chọn phân loại; phải báo **coverage, abstention và lỗi trong những case đã được tự động định tuyến**.

## 6. Đo hiệu suất bộ quy tắc bằng tay trước khi viết code

### 6.1. Dự đoán từng ticket holdout

Áp thứ tự quy tắc đã công bố ở mục 5:

| ID | Nhãn chuẩn | Dự đoán quy tắc | Lý do |
|:--|:--|:--|:--|
| S025 | `payment` | `payment` | Có “thanh toán”. |
| S026 | `booking` | `booking` | Có “xác nhận”, “đặt chỗ”. |
| S027 | `cancellation_refund` | `cancellation_refund` | Có “hủy”, “hoàn tiền”. |
| S028 | `login` | `login` | Có “OTP”, “đăng nhập”. |
| S029 | `payment` | `payment` | Có “chuyển khoản”. |
| **S030** | **`booking`** | **`cancellation_refund`** | Sai do bắt “hủy” trong câu **“không muốn hủy”**. |
| **S031** | **`cancellation_refund`** | **`ABSTAIN`** | Không chứa cụm có trong dictionary, dù ngữ nghĩa là hoàn lại cọc. |
| **S032** | **`login`** | **`ABSTAIN`** | Không nói rõ “đăng nhập”, “tài khoản” hay “OTP”. |

Đây là **đánh giá chức năng của bộ quy tắc đã nêu**, trên những tin nhắn giả định được cố ý chọn để minh họa ưu/nhược điểm. Không dùng bảng này làm bằng chứng một bộ quy tắc tổng quát hóa tốt trên nguồn thật.

### 6.2. Coverage, selective accuracy và accuracy end-to-end

Trong 8 ticket:

```text
Tổng ticket             = 8.
Tự gán một nhãn          = 6.
ABSTAIN                 = 2.
Gán đúng trong số tự gán = 5.
Gán sai trong số tự gán  = 1 (S030).

Coverage (tự phân loại)
  = 6 / 8 = 75%.

Selective accuracy (trong số đã tự gán)
  = 5 / 6 ≈ 83,33%.

Selective error rate (trong số đã tự gán)
  = 1 / 6 ≈ 16,67%.

End-to-end exact-match accuracy,
coi ABSTAIN là chưa hoàn thành phân loại tự động
  = 5 / 8 = 62,50%.
```

**Ba số 75%, 83,33%, 62,50% trả lời ba câu hỏi khác nhau.** Nếu bộ quy tắc chỉ gán cho đúng 1 ticket rất dễ và từ chối 7 ticket, selective accuracy có thể 100% nhưng automation coverage chỉ 12,5%. Vì vậy không thể so selective accuracy của một hệ thống với end-to-end accuracy của hệ thống khác.

### 6.3. Confusion matrix có cột từ chối

Hàng là nhãn chuẩn; cột là quyết định của rule engine:

| Nhãn chuẩn \\ Dự đoán | `payment` | `booking` | `cancellation_refund` | `login` | `ABSTAIN` | Tổng hàng |
|:--|--:|--:|--:|--:|--:|--:|
| `payment` | **2** | 0 | 0 | 0 | 0 | **2** |
| `booking` | 0 | **1** | **1** | 0 | 0 | **2** |
| `cancellation_refund` | 0 | 0 | **1** | 0 | **1** | **2** |
| `login` | 0 | 0 | 0 | **1** | **1** | **2** |
| **Tổng cột** | **2** | **1** | **2** | **1** | **2** | **8** |

`ABSTAIN` là một **cột quyết định**. Tập nhãn chuẩn của ví dụ **không có hàng ABSTAIN**, bởi mỗi ticket đã được chuyên viên gán một trong bốn nhãn. Nếu trong hệ thống thật có nhãn chuẩn `out_of_scope`, thêm **hàng của nhãn đó** riêng; không đánh đồng với việc mô hình chưa tự tin.

### 6.4. Precision, recall, F1 theo từng lớp

Với một lớp c:

\[
\mathrm{Precision}_c
=\frac{TP_c}{TP_c+FP_c},
\quad
\mathrm{Recall}_c
=\frac{TP_c}{TP_c+FN_c},
\]

\[
\mathrm{F1}_c
=\frac{2P_cR_c}{P_c+R_c}
=\frac{2TP_c}{2TP_c+FP_c+FN_c}.
\]

Khi tính **single-label với quyền từ chối**, một ticket gold là `login` nhưng model trả `ABSTAIN` vẫn là một **false negative của login**. Không được xóa nó khỏi recall chỉ vì model không gán lớp.

| Nhãn | TP | FP | FN | Precision | Recall | F1 |
|:--|--:|--:|--:|--:|--:|--:|
| `payment` | 2 | 0 | 0 | **1,0000** | **1,0000** | **1,0000** |
| `booking` | 1 | 0 | 1 | **1,0000** | **0,5000** | **0,6667** |
| `cancellation_refund` | 1 | 1 | 1 | **0,5000** | **0,5000** | **0,5000** |
| `login` | 1 | 0 | 1 | **1,0000** | **0,5000** | **0,6667** |

Trung bình không trọng số theo **bốn nhãn nghiệp vụ**:

\[
\mathrm{MacroPrecision}
=\frac{1+1+0,5+1}{4}
=\boxed{0,875}.
\]

\[
\mathrm{MacroRecall}
=\frac{1+0,5+0,5+0,5}{4}
=\boxed{0,625}.
\]

\[
\mathrm{MacroF1}
=\frac{1+\frac23+\frac12+\frac23}{4}
=\boxed{\frac{17}{24}\approx0,7083}.
\]

Không lấy `F1(MacroPrecision, MacroRecall)` rồi gọi là **macro-F1**: theo định nghĩa ở đây phải tính F1 **riêng từng lớp rồi mới lấy trung bình**; hai phép thường cho kết quả khác nhau.

### 6.5. Kết luận mức độ dùng được

Trong bộ số minh họa:

- Rules định tuyến được **6/8** ticket, nhưng có **1 lỗi** trong phần đã tự động định tuyến.
- Sai nguy hiểm nhất là **S030**: câu phủ định khiến khách chỉ muốn đổi giờ bị chuyển sang nhóm hủy/hoàn.
- Hai trường hợp **S031–S032** chưa có đủ keyword; abstain có thể chấp nhận nếu **người kiểm tra** còn nguồn lực.
- Không được khẳng định “rules chính xác 83,33% tổng thể” mà không nói đó là **selective accuracy trên 6 ticket**.

Nếu mục tiêu là **thống kê phân bố chủ đề**, việc bỏ hai ticket abstain sẽ gây **selection bias** nếu những câu khó có phân bố chủ đề khác những câu dễ. Cần tổng hợp nhãn do chuyên viên xử lý hoặc công bố tỷ lệ chưa phân loại riêng, thay vì coi như không có nhu cầu.

## 7. Python tự chứa: dựng data, giữ holdout và viết rule engine

### 7.1. Khởi tạo 32 ticket và kiểm nhãn

Mã dùng `Python 3` và `pandas`. Các từ/câu là dữ liệu giả định; **không có lệnh tải dữ liệu bên ngoài**. Bài chỉ cung cấp mã để thực hành, không thực thi trong lượt soạn tài liệu.

```python
import math
import re
import unicodedata

import numpy as np
import pandas as pd

LABELS = [
    "payment",
    "booking",
    "cancellation_refund",
    "login",
]
ABSTAIN = "ABSTAIN"

# (label, text), đúng thứ tự ID S001..S032 và ngày 01/11..02/12.
rows = [
    ("payment", "Thẻ ngân hàng bị từ chối khi thanh toán."),
    ("booking", "Tôi muốn đặt chỗ cho cuối tuần."),
    ("cancellation_refund", "Cần hủy đặt chỗ và hoàn tiền."),
    ("login", "Không nhận được mã OTP để đăng nhập."),
    ("payment", "Ứng dụng báo giao dịch thanh toán thất bại."),
    ("booking", "Lịch đặt bị trùng với chuyến khác."),
    ("cancellation_refund", "Phí hủy đơn được tính ra sao?"),
    ("login", "Quên mật khẩu tài khoản."),
    ("payment", "Hóa đơn cho khoản thanh toán ở đâu?"),
    ("booking", "Đổi ngày đặt chỗ sang thứ sáu."),
    ("cancellation_refund", "Muốn hoàn tiền sau khi hủy."),
    ("login", "Tài khoản bị khóa sau nhiều lần đăng nhập."),
    ("payment", "Chuyển khoản xong nhưng chưa ghi nhận."),
    ("booking", "Không thấy xác nhận đặt chỗ."),
    ("cancellation_refund", "Điều kiện hoàn trả sau khi hủy đơn."),
    ("login", "Không thể xác thực tài khoản."),
    ("payment", "Ví điện tử bị trừ tiền hai lần."),
    ("booking", "Tìm chỗ còn trống vào ngày mai."),
    ("cancellation_refund", "Hủy lịch đặt có mất phí không?"),
    ("login", "Mã OTP hết hạn khi đăng nhập."),
    ("payment", "Đã thanh toán nhưng trạng thái vẫn chờ."),
    ("booking", "Thay đổi giờ nhận phòng trong đặt chỗ."),
    ("cancellation_refund", "Yêu cầu hoàn tiền do chủ chỗ hủy."),
    ("login", "Đổi số điện thoại xác minh tài khoản."),
    # Holdout tương lai: S025..S032.
    ("payment", "Thanh toán bằng thẻ báo lỗi."),
    ("booking", "Tôi cần xác nhận ngày đặt chỗ."),
    ("cancellation_refund", "Đã hủy phòng, xin hoàn tiền."),
    ("login", "OTP không tới, tôi không đăng nhập được."),
    ("payment", "Khoản tiền chuyển khoản chưa hiện trên ứng dụng."),
    ("booking", "Cập nhật thời gian nhận phòng, không muốn hủy."),
    ("cancellation_refund",
     "Đã trả chỗ, bao giờ được nhận lại khoản đã cọc?"),
    ("login", "Không mở được ứng dụng sau khi đổi máy."),
]

df = pd.DataFrame(rows, columns=["gold_topic", "message_text"])
df.insert(
    0, "ticket_id",
    [f"S{i:03d}" for i in range(1, len(df) + 1)],
)
df.insert(
    1,
    "message_at",
    pd.date_range(
        "2026-11-01", periods=len(df), freq="D",
        tz="Asia/Ho_Chi_Minh",
    ),
)

assert len(df) == 32
assert df["ticket_id"].is_unique
assert df["message_at"].is_monotonic_increasing
assert df["message_at"].diff().dropna().eq(
    pd.Timedelta(days=1)
).all()
assert set(df["gold_topic"]) == set(LABELS)
assert df["gold_topic"].value_counts().to_dict() == {
    label: 8 for label in LABELS
}

train = df.iloc[:24].copy()
test = df.iloc[24:].copy()
assert len(train) == 24 and len(test) == 8
assert train["message_at"].max() < test["message_at"].min()
assert set(train["ticket_id"]).isdisjoint(
    set(test["ticket_id"])
)
assert train["gold_topic"].value_counts().to_dict() == {
    label: 6 for label in LABELS
}
assert test["gold_topic"].value_counts().to_dict() == {
    label: 2 for label in LABELS
}
print(df[["ticket_id", "message_at", "gold_topic"]])
```

### 7.2. Chuẩn hóa Unicode NFC và khoảng trắng

```python
def normalize_text(raw):
    # Chính sách demo: không dùng nội dung không phải chuỗi
    # làm tín hiệu; production cần flag missing-text riêng.
    if not isinstance(raw, str):
        return ""
    text = unicodedata.normalize("NFC", raw).casefold()
    text = re.sub(r"\s+", " ", text, flags=re.UNICODE)
    return text.strip()

assert normalize_text("  MÃ    OTP  ") == "mã otp"
assert normalize_text("ĐĂNG   NHẬP") == "đăng nhập"
assert normalize_text(None) == ""

# Chỉ biến đổi xác định theo từng dòng; không học vocabulary
# hay tham số từ toàn bộ phân phối.
train["text_norm"] = train["message_text"].map(normalize_text)
test["text_norm"] = test["message_text"].map(normalize_text)
assert train["text_norm"].str.len().gt(0).all()
assert test["text_norm"].str.len().gt(0).all()
```

**Chi tiết để thử:** hai cách viết Unicode có thể nhìn giống nhau nhưng khác codepoints nếu không chuẩn hóa. Không bỏ dấu hàng loạt theo thói quen: `ma`, `mã`, `má` có thể mang nghĩa khác. Tập text thực cần kiểm cả văn bản **không dấu** (ví dụ “hoan tien”), vì bộ regex hiện tại cố ý chưa xử lý nó.

### 7.3. Bộ quy tắc deterministic có thể kiểm từng nhánh

```python
RULE_PATTERNS = [
    ("cancellation_refund", re.compile(
        r"hủy|hoàn\s+tiền|phí\s+hủy|hoàn\s+trả|hoàn\s+cọc"
    )),
    ("payment", re.compile(
        r"thanh\s+toán|chuyển\s+khoản|hóa\s+đơn|"
        r"ví\s+điện\s+tử|thẻ\s+ngân\s+hàng"
    )),
    ("booking", re.compile(
        r"đặt\s+chỗ|xác\s+nhận|lịch\s+đặt|"
        r"nhận\s+phòng|chỗ\s+còn\s+trống|đổi\s+ngày"
    )),
    ("login", re.compile(
        r"đăng\s+nhập|otp|mật\s+khẩu|"
        r"tài\s+khoản|xác\s+thực|xác\s+minh"
    )),
]

def classify_rule(raw):
    text = normalize_text(raw)
    if not text:
        return ABSTAIN
    for label, pattern in RULE_PATTERNS:
        if pattern.search(text):
            return label
    return ABSTAIN

assert classify_rule(
    "Cần hủy đặt chỗ và hoàn tiền."
) == "cancellation_refund"
assert classify_rule(
    "Cập nhật thời gian nhận phòng, không muốn hủy."
) == "cancellation_refund"  # LỖI CÓ CHỦ ĐÍCH.
assert classify_rule(
    "Đã trả chỗ, bao giờ được nhận lại khoản đã cọc?"
) == ABSTAIN
assert classify_rule(
    "Không mở được ứng dụng sau khi đổi máy."
) == ABSTAIN
```

**Tại sao không sửa ngay S030 trong code?** Để giữ bộ quy tắc minh họa và lời giải hoàn toàn nhất quán. Trong một dự án thật, đội có thể thêm logic phủ định theo cụm hoặc đưa câu tranh chấp sang review, nhưng **sau khi nhìn holdout để sửa rule thì phải tạo holdout mới** để có đánh giá cuối không thiên lệch.

### 7.4. Chấm rules với quyền từ chối

```python
gold = test["gold_topic"].tolist()
rule_pred = test["message_text"].map(classify_rule).tolist()

expected_rule_pred = [
    "payment",
    "booking",
    "cancellation_refund",
    "login",
    "payment",
    "cancellation_refund",
    ABSTAIN,
    ABSTAIN,
]
assert rule_pred == expected_rule_pred

eligible_n = len(gold)
covered = [p != ABSTAIN for p in rule_pred]
covered_n = sum(covered)
correct_n = sum(
    p == y for p, y in zip(rule_pred, gold)
)
correct_covered_n = sum(
    p == y and p != ABSTAIN
    for p, y in zip(rule_pred, gold)
)
wrong_covered_n = covered_n - correct_covered_n

coverage = covered_n / eligible_n
selective_accuracy = correct_covered_n / covered_n
overall_exact_match = correct_n / eligible_n

assert eligible_n == 8
assert covered_n == 6
assert correct_n == correct_covered_n == 5
assert wrong_covered_n == 1
assert math.isclose(coverage, 0.75)
assert math.isclose(selective_accuracy, 5/6)
assert math.isclose(overall_exact_match, 5/8)
print(
    "Coverage / covered accuracy / overall accuracy:",
    coverage, selective_accuracy, overall_exact_match
)
```

### 7.5. Confusion matrix và macro F1 tính rõ từng lớp

```python
from sklearn.metrics import confusion_matrix

all_outputs = LABELS + [ABSTAIN]
conf = confusion_matrix(
    gold, rule_pred, labels=all_outputs
)
assert conf.shape == (5, 5)

# Hàng gold ABSTAIN bằng 0 vì dataset không có
# nhãn chuẩn ABSTAIN. Lấy bốn hàng đầu và 5 cột.
expected_conf = np.array([
    [2, 0, 0, 0, 0],  # gold payment
    [0, 1, 1, 0, 0],  # gold booking
    [0, 0, 1, 0, 1],  # gold cancellation_refund
    [0, 0, 0, 1, 1],  # gold login
    [0, 0, 0, 0, 0],  # gold ABSTAIN: none
])
assert np.array_equal(conf, expected_conf)

per_label = []
for label in LABELS:
    tp = sum(
        y == label and p == label
        for y, p in zip(gold, rule_pred)
    )
    fp = sum(
        y != label and p == label
        for y, p in zip(gold, rule_pred)
    )
    fn = sum(
        y == label and p != label
        for y, p in zip(gold, rule_pred)
    )
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    per_label.append({
        "label": label, "tp": tp, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
    })

scores = pd.DataFrame(per_label).set_index("label")
macro_f1 = scores["f1"].mean()
assert math.isclose(macro_f1, 17/24)
assert math.isclose(scores["precision"].mean(), 0.875)
assert math.isclose(scores["recall"].mean(), 0.625)
print(scores.round(4).to_string())
print("Macro F1:", macro_f1)
```

**Quan trọng:** đặt `ABSTAIN` trong một nhãn output riêng giúp kiểm cột chưa phân loại. Không vô tình tính macro F1 trên cả một **lớp ABSTAIN không có nhãn chuẩn**, vì khi đó metric bị phụ thuộc vào một lớp kỹ thuật không thuộc taxonomy. Với bài chính, lấy macro trung bình **đúng bốn nhãn gold**.

## 8. Phương pháp B: mô hình có nhãn với TF-IDF và hồi quy logistic

### 8.1. Học từ văn bản có nhãn như thế nào?

Thay vì tự định nghĩa keyword cho từng lớp, mô hình giám sát học một hàm:

\[
\widehat f:
\text{văn bản tại thời điểm tiếp nhận}
\longrightarrow
\{\text{payment, booking, cancellation_refund, login}\}.
\]

Một cách làm **baseline tương đối nhẹ và dễ tái lập**:

1. Chuẩn hóa Unicode/case theo cùng chính sách train và inference.
2. Biến chuỗi thành vector **TF-IDF n-grams** chỉ học vocabulary và IDF từ train.
3. Fit **LogisticRegression** đa lớp trên vector đó và nhãn con người đã chốt.
4. Đánh giá qua folds **không dùng vocabulary/IDF của validation trước khi fit**.
5. Chỉ sau khi khóa lựa chọn, fit trên toàn train rồi chấm holdout tương lai.

TF-IDF của n-gram `g` trong document `d` thường có dạng:

\[
\mathrm{TFIDF}(g,d)
=\mathrm{TF}(g,d)\times\mathrm{IDF}(g),
\]

với nhiều công thức TF/IDF/normalization khác nhau theo thư viện và tùy chọn. **IDF là thống kê học từ bộ văn bản train**, nên fit `TfidfVectorizer` trên cả train+test trước khi chia là **preprocessing leakage**, dù không dùng nhãn test.

### 8.2. Vì sao chọn character n-grams 3–5 trong minh họa?

Tiếng Việt có từ nhiều âm tiết viết cách nhau như “đặt chỗ”, “thanh toán”, “hoàn tiền”. Word-based tokenizer theo dấu cách có thể cắt “thanh/toán” thành hai token độc lập. **Character n-grams** (3–5 ký tự) có thể học các đoạn nằm trong “hoàn tiền”, “đăng nhập”, và chịu được một số biến thể khoảng trắng hơn mô hình chỉ dựa từ đầy đủ.

Nhưng character n-grams **không hiểu ngữ nghĩa** và cũng có thể nhạy với lỗi gõ, viết không dấu, câu quá ngắn, phủ định; nó có thể học các pattern bề mặt trùng với nhãn trong sample nhỏ. Đây là một **baseline** hợp lý để bắt đầu, không phải mô hình tiếng Việt tối ưu mặc định.

Các lựa chọn khác khi có lý do: word n-grams sau Vietnamese word segmentation, fastText, embeddings, mô hình transformer tiếng Việt/đa ngôn ngữ, hoặc quy trình hybrid rules + model. Mọi phương pháp phải được so trên **cùng dữ liệu, cùng kỳ và cùng contract nhãn**.

### 8.3. Vì sao model không tự phân loại thành `ABSTAIN`?

LogisticRegression multiclass mặc định **luôn chọn một lớp trong các lớp đã học** khi gọi `predict`. Nó không được học nhãn `ABSTAIN` trong ví dụ. Muốn mô hình có quyền từ chối, cần **quy tắc quyết định riêng** dựa trên xác suất/độ tự tin được đánh giá, chẳng hạn:

\[
\mathrm{decision}(x)=
\begin{cases}
\arg\max_c \hat p(c\mid x),
& \max_c\hat p(c\mid x)\ge\tau,\\
\mathrm{ABSTAIN}, & \text{ngược lại.}
\end{cases}
\]

Ngưỡng `\tau` phải chọn từ **validation và chi phí định tuyến sai vs kiểm thủ công**, không chọn sau khi thấy kết quả holdout. Xác suất logistic trên bộ ít dữ liệu cũng **chưa chắc calibrated**; `max\hat p` không đo hết uncertainty của out-of-distribution text.

## 9. Python scikit-learn: Pipeline TF-IDF và validation theo thời gian

### 9.1. Xây pipeline, giữ IDF/vocabulary bên trong fold

Mã dưới **tiếp nối biến `train`, `test`, `LABELS`, `normalize_text` của mục 7**. Không đưa `ticket_id` hoặc `message_at` trực tiếp vào vectorizer: dùng thời gian để split; không cho model học ID ticket.

```python
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.base import clone

X_train = train["text_norm"].copy()
y_train = train["gold_topic"].copy()
X_test = test["text_norm"].copy()
y_test = test["gold_topic"].copy()

text_model = Pipeline(steps=[
    ("tfidf", TfidfVectorizer(
        analyzer="char",
        ngram_range=(3, 5),
        lowercase=False,   # đã casefold trong normalize_text
        min_df=1,
        sublinear_tf=True,
    )),
    ("classifier", LogisticRegression(
        max_iter=1500,
        random_state=42,
    )),
])

assert len(X_train) == 24
assert len(X_test) == 8
assert y_train.value_counts().to_dict() == {
    label: 6 for label in LABELS
}
print(text_model)
```

**Không được**:

```python
# ANTI-PATTERN:
# bad_matrix = TfidfVectorizer(...).fit_transform(
#     pd.concat([X_train, X_test])
# )
# rồi CV classifier trên ma trận này.
#
# Sai vì validation/holdout đã ảnh hưởng vocabulary và IDF.
```

### 9.2. TimeSeriesSplit trên train và các nhãn trong mỗi fold

Vì 24 train cases được sắp theo ngày, mô phỏng ba fold mở rộng với mỗi validation 4 ngày:

| Fold | Fit vectorizer + classifier trên | Chỉ transform/chấm trên | Kích thước |
|:--|:--|:--|--:|
| 1 | S001–S012 (01–12/11) | S013–S016 | **12 / 4** |
| 2 | S001–S016 (01–16/11) | S017–S020 | **16 / 4** |
| 3 | S001–S020 (01–20/11) | S021–S024 | **20 / 4** |

Mỗi phần validation chứa **đúng một ticket của mỗi lớp**, còn các phần train chứa **3/4/5 ticket của mỗi lớp**. Bộ số được sắp như vậy **để demo hoạt động fold**, không phải vì thực tế lúc nào phân bố theo ngày cũng cân bằng.

```python
from sklearn.model_selection import TimeSeriesSplit, cross_validate

cv = TimeSeriesSplit(
    n_splits=3,
    test_size=4,
)
fold_summaries = []
for tr_idx, val_idx in cv.split(X_train):
    assert tr_idx.max() < val_idx.min()
    assert set(y_train.iloc[tr_idx]) == set(LABELS)
    assert set(y_train.iloc[val_idx]) == set(LABELS)
    fold_summaries.append((len(tr_idx), len(val_idx)))
assert fold_summaries == [(12, 4), (16, 4), (20, 4)]

# clone Pipeline cho từng fold:
# train-fold mới được fit IDF/vocabulary, rồi fit Logistic.
cv_scores = cross_validate(
    text_model,
    X_train,
    y_train,
    cv=cv,
    scoring={
        "macro_f1": "f1_macro",
        "accuracy": "accuracy",
    },
    return_train_score=False,
    error_score="raise",
    n_jobs=1,
)
assert len(cv_scores["test_macro_f1"]) == 3
assert len(cv_scores["test_accuracy"]) == 3
assert np.isfinite(cv_scores["test_macro_f1"]).all()
assert np.isfinite(cv_scores["test_accuracy"]).all()

print("Train-CV macro-F1 by fold:", cv_scores["test_macro_f1"])
print("Train-CV accuracy by fold:", cv_scores["test_accuracy"])
```

**Không công bố trước con số CV F1 hay test F1 của model**: chúng phải được thu từ chạy code với phiên bản scikit-learn cụ thể và bộ dữ liệu/chính sách cố định. Với mỗi fold chỉ 4 văn bản, điểm rất nhiễu và không đủ bảo đảm một model dùng tốt trong thực tế.

### 9.3. Baseline supervised phải được so công bằng

Vì train có đúng 6 tin nhắn cho mỗi nhãn, một `DummyClassifier(strategy="most_frequent")` có thể chọn một nhãn theo cách phá hòa khi các lớp cùng tần suất. Trên 8 test có 2 tin nhắn mỗi nhãn, luôn dự đoán một lớp cho:

```text
Đúng 2/8 => accuracy = 25%.
Lớp được chọn:
  precision = 2/8 = 0,25;
  recall = 2/2 = 1;
  F1 = 2×0,25×1/(0,25+1) = 0,4.
Ba lớp còn lại F1 = 0.
Macro F1 = 0,4/4 = 0,1.
```

**Đây là tính tay của một baseline luôn đoán một lớp trên test cân bằng**, không phải kết quả đã chạy scikit-learn. Trong CV, phải fit Dummy trên từng fold riêng; nếu phân bố fold thay đổi, class được chọn và điểm có thể đổi. Bộ quy tắc có `ABSTAIN` và model forced-choice có **điều kiện phục vụ khác nhau**, cần công bố coverage và chi phí review để so công bằng.

### 9.4. Fit cuối trên 24 train, dự đoán 8 holdout

Chỉ sau khi khóa phương pháp/chọn hyperparameters bằng validation trên train:

```python
# Demo chọn cấu hình đã cố định, không dùng holdout để tune.
final_model = clone(text_model)
final_model.fit(X_train, y_train)

model_pred = final_model.predict(X_test)
model_proba = final_model.predict_proba(X_test)
classes = final_model.named_steps["classifier"].classes_

assert len(model_pred) == 8
assert model_proba.shape == (8, 4)
assert set(classes) == set(LABELS)
assert np.isfinite(model_proba).all()
assert np.allclose(model_proba.sum(axis=1), 1.0)
assert set(model_pred).issubset(set(LABELS))

from sklearn.metrics import (
    accuracy_score, f1_score, confusion_matrix,
    classification_report,
)
model_accuracy = accuracy_score(y_test, model_pred)
model_macro_f1 = f1_score(
    y_test, model_pred,
    labels=LABELS,
    average="macro",
    zero_division=0,
)
model_conf = confusion_matrix(
    y_test, model_pred, labels=LABELS
)
assert model_conf.shape == (4, 4)
assert model_conf.sum() == 8

results = test[["ticket_id","message_text","gold_topic"]].copy()
results["model_pred"] = model_pred
results["max_class_score"] = model_proba.max(axis=1)
print(results.to_string(index=False))
print("Holdout accuracy:", model_accuracy)
print("Holdout macro-F1:", model_macro_f1)
print(model_conf)
print(classification_report(
    y_test, model_pred, labels=LABELS, zero_division=0
))
```

**Không gán giá trị từ bảng đánh giá rules ở mục 6 cho mô hình này.** Hệ số/đầu ra của LogisticRegression phụ thuộc dữ liệu, TF-IDF và việc fit; kết quả cần chạy/kiểm độc lập và phải được ghi kèm phiên bản.

### 9.5. Chọn ngưỡng từ chối ở validation, không từ holdout

Nguyên tắc triển khai với classifier xác suất:

```python
# CHỈ MINH HỌA cách áp ngưỡng đã khóa trên VALIDATION.
# 0.65 là con số ví dụ, KHÔNG được coi tối ưu.
THRESHOLD = 0.65
best_score = model_proba.max(axis=1)
with_abstention = np.where(
    best_score >= THRESHOLD,
    classes[model_proba.argmax(axis=1)],
    ABSTAIN,
)

covered_model = with_abstention != ABSTAIN
coverage_model = float(np.mean(covered_model))
selective_acc_model = (
    float(np.mean(
        with_abstention[covered_model]
        == y_test.to_numpy()[covered_model]
    ))
    if np.any(covered_model)
    else float("nan")
)
print("Coverage at illustrative threshold:", coverage_model)
print("Selective accuracy:", selective_acc_model)
```

**Không báo số từ ngưỡng 0,65 như hiệu suất được kiểm chứng** nếu ngưỡng được chọn vì có vẻ tốt trên holdout. Trong production phải xác định ngưỡng theo **validation cost trade-off** hoặc model confidence đã được hiệu chuẩn có căn cứ. Nếu không tự gán ticket nào, selective accuracy **không xác định**, không mặc định 100%.

## 10. Thiết kế đánh giá công bằng giữa quy tắc và mô hình có nhãn

### 10.1. Cùng mẫu đánh giá nhưng có thể khác chính sách phục vụ

Không chỉ cần so accuracy mà còn cần so **quyết định vận hành**:

| Khía cạnh | Rule engine | Mô hình TF-IDF có nhãn |
|:--|:--|:--|
| Dữ liệu để cấu hình | Keyword, ưu tiên và ví dụ được chuyên gia duyệt. | Nhãn chuẩn và văn bản train; có thể thêm ví dụ cho validation. |
| Có học tham số từ text? | Không, trừ khi tự xây rule mining. | Có: vocabulary/IDF và hệ số logistic. |
| Xử lý câu chưa biết | `ABSTAIN` nếu không khớp. | `predict` thường ép chọn một lớp; muốn abstain cần policy ngưỡng. |
| Lỗi phủ định | Dễ khi chỉ tìm keyword. | Có thể cũng mắc nếu ít mẫu phủ định. |
| Diễn giải | Rule ID, keyword và thứ tự. | N-grams/hệ số và ví dụ tương tự; cần giải thích cẩn trọng. |
| Thay đổi ngôn ngữ/thuật ngữ | Sửa quy tắc + kiểm regression. | Gán nhãn thêm + train/validate lại. |
| Latency và chi phí | Thường thấp, deterministic. | TF-IDF + linear classifier cũng thường nhẹ; model lớn sẽ đắt hơn. |
| Rủi ro | Rule collision, gap ngôn ngữ, drift. | Leakage, nhãn lỗi, overfit, calibration và drift. |

**Không có một phương pháp luôn thắng.** Nếu taxonomy rất rõ và yêu cầu giải thích từng quyết định, rule engine có thể đủ tốt; khi có nhiều diễn đạt phức tạp và dữ liệu gán nhãn chất lượng, mô hình học có thể bao phủ tốt hơn. Với nhiều tổ chức, thiết kế **hybrid** là lựa chọn hợp lý:

```text
Tin nhắn đến
    ↓
Kiểm dữ liệu/PII, ngôn ngữ và out-of-scope
    ↓
Rules chính sách bắt buộc, có điều kiện cụ thể
    ↓ không có rule đủ chắc
Model phân loại (train bằng labels đã duyệt)
    ↓
Confidence/cost threshold + policy abstain
    ├── đủ chắc: đề xuất đội xử lý
    └── chưa chắc: human review / làm rõ
    ↓
Lưu dự đoán, phiên bản, review outcome và lỗi
```

Nếu sử dụng hybrid, quy tắc có thể **override** model ở những trường hợp cần ưu tiên nghiệp vụ, nhưng cần giám sát **false positive do override** và không chép nhãn rule vào ground truth rồi lấy đó làm chứng cứ model đúng.

### 10.2. Chỉ số đo phải đi cùng “ai chịu chi phí?”

Một baseline không abstain có `coverage=100%` nhưng có thể định tuyến sai nhiều. Một baseline rất dè dặt có coverage thấp nhưng gần như không sai. Nên báo tối thiểu:

- **End-to-end exact-match accuracy** trên toàn bộ eligible tickets (ABSTAIN được coi chưa hoàn tất tự động).
- **Coverage**: tỷ lệ có nhãn tự động.
- **Selective accuracy**: tỷ lệ đúng trong số đã tự gán.
- **Macro F1 theo các lớp gold**: quan tâm lớp ít xuất hiện; không xóa các trường hợp abstain khỏi recall.
- **Per-class recall** cho những lớp nghiệp vụ quan trọng, như `cancellation_refund` có cam kết thời hạn riêng.
- **Confusion matrix** có cột ABSTAIN, cùng mẫu số theo lớp.
- **Manual review volume/latency** và **cost of misrouting**.
- **Tỷ lệ nội dung bị từ chối do an toàn/chính sách** nếu nó là một nhóm khác với “chưa biết chủ đề”.

Ví dụ nếu sai định tuyến hủy/hoàn khiến khách phải chờ lâu hơn sai giữa kênh hỏi đáp thông thường, đội cần một **ma trận chi phí** thay vì chỉ tối ưu macro F1. Ma trận này phải được chuyên gia vận hành cung cấp/duyệt; không tự bịa số tiền vào mô hình rồi gọi là ước lượng chi phí thật.

### 10.3. Precision/recall/F1 không đo tốt việc định tuyến nhầm mọi cặp lớp

Hai sai lầm sau đều làm accuracy giảm một đơn vị:

1. Ticket `booking` bị chuyển sang `payment`.
2. Ticket `cancellation_refund` bị chuyển sang `login`.

Nhưng chi phí nghiệp vụ có thể khác nhau. Cần hỏi **nhãn nào phải cảnh báo khẩn** và thiết kế loss theo cặp true/predicted. Nếu nhãn hủy/hoàn cần xử lý theo SLA riêng, **recall của `cancellation_refund`** có thể quan trọng hơn accuracy chung.

**Đừng tối ưu một metric sau khi nhìn holdout** rồi tuyên bố đó là mục tiêu đã xác định trước. Primary metric và các guardrails nên được chốt ở giai đoạn design.

### 10.4. Chọn ngưỡng abstain bằng validation, không theo một xác suất duy nhất

Một thủ tục phù hợp khi có đủ validation:

1. Trên các validation folds chỉ thuộc development, thử một tập ngưỡng đã định trước, ví dụ `0,40; 0,55; 0,70; 0,85`.
2. Ở từng ngưỡng, tính **coverage, selective accuracy, macro recall/F1 trên toàn bộ eligible** và số ticket cần review.
3. Gắn cost theo **sai định tuyến vs review thủ công**; nếu không có cost, báo **risk–coverage curve**.
4. Chọn ngưỡng trước khi mở holdout, kèm giới hạn số ticket review mà đội chịu được.
5. Khóa ngưỡng và chấm một lần trên holdout, theo các cohort đủ nhãn.

Không chọn ngưỡng chỉ để đạt selective accuracy 100% ở 2 ticket dễ. Và **max softmax/logistic probability không phải xác suất “lý do khách đúng 90%”** nếu model chưa calibrated và có distribution shift.

### 10.5. Khoảng tin cậy, cỡ mẫu và phân bố theo thời gian

Tám câu holdout quá ít để xác định độ chính xác thật. Nếu 5/8 đúng, việc thêm một câu đúng/sai làm accuracy đổi **12,5 điểm phần trăm**. Khoảng tin cậy của một tỷ lệ từ mẫu nhỏ rất rộng; ngoài ra các câu của cùng khách/chiến dịch có thể phụ thuộc.

Khi mở rộng:

- Đánh giá đủ **n mỗi lớp**, không chỉ n tổng;
- Có **holdout theo thời gian**, phân tầng theo channel/thiết bị/vùng/ngôn ngữ;
- Nếu có nhiều tin cùng khách, kiểm **group leakage**, phân cụm khi cần;
- Dùng bootstrap/group/block bootstrap hay khoảng tin cậy thích hợp với phương thức lấy mẫu;
- Báo thay đổi taxonomy/model giữa các kỳ; không so F1 xuyên phiên bản nhãn nếu không re-label hoặc có ánh xạ hợp lệ.

Không thể từ F1 minh họa của bộ quy tắc suy kết luận về chất lượng classifier trong thực tế.

## 11. Các nguồn leakage và lệch mẫu đặc biệt quan trọng với văn bản

### 11.1. Vocabulary/IDF fit ngoài fold

Sai lầm phổ biến:

```python
# ANTI-PATTERN: KHÔNG CHẠY TRONG ĐÁNH GIÁ ĐÚNG.
#
# vectorizer = TfidfVectorizer(analyzer="char", ...)
# all_features = vectorizer.fit_transform(
#     pd.concat([train["text_norm"], test["text_norm"]])
# )
# rồi mới fit/test classifier.
```

Dù TF-IDF không cần nhãn, **IDF và vocabulary phản ánh corpus test**. Trong cross-validation, nếu fit TF-IDF trên cả 24 train trước `TimeSeriesSplit`, các validation folds cũng đã ảnh hưởng IDF. **Đúng** là để `TfidfVectorizer` bên trong `Pipeline` và truyền cả pipeline cho CV.

### 11.2. Chọn từ khóa/stopwords theo holdout cũng là chọn mô hình

Nếu đội xem S030 là sai, thêm rule “không muốn hủy” rồi báo lại tỷ lệ đúng trên **chính S025–S032** như điểm của một rule chưa thấy dữ liệu, đó là **tuning trên test**. Quy tắc cũng là mô hình theo nghĩa có hyperparameters và decisions:

- Thứ tự ưu tiên của regex;
- Tập keyword;
- Blacklist/whitelist;
- Quy tắc phủ định;
- Giá trị abstain threshold;
- Phạm vi category.

Tất cả cần được thiết kế và điều chỉnh trên **train/validation**; dùng một holdout mới hoặc quy trình đánh giá được khóa để ước lượng ngoài mẫu.

### 11.3. Cùng khách, cùng template hoặc cùng ticket ở cả hai tập

Các email tự động có thể giống nhau 99%, chỉ thay một mã đơn. Nếu một template ở train và bản sao ở test, classifier có thể “nhận diện template” rất tốt mà **không tổng quát** sang nhu cầu viết khác. Cần kiểm:

- `ticket_id` duy nhất và cùng một ticket không ở cả hai tập;
- `customer_id` hoặc household/merchant group nếu mục tiêu dự đoán người mới;
- Near-duplicate templates, forwarded messages, bot-generated messages;
- Thời gian xuất hiện template và thay đổi sản phẩm;
- Chỉ sử dụng nội dung có sẵn tại **forecast origin**.

Không “dedup” bằng cách xóa ngẫu nhiên mọi câu giống nhau mà không hiểu mục tiêu: trong production, các câu hỏi lặp lại cũng là workload thật. Nhưng khi đo **khả năng tổng quát sang diễn đạt mới**, nên có benchmark riêng cho các template chưa thấy.

### 11.4. Nhãn chuẩn không hoàn toàn khách quan

Một nhóm vận hành có thể gán `payment` cho “hoàn tiền” vì cùng nhân sự xử lý; nhóm khác dùng `cancellation_refund`. Nếu không có guideline, mô hình sẽ học **sự thiếu nhất quán của người gán nhãn**.

Kế hoạch QA nhãn:

1. Gán thử trên một mẫu đa dạng; hai annotators độc lập theo hướng dẫn;
2. Lập ma trận bất đồng, review các trường hợp chuyển nhóm;
3. Ghi lý do adjudication và sửa guideline;
4. Khóa `taxonomy_version` trước khi huấn luyện/đánh giá;
5. Theo dõi inter-annotator agreement, ví dụ Cohen's kappa nếu giả định phù hợp; không chỉ báo phần trăm trùng mà bỏ qua base rates;
6. Audit mẫu ngẫu nhiên và mẫu lỗi ở mỗi phiên bản sau triển khai.

**Không** dùng kappa như một “chứng chỉ đúng tuyệt đối”: annotators có thể đồng ý nhưng cùng hiểu sai policy; cần chuyên gia nghiệp vụ adjudicate.

### 11.5. Bias do mẫu lịch sử và label availability

Training set lấy từ ticket đã được nhân viên xử lý có thể **thiếu tin nhắn bị bỏ dở**, câu hỏi từ kênh mới hoặc cuộc trò chuyện chưa chốt. Nếu chỉ gán nhãn cho câu dễ, model sẽ học một tập **không đại diện**. Khi cần ước lượng tỷ lệ chủ đề của tất cả tin nhắn, cần lấy mẫu từ **population eligible ban đầu**, kể cả các câu khó và câu không đủ thông tin; đánh dấu missing label/ambiguity thay vì xóa mà không báo.

Trong đánh giá “dự đoán lúc tin nhắn đến”, annotation có thể hoàn thành sau vài ngày. Khi tái dựng một fold tháng trước, không được dùng nhãn **mãi về sau mới có** để fit ở một thời điểm mà model lịch sử chưa thể biết. Có thể thêm **label maturity lag/embargo** hoặc chỉ training trên nhãn đã hoàn tất trước origin.

## 12. Xử lý tiếng Việt: phủ định, đa nghĩa và văn bản biến thể

### 12.1. Phủ định không thể giải bằng việc xóa stopwords

So ba câu:

| Câu | Ý nghĩa chủ đề dự kiến | Cảnh báo |
|:--|:--|:--|
| “Tôi muốn **hủy** đặt chỗ.” | `cancellation_refund` | “hủy” là ý định chính. |
| “Tôi **không muốn hủy**, chỉ đổi giờ nhận phòng.” | `booking` | Keyword “hủy” xuất hiện trong phủ định. |
| “Sau khi **hủy**, tôi **không nhận được hoàn tiền**.” | `cancellation_refund` | “không” phủ định **nhận được**, không phủ định **yêu cầu hoàn**. |

Một rule kiểu “nếu có từ `không` thì bỏ rule hủy” cũng sai với câu thứ ba. Muốn nâng cấp:

- Pattern **theo cụm/quan hệ phủ định** được review;
- Các priority exceptions có bài kiểm hồi quy;
- Mô hình đã có **ví dụ phủ định đủ đa dạng và cân bằng**;
- Gửi các câu nhiều ý hoặc không chắc chắn vào review;
- Đo riêng **recall và lỗi** trên một benchmark phủ định/đa ý.

Không giả rằng một vài regex có thể phân tích cú pháp/phủ định chuẩn ở mọi câu tiếng Việt.

### 12.2. Không dấu, viết tắt và lỗi gõ

Ví dụ:

```text
“hoan tien chua ve”        → yêu cầu hoàn tiền.
“otp ko den”               → đăng nhập/xác thực.
“dat phong ngay mai”       → đặt chỗ.
“ck roi ma chua nhan”      → có thể nói chuyển khoản,
                              nhưng "ck" còn mơ hồ.
“huy don hay doi gio?”     → câu hỏi đa ý.
```

Rule có dấu ở mục 5 có thể **không match** những câu không dấu. Mô hình character n-gram có thể chịu được biến thể nếu train chứa dạng tương ứng, nhưng **không tự bảo đảm** hiểu viết tắt. Nên có **tập kiểm đặc biệt** và luật normalize/version rõ ràng, không chỉ dựa vào accuracy tổng.

Các cách hỗ trợ:

- Bảng viết tắt **đã được thẩm định** theo ngữ cảnh (tránh map “ck” thành chuyển khoản trong mọi trường hợp);
- Augmentation dạng không dấu chỉ khi giữ nguyên nhãn và nghĩa, gắn provenance;
- Tokenization tiếng Việt phù hợp khi dùng word-based features;
- Character n-grams kết hợp word n-grams, so trên validation;
- Language detection/routing cho câu không phải tiếng Việt;
- Bộ câu thử kiểm ổn định khi thay đổi normalizer.

### 12.3. Giải thích kết quả mô hình không đồng nghĩa giải thích nhu cầu người dùng

Với Linear LogisticRegression trên TF-IDF, có thể xem hệ số n-gram của mỗi lớp để phát hiện tín hiệu. Tuy nhiên:

- Hệ số lớn là **liên hệ có điều kiện trong representation/model**, không phải “từ gây ra vấn đề”;
- Các n-gram tương quan mạnh, có thể đổi trọng số khi train đổi;
- Câu “không muốn hủy” có thể chứa n-gram của lớp hủy dù ý định là booking;
- Bảng top tokens có thể phơi thông tin cá nhân nếu không làm sạch đúng;
- Giải thích post-hoc không thay bằng chứng QA/nhãn chuẩn.

Mẫu code phân tích feature **sau khi đã fit**:

```python
vec = final_model.named_steps["tfidf"]
clf = final_model.named_steps["classifier"]
terms = vec.get_feature_names_out()
weights = clf.coef_

assert weights.shape[0] == len(clf.classes_) == 4
assert weights.shape[1] == len(terms)

for j, label in enumerate(clf.classes_):
    # Xem ví dụ top positive character n-grams, không phải
    # diễn giải nhân quả hoặc bảo đảm giải thích đầy đủ.
    top_idx = np.argsort(weights[j])[-8:][::-1]
    print(label, [(terms[i], round(weights[j, i], 3))
                  for i in top_idx])
```

**Không thực thi trên dữ liệu khách thật ngoài môi trường kiểm soát**; khi làm report, dùng ví dụ giả định/đã redacted và chỉ công bố thông tin được phép.

### 12.4. Drift và taxonomy mới

Sau một đợt cập nhật sản phẩm, khách có thể nói “mã QR”, “giữ chỗ”, “chốt lịch”, “điểm tín dụng”, “trả góp” — những từ ít xuất hiện trước đây. Tỷ lệ `ABSTAIN` hoặc nhầm lớp có thể tăng.

Monitoring cần:

- Tổng inbound tickets và tỷ lệ eligible;
- Coverage/ABSTAIN theo kênh, phiên bản app và thời gian;
- Tỷ lệ sửa nhãn bởi người xử lý;
- Per-class precision/recall trên mẫu kiểm ngẫu nhiên **đã có gold**;
- Nhóm từ mới, trường hợp nhiều ý và phân bố độ dài văn bản;
- Chi phí/độ trễ review, khiếu nại do định tuyến sai;
- Model/rule/taxonomy version, dữ liệu nhãn chín và thời gian khóa report.

Nếu thêm lớp mới, cần **kế hoạch migration taxonomy**: đánh giá lại dữ liệu lịch sử hoặc tách series mới, không trực tiếp so tỷ trọng `payment` cũ với phiên bản đã chia thêm `refund` mà không nói thay đổi định nghĩa.

## 13. Nếu một tin nhắn có nhiều chủ đề thì sao?

### 13.1. Ranh giới của single-label

Một ticket:

> “Tôi không đăng nhập được, đồng thời muốn hoàn tiền cho đặt chỗ hôm qua.”

Có ít nhất **hai yêu cầu độc lập**. Nếu hệ thống chỉ cho một nhãn chính để định tuyến, cần policy:

- Xác định nhãn chính theo hành động khách ưu tiên hoặc SLA nghiệp vụ;
- Gắn `secondary_topics` để nhân viên thấy yêu cầu phụ;
- Hoặc **tách ticket** thành hai tác vụ nếu quy trình cho phép.

Đặt nhãn `login` hay `cancellation_refund` mà không có nguyên tắc sẽ làm annotation không nhất quán. Với mục tiêu **thống kê nội dung** thay vì chỉ định tuyến, **multi-label** có thể hợp lý hơn single-label.

### 13.2. Multi-label là bài toán khác

Đầu ra đa nhãn theo thứ tự `[payment,booking,cancellation_refund,login]`:

```text
Tin: "Hủy chỗ và xin hoàn tiền"
Gold multi-label: [0,1,1,0] nếu chính sách coi
                  vấn đề đặt chỗ là yêu cầu độc lập.

Hoặc [0,0,1,0] nếu chính sách gộp hủy/hoàn
                 thành một nhãn và chỉ xét primary request.
```

Không có đáp án “đúng duy nhất” trước khi khóa **nguyên tắc multi-label**. Nếu triển khai multi-label:

- Nhãn gold là **một tập** chứ không phải một lớp;
- Mô hình có thể dùng `OneVsRestClassifier` hoặc mô hình multi-label khác, mỗi nhãn có decision threshold;
- Đánh giá thêm **subset accuracy**, **micro/macro F1**, **per-label precision/recall** và số nhãn/ticket;
- False positive của một nhãn không nhất thiết làm mất true positives của nhãn khác;
- Abstain ở mức **ticket** và abstain ở mức **nhãn** cần phân biệt.

**Không** lấy confusion matrix 4×4 multiclass của bài chính để đánh giá đầu ra nhiều nhãn rồi gọi là cùng metric.

### 13.3. Khi một “chủ đề” khác “ý định”

“Thanh toán” là **chủ đề**. Nhưng những ý định như “hỏi cách thanh toán”, “báo lỗi thanh toán”, “yêu cầu hóa đơn”, “tranh chấp giao dịch” có thể cần **luồng xử lý khác nhau**. Có thể xây phân loại hai tầng:

```text
Topic = payment
  ├── intent: payment_failed
  ├── intent: invoice_request
  └── intent: duplicate_charge

Topic = cancellation_refund
  ├── intent: request_cancel
  ├── intent: refund_status
  └── intent: cancellation_fee
```

Tầng hai phải có nhãn/qui tắc riêng, cỡ mẫu đủ và evaluation rõ. Không giả mọi mô hình topic đều giải quyết bài toán **action routing** chi tiết; đôi khi class chính quá rộng.

## 14. R cơ bản: áp quy tắc trên tám ticket holdout và tính metric

Đoạn này **tự chứa** đúng tám câu holdout của mục 4, không cần đọc file ngoài. Dùng **base R** và chính sách rule đã nêu. Mục đích là đối chiếu số học và cách tính coverage/macro F1 bằng một công cụ khác, không đánh giá thêm mô hình R có nhãn.

### 14.1. Chuẩn hóa và phân loại

```r
# Đầu vào giả định đã ở Unicode NFC/UTF-8.
# Base R tolower phụ thuộc locale đối với một số ký tự;
# dùng pipeline Unicode normalization chuyên dụng trong
# hệ thống thực và khóa version/locale.
id <- sprintf("S%03d",25:32)
gold <- c(
  "payment","booking","cancellation_refund","login",
  "payment","booking","cancellation_refund","login"
)
texts <- c(
  "Thanh toán bằng thẻ báo lỗi.",
  "Tôi cần xác nhận ngày đặt chỗ.",
  "Đã hủy phòng, xin hoàn tiền.",
  "OTP không tới, tôi không đăng nhập được.",
  "Khoản tiền chuyển khoản chưa hiện trên ứng dụng.",
  "Cập nhật thời gian nhận phòng, không muốn hủy.",
  "Đã trả chỗ, bao giờ được nhận lại khoản đã cọc?",
  "Không mở được ứng dụng sau khi đổi máy."
)

normalize <- function(x) {
  x <- tolower(enc2utf8(x))
  trimws(gsub("[[:space:]]+"," ",x,perl=TRUE))
}

patterns <- c(
  cancellation_refund =
    "hủy|hoàn\\s+tiền|phí\\s+hủy|hoàn\\s+trả|hoàn\\s+cọc",
  payment =
    "thanh\\s+toán|chuyển\\s+khoản|hóa\\s+đơn|ví\\s+điện\\s+tử|thẻ\\s+ngân\\s+hàng",
  booking =
    "đặt\\s+chỗ|xác\\s+nhận|lịch\\s+đặt|nhận\\s+phòng|chỗ\\s+còn\\s+trống|đổi\\s+ngày",
  login =
    "đăng\\s+nhập|otp|mật\\s+khẩu|tài\\s+khoản|xác\\s+thực|xác\\s+minh"
)

classify_one <- function(x) {
  s <- normalize(x)
  if (!nzchar(s)) return("ABSTAIN")
  for (label in names(patterns)) {
    if (grepl(patterns[[label]],s,perl=TRUE))
      return(label)
  }
  "ABSTAIN"
}

prediction <- vapply(texts,classify_one,character(1))
expected <- c(
  "payment","booking","cancellation_refund","login",
  "payment","cancellation_refund","ABSTAIN","ABSTAIN"
)
stopifnot(
  length(id)==8,
  identical(unname(prediction),expected)
)
print(data.frame(id,gold,prediction))
```

### 14.2. Coverage, confusion matrix và macro F1

```r
labels <- c(
  "payment","booking","cancellation_refund","login"
)
coverage <- mean(prediction!="ABSTAIN")
covered <- prediction!="ABSTAIN"
selective_acc <- mean(prediction[covered]==gold[covered])
overall_acc <- mean(prediction==gold)

stopifnot(
  abs(coverage-6/8)<1e-12,
  abs(selective_acc-5/6)<1e-12,
  abs(overall_acc-5/8)<1e-12
)

cm <- table(
  factor(gold,levels=labels),
  factor(prediction,levels=c(labels,"ABSTAIN"))
)
stopifnot(
  all(dim(cm)==c(4,5)),
  sum(cm)==8,
  cm["booking","cancellation_refund"]==1,
  cm["login","ABSTAIN"]==1
)
print(cm)

per_label <- do.call(rbind,lapply(labels,function(label) {
  tp <- sum(gold==label & prediction==label)
  fp <- sum(gold!=label & prediction==label)
  fn <- sum(gold==label & prediction!=label)
  p <- if(tp+fp>0) tp/(tp+fp) else 0
  r <- if(tp+fn>0) tp/(tp+fn) else 0
  f1 <- if(p+r>0) 2*p*r/(p+r) else 0
  c(tp=tp,fp=fp,fn=fn,precision=p,recall=r,f1=f1)
}))
rownames(per_label) <- labels

stopifnot(
  abs(mean(per_label[,"precision"])-0.875)<1e-12,
  abs(mean(per_label[,"recall"])-0.625)<1e-12,
  abs(mean(per_label[,"f1"])-17/24)<1e-12
)
print(round(per_label,4))
cat("Macro F1:",mean(per_label[,"f1"]),"\n")
```

**Giới hạn:** `tolower` trên Unicode tiếng Việt phụ thuộc locale/runtime, không thực hiện toàn bộ NFC normalization. Nếu dữ liệu thực chứa dấu tổ hợp khác nhau, nên dùng thư viện chuyên dụng (chẳng hạn `stringi::stri_trans_nfc` khi được phép cài) và kiểm tương đương với Python trước khi so số liệu. Đừng kết luận code hai ngôn ngữ tương đương chỉ vì cả hai có cùng tên regex.

## 15. SQL/PostgreSQL: định tuyến bằng CASE và kiểm số đã chấm

Các hệ thống vận hành thường muốn tạo **baseline rules trong warehouse** để so với nhãn do người xác nhận và làm báo cáo. Query sau dùng PostgreSQL và tám dòng giả định; chỉ mô phỏng các cụm từ khóa để đối chiếu bảng mục 6.

### 15.1. CASE ưu tiên hủy/hoàn trước thanh toán, đặt chỗ, đăng nhập

```sql
-- PostgreSQL. Ví dụ giả định; không dùng dữ liệu cá nhân.
-- Dùng regex ~* không phân biệt hoa/thường, nhưng
-- KHÔNG thay thế Python unicodedata.normalize('NFC').
WITH tickets(ticket_id,gold_topic,message_text) AS (
    VALUES
      ('S025','payment',
       'Thanh toán bằng thẻ báo lỗi.'),
      ('S026','booking',
       'Tôi cần xác nhận ngày đặt chỗ.'),
      ('S027','cancellation_refund',
       'Đã hủy phòng, xin hoàn tiền.'),
      ('S028','login',
       'OTP không tới, tôi không đăng nhập được.'),
      ('S029','payment',
       'Khoản tiền chuyển khoản chưa hiện trên ứng dụng.'),
      ('S030','booking',
       'Cập nhật thời gian nhận phòng, không muốn hủy.'),
      ('S031','cancellation_refund',
       'Đã trả chỗ, bao giờ được nhận lại khoản đã cọc?'),
      ('S032','login',
       'Không mở được ứng dụng sau khi đổi máy.')
),
classified AS (
    SELECT
        ticket_id,gold_topic,message_text,
        CASE
          WHEN message_text ~*
               '(hủy|hoàn[[:space:]]+tiền|phí[[:space:]]+hủy|hoàn[[:space:]]+trả|hoàn[[:space:]]+cọc)'
            THEN 'cancellation_refund'
          WHEN message_text ~*
               '(thanh[[:space:]]+toán|chuyển[[:space:]]+khoản|hóa[[:space:]]+đơn|ví[[:space:]]+điện[[:space:]]+tử|thẻ[[:space:]]+ngân[[:space:]]+hàng)'
            THEN 'payment'
          WHEN message_text ~*
               '(đặt[[:space:]]+chỗ|xác[[:space:]]+nhận|lịch[[:space:]]+đặt|nhận[[:space:]]+phòng|chỗ[[:space:]]+còn[[:space:]]+trống|đổi[[:space:]]+ngày)'
            THEN 'booking'
          WHEN message_text ~*
               '(đăng[[:space:]]+nhập|otp|mật[[:space:]]+khẩu|tài[[:space:]]+khoản|xác[[:space:]]+thực|xác[[:space:]]+minh)'
            THEN 'login'
          ELSE 'ABSTAIN'
        END AS predicted_topic
    FROM tickets
)
SELECT
    COUNT(*) AS n_total,
    COUNT(*) FILTER (
        WHERE predicted_topic<>'ABSTAIN'
    ) AS n_covered,
    COUNT(*) FILTER (
        WHERE predicted_topic=gold_topic
    ) AS n_correct,
    COUNT(*) FILTER (
        WHERE predicted_topic<>'ABSTAIN'
          AND predicted_topic<>gold_topic
    ) AS n_wrong_covered,
    ROUND(
        AVG((predicted_topic<>'ABSTAIN')::int)::numeric,
        4
    ) AS coverage,
    ROUND(
        COUNT(*) FILTER (
            WHERE predicted_topic=gold_topic
        )::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE predicted_topic<>'ABSTAIN'
            ),0
        ),4
    ) AS selective_accuracy,
    ROUND(
        AVG((predicted_topic=gold_topic)::int)::numeric,
        4
    ) AS overall_accuracy
FROM classified;
```

**Kết quả kỳ vọng theo giả định encoding/regex trên PostgreSQL hỗ trợ tiếng Việt như được nhập:**

```text
n_total           = 8
n_covered         = 6
n_correct         = 5
n_wrong_covered   = 1
coverage          = 0.7500
selective_accuracy= 0.8333
overall_accuracy  = 0.6250
```

**Không dùng kết quả SQL nếu collation/Unicode của nguồn làm keyword không match như ví dụ.** Cần áp/kiểm normalization pipeline nhất quán và chạy test parity giữa Python/R/SQL trong môi trường thật. Khi câu có PII, truy vấn dashboard chỉ nên hiển thị aggregates hoặc văn bản đã redacted.

### 15.2. Nên quản lý rules bằng phiên bản

Một bảng quản trị rules có thể có các trường:

```text
rule_id
topic_label
priority
pattern
effective_from
effective_to
language
taxonomy_version
ruleset_version
owner
approved_at
status
```

**Không** nên đưa regex do người dùng nhập vào câu SQL được nối chuỗi không kiểm soát. Với rules có thay đổi, cần kiểm syntax, conflict/precedence, timeout/hiệu năng regex, kiểm security và bộ hồi quy câu mẫu; lưu version tại từng prediction để khi gán nhãn thay đổi vẫn truy vết được quyết định lịch sử.

### 15.3. Bảng fact và báo cáo vận hành

Một bảng `topic_classification_events` hữu ích:

| Trường | Ý nghĩa |
|:--|:--|
| `ticket_id` | Entity chính, liên kết có kiểm quyền. |
| `message_at` / `prediction_at` | Thời điểm văn bản đến và tạo dự đoán. |
| `predicted_topic` | Một trong bốn nhãn hoặc ABSTAIN. |
| `classifier_type` | `rule` / `supervised` / `hybrid`. |
| `classifier_version` | Phiên bản artifact và policy. |
| `confidence_or_rule_id` | Score có định nghĩa hoặc rule match. |
| `human_final_topic` | Nhãn sau review, chỉ dùng khi đã matured. |
| `taxonomy_version` | Danh mục chủ đề có hiệu lực. |
| `is_reviewed` | Được người xác nhận hay chưa. |
| `data_quality_state` | FINAL/PROVISIONAL/DATA_ISSUE. |

Khi đo **per-class recall/precision**, chỉ sử dụng mẫu có **human gold đáng tin**. Nếu review chỉ các ticket bị model cho điểm thấp, số liệu review sample sẽ có **selection bias**; có thể cần một mẫu audit ngẫu nhiên trong cả nhóm tự gán để ước lượng hiệu suất tổng thể.

## 16. Khi nào dùng rule, mô hình có nhãn, hay hybrid?

### 16.1. Ma trận lựa chọn

| Điều kiện | Rule-based | Supervised ML | Hybrid |
|:--|:--|:--|:--|
| Nhãn rất ít, chính sách cứng, cần giải thích | **Phù hợp** | Có thể không cần | Khi cần mở rộng |
| Ít dữ liệu gán nhãn, keyword rõ | **Phù hợp làm baseline** | Dễ overfit | Rules + review thu thập nhãn |
| Nhiều cách diễn đạt, typo/không dấu | Bảo trì khó | **Có thể tốt hơn nếu dữ liệu đa dạng** | **Phù hợp** |
| Có trường hợp ưu tiên pháp lý/chính sách | Rule được kiểm toán | Chỉ khi guardrails rõ | Rules override có kiểm |
| Muốn theo dõi category mới | ABSTAIN/rules gap | Confidence/drift/OOD monitoring | Review + cập nhật taxonomy |
| Sai định tuyến rất đắt | Rule abstain tích cực | Threshold + calibration | **Human-in-the-loop** |
| Chi phí hạ tầng rất hạn chế | Thường dễ triển khai | Linear TF-IDF vẫn khá nhẹ | Tùy phân tầng |

**Một phương pháp chỉ được chọn sau khi so bằng số liệu đánh giá thực tế phù hợp mục tiêu**, không chỉ dựa vào trực giác “AI hiện đại hơn regex” hoặc “regex giải thích được nên chắc đúng hơn”.

### 16.2. Thiết kế thử nghiệm cải tiến

Giả sử một hệ thống đang định tuyến theo rules. Đội muốn thử thêm mô hình ML:

1. Xây **gold evaluation set** từ mẫu tin nhắn đủ đại diện, có adjudication, loại PII cần thiết;
2. Chốt primary metric (ví dụ giảm sai định tuyến ở coverage tối thiểu 80%) và guardrails cho từng lớp;
3. Chạy **shadow evaluation**: ML dự báo nhưng chưa thay quyết định thực;
4. Chọn threshold/chiến lược hybrid trên validation, giữ holdout tương lai;
5. Đối chiếu **review cost**, per-class recall, fairness theo kênh, drift và logging;
6. Nếu chuyển định tuyến thực, có thể cần controlled rollout/A-B hoặc thiết kế nhân quả phù hợp để đo tác động lên **thời gian giải quyết/SLA**, vì accuracy của model không tự chứng minh hiệu quả vận hành.

Trong mọi trường hợp, phản hồi của nhân viên sửa nhãn nên được **ghi là feedback**; đừng coi mọi hành động không sửa là bằng chứng nhãn máy đúng.

### 16.3. Dashboard tối thiểu

```text
Thời gian: kỳ tuần theo Asia/Ho_Chi_Minh
Mẫu: n ticket đủ điều kiện, kênh, taxonomy version

Inbound tickets                 : n
Auto-classified                 : n và coverage %
ABSTAIN / manual review         : n và %
Reviewed with gold              : n, sampling design
Correct among auto-classified  : selective accuracy
Correct over all eligible      : end-to-end accuracy
Per-class precision/recall/F1  : n và support
Misrouting types               : confusion matrix
Latency / manual review burden : theo queue/capacity
Drift                          : unseen terms, text length,
                                 category shares, missing text
Quality                        : FINAL vs PROVISIONAL vs DATA_ISSUE
Version                        : model/ruleset/taxonomy
```

Dashboard không có **mẫu số, kỳ và cách chọn gold sample** dễ khiến người xem hiểu sai. Ví dụ accuracy 95% trên **những ticket dễ đã được auto-selected** không có cùng ý nghĩa với accuracy 95% trên **toàn bộ tin nhắn inbound**.

## 17. Bài tập độc lập: bộ quy tắc định tuyến 12 tin nhắn

**Bài tập mới, không gộp với 32 ticket S001–S032.** Một đội hỗ trợ khác có 12 tin nhắn `Q01–Q12`, tạo ngày **01–12/12/2026** theo `Asia/Ho_Chi_Minh`. Tại snapshot **15/12/2026 00:00+07**, giả định các nhãn đã được chuyên viên xác nhận và không có dòng thiếu.

### 17.1. Hợp đồng và dữ liệu bài tập

- **Mục tiêu:** gán **một chủ đề chính** để định tuyến: `payment`, `booking`, `cancellation_refund`, `login`.
- **Ground truth:** cột nhãn bên dưới do chuyên viên giả định adjudicate; **không học từ rules**.
- **Engine:** chính xác thứ tự và keyword patterns ở mục 5: hủy/hoàn → thanh toán → đặt chỗ → đăng nhập; nếu không match → `ABSTAIN`.
- **Chuẩn hóa:** lowercase/Unicode NFC/khoảng trắng như Python ở mục 7.
- **Không xử lý phủ định semantic**; regex gặp “hủy” trong “không hủy” vẫn match `cancellation_refund`.
- **Không thêm/bớt keyword** trong lúc làm bài; đây là một benchmark cố định, các sửa rule tương lai cần đánh giá trên mẫu khác.
- **Đơn vị quan sát:** một dòng/tin nhắn; không phải 12 khách hàng duy nhất trong hệ thống thật (bộ giả định không có customer identity).

| ID | Ngày | Nhãn chuẩn | Tin nhắn giả định |
|:--|--:|:--|:--|
| Q01 | 01/12 | `payment` | Thanh toán qua thẻ không thành công. |
| Q02 | 02/12 | `booking` | Cần đặt chỗ hai đêm. |
| Q03 | 03/12 | `cancellation_refund` | Hủy đơn và xin hoàn tiền. |
| Q04 | 04/12 | `login` | Quên mật khẩu. |
| Q05 | 05/12 | `payment` | Hóa đơn thanh toán bị thiếu. |
| Q06 | 06/12 | `booking` | Thay đổi giờ nhận phòng, không hủy đặt chỗ. |
| Q07 | 07/12 | `cancellation_refund` | Muốn nhận lại khoản đặt cọc sau khi trả phòng. |
| Q08 | 08/12 | `login` | Không vào được ứng dụng trên máy mới. |
| Q09 | 09/12 | `payment` | Chuyển khoản nhưng còn báo chưa trả. |
| Q10 | 10/12 | `booking` | Xác nhận lịch đặt cho ngày mai. |
| Q11 | 11/12 | `cancellation_refund` | Phí hủy lịch đặt tính thế nào? |
| Q12 | 12/12 | `login` | Mã OTP gửi về chậm. |

Trong `Q08`, chuyên viên đã xác nhận **nhu cầu thực là hỗ trợ truy cập tài khoản** dựa trên ngữ cảnh xử lý. Chỉ nhìn một câu “không vào được ứng dụng”, một rule engine chưa được phép tự suy ra login; trả `ABSTAIN` có thể là quyết định thận trọng.

### 17.2. Câu hỏi để học viên tự giải

1. Nêu **grain**, đơn vị thời gian, số tin nhắn và support của mỗi nhãn chuẩn. Vì sao không được cộng các câu Q với S ở ví dụ trước?
2. Áp bộ quy tắc theo đúng thứ tự cho **Q01–Q12**; ghi dự đoán và token/pattern quyết định. Câu nào dự đoán **sai**, câu nào **ABSTAIN**?
3. Lập confusion matrix **4 hàng gold × 5 cột output**; báo tổng hàng/cột.
4. Tính **coverage, abstain rate, selective accuracy, selective error rate và end-to-end exact-match accuracy**. Giải thích sự khác biệt về mẫu số.
5. Tính **TP, FP, FN** của từng nhãn; precision, recall và F1 theo từng lớp.
6. Tính **macro precision, macro recall và macro F1**. Có được lấy F1 của hai macro averages để thay macro F1 không?
7. Bộ quy tắc có 2 câu abstain. Nếu **mỗi lần human review tốn 1 đơn vị chi phí** và **mỗi lần misrouting tự động tốn 5 đơn vị**, tính tổng loss của engine theo giả định này. Đây có phải chi phí thực tế đo được không?
8. Nếu thay vì review, bộ phận ép mọi câu abstain sang `booking` thì tổng misrouting và loss theo đúng chính sách cost trên là bao nhiêu?
9. Nếu người kiểm tra gán **đúng nhãn cho cả hai abstain**, tỷ lệ nhãn cuối cùng đúng trên 12 câu là bao nhiêu? Tại sao đó **không còn** là accuracy của hệ thống phân loại tự động?
10. Q06 có hai cụm “nhận phòng” và “không hủy”. Chỉ thêm một quy tắc “có `không` thì không phải hủy” có an toàn cho mọi câu không? Nêu phản ví dụ.
11. Một analyst nhìn Q07 rồi thêm từ “đặt cọc” vào rule hủy/hoàn, chấm lại **chính Q01–Q12** và tuyên bố tổng quát hóa tốt hơn. Rủi ro đánh giá nào xuất hiện và nên thiết kế lần đánh giá tiếp theo ra sao?
12. Viết kết luận **4–6 câu** cho quản lý: lượng tự động hóa, nguồn lỗi, rủi ro chọn metric và đề xuất bước tiếp theo.

**Người học cần tự điền bảng quyết định và tính nhầm lẫn trước khi xem đáp án bên dưới.** Nhãn Q07/Q08 được xác nhận bởi con người nhưng không nhất thiết đủ từ khóa. Đếm abstain **riêng**, không lặng lẽ xóa khi tính recall theo nhãn.

## 18. Đáp án bài tập: đối chiếu từ từng dòng đến macro F1

### 18.1. Grain và dự đoán từng câu

**Câu 1.** Đơn vị là **một tin nhắn/ticket** theo một ngày lịch địa phương; có **12 tin nhắn**, mỗi nhãn `payment`, `booking`, `cancellation_refund`, `login` có **3 gold tickets**. Đây là tập giả định **khác** bộ S001–S032, không cộng n hoặc tạo tỷ lệ gộp trừ khi có một thiết kế mẫu mới và lý do nghiệp vụ rõ ràng.

**Câu 2.** Với đúng rule ở mục 5:

| ID | Gold | Rule output | Nhận xét |
|:--|:--|:--|:--|
| Q01 | `payment` | `payment` | Khớp “thanh toán”. |
| Q02 | `booking` | `booking` | Khớp “đặt chỗ”. |
| Q03 | `cancellation_refund` | `cancellation_refund` | Khớp “hủy”, “hoàn tiền”. |
| Q04 | `login` | `login` | Khớp “mật khẩu”. |
| Q05 | `payment` | `payment` | Khớp “hóa đơn”, “thanh toán”. |
| **Q06** | **`booking`** | **`cancellation_refund`** | **Sai** vì “không hủy” vẫn khớp rule “hủy”. |
| **Q07** | **`cancellation_refund`** | **`ABSTAIN`** | Diễn đạt “nhận lại khoản đặt cọc”, không có regex tương ứng. |
| **Q08** | **`login`** | **`ABSTAIN`** | Lỗi mở ứng dụng không có keyword đăng nhập/tài khoản. |
| Q09 | `payment` | `payment` | Khớp “chuyển khoản”. |
| Q10 | `booking` | `booking` | Khớp “xác nhận” / “lịch đặt”. |
| Q11 | `cancellation_refund` | `cancellation_refund` | Khớp “phí hủy”, ưu tiên trên “lịch đặt”. |
| Q12 | `login` | `login` | Khớp “OTP”. |

**Một dự đoán sai là Q06, hai câu abstain là Q07 và Q08.** Những câu còn lại đều được rule gán đúng theo bộ nhãn giả định.

### 18.2. Confusion matrix và các tỷ lệ tự động hóa

**Câu 3.** Confusion matrix:

| Gold \\ Predicted | `payment` | `booking` | `cancellation_refund` | `login` | `ABSTAIN` | Tổng |
|:--|--:|--:|--:|--:|--:|--:|
| `payment` | **3** | 0 | 0 | 0 | 0 | **3** |
| `booking` | 0 | **2** | **1** | 0 | 0 | **3** |
| `cancellation_refund` | 0 | 0 | **2** | 0 | **1** | **3** |
| `login` | 0 | 0 | 0 | **2** | **1** | **3** |
| **Tổng** | **3** | **2** | **3** | **2** | **2** | **12** |

**Câu 4.**

```text
Total eligible = 12.
Assigned a topic = 10.
ABSTAIN = 2.
Correct assigned = 9.
Wrong assigned = 1.

Coverage:
  10/12 = 5/6 ≈ 83,33%.

Abstain rate:
  2/12 = 1/6 ≈ 16,67%.

Selective accuracy:
  9/10 = 90%.

Selective error rate:
  1/10 = 10%.

End-to-end exact-match accuracy
  (ABSTAIN counted as not auto-completed):
  9/12 = 3/4 = 75%.
```

**Không gọi 90% là overall accuracy.** 90% chỉ đo độ đúng **trong 10 câu được gán**; hai câu abstain vẫn thuộc inbound workload.

### 18.3. Từng lớp và macro averages

**Câu 5.**

| Nhãn | TP | FP | FN | Precision | Recall | F1 |
|:--|--:|--:|--:|--:|--:|--:|
| `payment` | 3 | 0 | 0 | **1,0000** | **1,0000** | **1,0000** |
| `booking` | 2 | 0 | 1 | **1,0000** | **0,6667** | **0,8000** |
| `cancellation_refund` | 2 | 1 | 1 | **0,6667** | **0,6667** | **0,6667** |
| `login` | 2 | 0 | 1 | **1,0000** | **0,6667** | **0,8000** |

**Câu 6.** Macro precision:

\[
\frac{1+1+\frac23+1}{4}
=\frac{11}{12}
\approx\boxed{0,9167}.
\]

Macro recall:

\[
\frac{1+\frac23+\frac23+\frac23}{4}
=\frac34
=\boxed{0,7500}.
\]

Macro F1:

\[
\frac{1+\frac45+\frac23+\frac45}{4}
=\frac{49}{60}
\approx\boxed{0,8167}.
\]

**Không lấy F1 từ macro P=0,9167 và macro R=0,75 để thay bằng 0,8167.** Macro-F1 là trung bình **F1 từng nhãn**, chính là `49/60` trong bài này. Kết quả này cũng khác accuracy 0,75.

### 18.4. Chi phí review và misrouting theo giả định

**Câu 7.** Nếu review mỗi abstain tốn **1 đơn vị** và sai định tuyến tự động tốn **5 đơn vị**:

```text
Review:       2 × 1 = 2 units.
Misrouting:   1 × 5 = 5 units.
Total        = 2 + 5 = 7 units.
Mean per inbound = 7 / 12 ≈ 0,5833 units/ticket.
```

Đơn vị ở đây là **chi phí quy ước trong đề**, không phải VND hay thời gian thật; chưa tính chi phí vận hành hệ thống, tỷ lệ human review đúng/sai, SLA hoặc chi phí khách phải chờ.

**Câu 8.** Nếu **ép cả hai ABSTAIN sang `booking`**:

- Q07 gold `cancellation_refund` → booking: sai.
- Q08 gold `login` → booking: sai.
- Q06 vẫn booking gold → refund predicted: sai.

Tổng **3 misroutes × 5 = 15 cost units**, không có review cost. Theo hàm chi phí **giả định** và chỉ trong mẫu này, **7 < 15** nên review cả hai câu abstain tốt hơn ép sang booking.

**Câu 9.** Nếu human reviewer xử lý **chính xác** Q07 và Q08:

```text
Auto correct = 9.
Human-reviewed correct = 2.
Still wrong auto assignment = 1 (Q06).

Final routed labels correct = 11/12 ≈ 91,67%.
```

Đây là **độ đúng của quy trình rule + người kiểm**, với giả định reviewer đúng 100%. **Không** gọi 11/12 là accuracy **của bộ quy tắc tự động** (vốn là 9/12 theo end-to-end auto, hoặc 9/10 theo selective). Một hệ thống thực phải đo human review error và thời gian chờ.

### 18.5. Phủ định và rủi ro tune trên holdout

**Câu 10.** Quy tắc “có `không` thì không phải hủy” **không an toàn**. Phản ví dụ:

> “Tôi đã hủy rồi nhưng **không nhận được hoàn tiền**.”

Câu có “không” nhưng ý định chính vẫn là **hủy/hoàn**. Phủ định ở đây tác động đến **nhận tiền**, không phủ định **việc hủy**. Cần xử lý phạm vi phủ định theo cấu trúc câu hoặc chuyển review nếu không chắc.

**Câu 11.** Khi thấy Q07 rồi thêm “đặt cọc” vào rules, bộ Q01–Q12 đã bị **dùng làm dữ liệu phát triển quy tắc**. Đánh giá lại trên cùng mẫu sẽ lạc quan (test contamination). Đúng hơn:

1. Ghi Q07 là một **lỗi đã quan sát** và chuyển vào development/regression tests;
2. Chọn sửa từ khóa sau khi kiểm thêm các ví dụ “đặt cọc” thuộc **booking** và **payment** để tránh false positives;
3. Gắn `ruleset_version` mới, đánh giá trên validation đủ đa dạng;
4. Giữ một **holdout tương lai mới, độc lập** để ước lượng hiệu suất cuối;
5. Báo cả coverage, per-class recall, misroutes và review burden.

### 18.6. Kết luận mẫu cho trưởng nhóm

**Câu 12.**

> “Trên 12 tin nhắn giả định, bộ quy tắc tự định tuyến **10/12 (83,33%)**, đúng **9/10** trong phần tự gán, nhưng chỉ hoàn thành đúng **9/12 (75%)** trên toàn bộ inbound nếu tính hai câu abstain là chưa tự động giải quyết. Có **một lỗi do phủ định** (‘không hủy’) và **hai câu không đủ keyword** phải xem thủ công. Macro-F1 của bốn nhãn khoảng **0,8167**, không thể dùng accuracy chọn lọc 90% để bỏ qua khối lượng review. Theo chi phí minh họa, review hai câu tốn tổng **7 đơn vị** kể cả misrouting còn lại, thấp hơn ép cả hai sang booking (**15 đơn vị**), nhưng các chi phí này chưa được đo ngoài thực tế. Nên chuẩn hóa guideline đa ý/phủ định, lấy thêm mẫu nhiều kênh và kiểm một ruleset hoặc mô hình có nhãn trên holdout tương lai chưa dùng để sửa hệ thống.”

### 18.7. Python tự kiểm bài tập độc lập, không phụ thuộc bộ S

```python
# Đây là code cho Q01–Q12, KHÔNG nối data S001–S032.
from math import isclose
import re
import unicodedata
from collections import Counter

cases = [
    ("payment", "Thanh toán qua thẻ không thành công."),
    ("booking", "Cần đặt chỗ hai đêm."),
    ("cancellation_refund", "Hủy đơn và xin hoàn tiền."),
    ("login", "Quên mật khẩu."),
    ("payment", "Hóa đơn thanh toán bị thiếu."),
    ("booking", "Thay đổi giờ nhận phòng, không hủy đặt chỗ."),
    ("cancellation_refund",
     "Muốn nhận lại khoản đặt cọc sau khi trả phòng."),
    ("login", "Không vào được ứng dụng trên máy mới."),
    ("payment", "Chuyển khoản nhưng còn báo chưa trả."),
    ("booking", "Xác nhận lịch đặt cho ngày mai."),
    ("cancellation_refund", "Phí hủy lịch đặt tính thế nào?"),
    ("login", "Mã OTP gửi về chậm."),
]
classes = [
    "payment", "booking", "cancellation_refund", "login"
]
abstain = "ABSTAIN"
rules = [
    ("cancellation_refund",
     r"hủy|hoàn\s+tiền|phí\s+hủy|hoàn\s+trả|hoàn\s+cọc"),
    ("payment",
     r"thanh\s+toán|chuyển\s+khoản|hóa\s+đơn|"
     r"ví\s+điện\s+tử|thẻ\s+ngân\s+hàng"),
    ("booking",
     r"đặt\s+chỗ|xác\s+nhận|lịch\s+đặt|"
     r"nhận\s+phòng|chỗ\s+còn\s+trống|đổi\s+ngày"),
    ("login",
     r"đăng\s+nhập|otp|mật\s+khẩu|"
     r"tài\s+khoản|xác\s+thực|xác\s+minh"),
]

def classify(msg):
    normalized = unicodedata.normalize(
        "NFC", msg
    ).casefold()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    for label, pattern in rules:
        if re.search(pattern, normalized):
            return label
    return abstain

truth = [label for label, _ in cases]
prediction = [classify(msg) for _, msg in cases]
expected = [
    "payment","booking","cancellation_refund","login",
    "payment","cancellation_refund","ABSTAIN","ABSTAIN",
    "payment","booking","cancellation_refund","login"
]
assert prediction == expected
assert Counter(truth) == Counter({
    label:3 for label in classes
})

covered = sum(p != abstain for p in prediction)
correct = sum(p == y for p, y in zip(prediction, truth))
wrong_covered = sum(
    p != y and p != abstain
    for p, y in zip(prediction, truth)
)
assert len(cases) == 12
assert covered == 10 and correct == 9
assert wrong_covered == 1
assert isclose(covered/12, 5/6)
assert isclose(correct/covered, 9/10)
assert isclose(correct/12, 3/4)

f1_values = []
per_class = []
for label in classes:
    tp = sum(y==label and p==label
             for y,p in zip(truth,prediction))
    fp = sum(y!=label and p==label
             for y,p in zip(truth,prediction))
    fn = sum(y==label and p!=label
             for y,p in zip(truth,prediction))
    precision = tp/(tp+fp) if tp+fp else 0
    recall = tp/(tp+fn) if tp+fn else 0
    f1 = (
        2*precision*recall/(precision+recall)
        if precision+recall else 0
    )
    f1_values.append(f1)
    per_class.append((label,tp,fp,fn,precision,recall,f1))

assert all(
    isclose(x,y) for x,y in zip(
        f1_values, [1,4/5,2/3,4/5]
    )
)
macro_f1 = sum(f1_values)/len(classes)
assert isclose(macro_f1, 49/60)

cost_with_review = 2*1 + wrong_covered*5
cost_force_booking = 3*5
assert cost_with_review == 7
assert cost_force_booking == 15
assert (correct + 2)/12 == 11/12

print("Rule predictions:", prediction)
print("Coverage:", covered/12)
print("Selective accuracy:", correct/covered)
print("Overall exact match:", correct/12)
print("Per-class:", per_class)
print("Macro F1:", macro_f1)
print("Hypothetical costs:", cost_with_review, cost_force_booking)
```

**Code được cung cấp để người học kiểm các đáp án**, không phải kết quả mô hình thực tế đã chạy. Trong sản phẩm thật cần kiểm đủ độ trưởng thành của nhãn, ngữ cảnh câu phủ định, quyền riêng tư và phân bố dữ liệu trước khi dùng số này để đặt mục tiêu vận hành.

## 19. Checklist trước khi công bố hoặc triển khai hệ thống phân loại chủ đề

### 19.1. Hợp đồng bài toán và bộ nhãn

- [ ] Câu hỏi nghiệp vụ đã rõ: **định tuyến**, thống kê nhu cầu hay khai phá chủ đề mới.
- [ ] Có **một taxonomy version** với định nghĩa từng nhãn, ví dụ đúng/sai và ranh giới giữa các lớp.
- [ ] Đã chọn **single-label primary** hay **multi-label**; không lẫn hai định nghĩa trong metric.
- [ ] Đã quy định **ABSTAIN**, **other/out-of-scope** và **ambiguous** là những trạng thái/nhãn nào.
- [ ] Có chính sách rõ cho câu **nhiều ý**, câu phủ định và “hủy/hoàn” giao với “payment/booking”.
- [ ] Nhãn chuẩn do người xác nhận hoặc nguồn độc lập đáng tin; không lấy prediction máy làm ground truth.
- [ ] Có guideline, audit người gán nhãn, nguồn bất đồng và quy trình adjudication.
- [ ] Lưu `label_at`, `annotation_status` và `taxonomy_version` để phục hồi lại báo cáo lịch sử.

### 19.2. Dữ liệu, ngôn ngữ và quyền riêng tư

- [ ] Một dòng **một ticket/tin nhắn phù hợp prediction origin**, không nhân rows bởi join conversation events.
- [ ] Đã ghi thời điểm văn bản đến, nhãn có sẵn, source ingest, timezone/as-of và cohort đánh giá.
- [ ] Không dùng nội dung tương lai, response của nhân viên sau khi ticket đến, hoặc outcome cuối làm feature.
- [ ] Có **PII policy** trước khi train, export hoặc log text; redaction đã kiểm hiệu quả và nguồn được phép truy cập.
- [ ] Unicode NFC/case/whitespace normalization nhất quán giữa train, test và serving.
- [ ] Kiểm câu **có dấu/không dấu**, viết tắt, typo, emoji, phủ định và đa ngôn ngữ.
- [ ] Không tự xóa “không”, “chưa” hoặc dấu câu quan trọng mà không đánh giá tác động.
- [ ] Có xử lý nội dung trống/quá dài/mã lỗi, không coi missing text là văn bản khách thực.
- [ ] Có tài liệu cách dùng `ticket_id/customer_id`, tránh đem định danh PII hoặc gần duy nhất thành n-grams.

### 19.3. Rule engine

- [ ] Regex có **ruleset version**, thứ tự ưu tiên và owner duyệt.
- [ ] Có bộ kiểm câu **hai hoặc nhiều keyword trái nhau**; không chỉ kiểm câu dễ một keyword.
- [ ] Có regression cases cho phủ định, như “không muốn hủy”, và câu “không nhận được hoàn tiền”.
- [ ] Có policy **ABSTAIN** khi không match hoặc không đủ ngữ cảnh; không bịa một nhãn mặc định không có căn cứ.
- [ ] Không lấy tỷ lệ đúng trên riêng các câu rule đã tự chọn rồi gọi là accuracy toàn bộ.
- [ ] Có kiểm hiệu năng và tính an toàn của pattern/regex do người quản trị thêm.
- [ ] Tránh “đánh giá” trên chính ví dụ đã dùng để sửa keyword, precedence hoặc exception.

### 19.4. Mô hình học từ nhãn

- [ ] `TfidfVectorizer`, feature selection, scaler và mọi phép **learned transform** chỉ fit train/fold-train.
- [ ] Có `Pipeline` kết hợp representation và classifier, dùng nguyên pipeline trong cross-validation.
- [ ] Phân chia theo **thời gian/group/template** đúng mục tiêu triển khai, không random split khi có leakage.
- [ ] Khi nhãn đến muộn, training fold chỉ dùng nhãn **đã biết tại cutoff**.
- [ ] Chọn hyperparameters, vocabulary n-grams, weights và abstention threshold **trong train/validation**, không tune trên holdout.
- [ ] So với rule baseline, majority/naive baseline và phương pháp đơn giản hơn trên **cùng evaluation contract**.
- [ ] Chỉ dùng test cuối sau khi khóa thiết kế, ghi đầy đủ tập mẫu và model version.
- [ ] Không tự giả rằng xác suất model là **calibrated**; kiểm calibration khi quyết định dựa trên threshold/confidence.
- [ ] Có kiểm unseen terms, category/taxonomy drift và nhóm văn bản ngoài phân phối train.
- [ ] Model có cách rollback, logging và giám sát tỷ lệ người sửa nhãn.

### 19.5. Metric, báo cáo và quyết định

- [ ] Báo **n eligible, n covered, n abstain, n correct, n wrong** và mọi mẫu số.
- [ ] Tách **coverage, selective accuracy, overall exact-match accuracy** và **human-assisted outcome accuracy**.
- [ ] Confusion matrix có **cột ABSTAIN** nếu model được phép từ chối.
- [ ] Macro-F1 được tính bằng **trung bình F1 theo nhãn nghiệp vụ**, không từ macro precision/recall.
- [ ] Báo per-class precision/recall/support, nhất là những lớp định tuyến sai gây hậu quả lớn.
- [ ] Theo dõi **manual review burden, thời gian chờ, cost per misroute** nếu có số liệu thực.
- [ ] Nếu gold chỉ có ở mẫu được review, nêu cách **lấy mẫu kiểm toán** và rủi ro selection bias.
- [ ] Với n nhỏ như 8 hoặc 12, không công bố ranking model/rules là chắc chắn hay đạt SLA sản phẩm.
- [ ] So cùng taxonomy/data/code version và đủ thời gian chín; không đánh đồng một nhãn cũ với nhóm nhãn mới.
- [ ] Lưu artifacts (rule set, pipeline, vocabulary/IDF, labels, normalization version), không chỉ một số F1.
- [ ] Nếu dùng classifier để thay đổi định tuyến, đánh giá tác động lên **thời gian/SLA/cost bằng thiết kế phù hợp**, không suy nhân quả từ accuracy.

### 19.6. Một kết luận mẫu đúng phạm vi bài học

> “Với bốn chủ đề minh họa và 8 câu holdout giả định, bộ quy tắc ưu tiên hủy/hoàn trước các nhóm khác tự gán **6/8 câu (75%)**, đúng **5/6 câu tự gán**, nhưng đúng **5/8 trên toàn bộ inbound** nếu câu chưa gán cũng được tính là chưa tự động hoàn tất. Câu ‘không muốn hủy’ gây một false positive cho nhóm hủy/hoàn, còn hai câu diễn đạt gián tiếp bị từ chối. Đây là minh họa cách kiểm toán **coverage, selective accuracy và confusion matrix**; không phải benchmark một ứng dụng thật. Có thể thử mô hình TF-IDF có nhãn, nhưng phải học representation trong từng fold, kiểm sample/time/group leakage, và đánh giá trên một holdout mới trước khi quyết định thay quy tắc.”

**Ghi nhớ:** Phân loại chủ đề có thể bắt đầu từ **quy tắc minh bạch** rồi chuyển sang **mô hình có nhãn** khi có dữ liệu chuẩn và ngôn ngữ đủ đa dạng. Cả hai đều phụ thuộc vào **taxonomy, thời điểm quan sát, chất lượng gán nhãn, chính sách từ chối và cách đánh giá**; mô hình chỉ đúng khi toàn bộ luồng ấy đúng. Trong ví dụ 32 ticket, rule engine có **coverage 6/8**, **selective accuracy 5/6** và **macro-F1 17/24** trên tám holdout giả định; đó không phải kết quả của mô hình TF-IDF chưa chạy. DATA_ANALYTICS dùng những con số này để **phát hiện nơi cần cải thiện và thiết kế phép thử độc lập**, chứ không coi việc tìm được keyword hay đạt một số F1 cao là bằng chứng đã hiểu được toàn bộ ý định khách hàng.





