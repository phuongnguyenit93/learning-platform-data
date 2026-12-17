# Phân biệt số tiền cơ sở đề nghị với số đã thu từ người bệnh

> **Trọng tâm:** Số cơ sở đề nghị một bên chi trả xem xét, phần trách nhiệm đã được xác nhận và số cơ sở đã nhận từ người bệnh là ba sự kiện khác nhau. Không lấy số đề nghị trừ số đã thu để kết luận người bệnh hoặc bên chi trả còn thiếu bao nhiêu.

## Mục tiêu học tập

1. Phân loại đúng một giá trị là đề nghị, phân bổ trách nhiệm, nhận mô phỏng, hoàn mô phỏng hay chênh lệch chưa xác định.
2. Truy ngược các giá trị trên về đúng lượt, dòng dịch vụ và phiên bản nguồn.
3. Tính chênh lệch của người bệnh trong một bộ dữ kiện đầy đủ, đồng thời từ chối tính khi thiếu căn cứ.
4. Giải thích vì sao hủy dịch vụ, gộp hồ sơ hoặc điều chỉnh kết quả không được làm mất lịch sử đề nghị và lịch sử nhận/hoàn.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Đề nghị thanh toán**, tập trung vào cách BA mô tả và kiểm chứng dữ liệu vận hành cơ sở y tế. Kiến thức BA nền tảng đã có trong BUSINESS_ANALYSIS nên không nhắc lại kỹ thuật phỏng vấn hay viết yêu cầu chung.

Toàn bộ mã, chủ thể, sự kiện và giá trị trong bài đều **giả lập**. Đơn vị duy nhất là **điểm mô phỏng**, không quy đổi ra tiền; chữ “số tiền” trong tên bài chỉ nhóm dữ liệu nghiệp vụ cần phân biệt. Bên chi trả BT-M là nhân vật mô phỏng, không phải tổ chức bảo hiểm thật. Bài không mô tả điều khoản bảo hiểm thực tế, không xác định quyền lợi có thật, không lập hoặc gửi hồ sơ thật, không thu hay hoàn tiền thật và không cung cấp tư vấn tài chính, pháp lý, chẩn đoán hoặc điều trị.

## 2. Trước khi so số, phải biết đang so đối tượng nào

Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt và nhiều dòng dịch vụ. Không được nối các bảng chỉ bằng tên hoặc bằng tổng điểm bằng nhau.

| Đối tượng | Câu hỏi được trả lời | Không được nhầm với |
|---|---|---|
| Hồ sơ người bệnh giả lập | Các mã nghiệp vụ đang nói về ai? | Lịch hẹn hoặc một khoản đã nhận |
| Lịch hẹn | Dự kiến đến vào phiên nào, tại đâu? | Bằng chứng đã thực hiện hoặc phát sinh trách nhiệm |
| Lượt khám/lượt tiếp nhận | Đợt vận hành cụ thể nào đang được theo dõi? | Toàn bộ lịch sử của một người bệnh |
| Chỉ định dịch vụ | Dịch vụ nào được yêu cầu trong lượt? | Dòng đề nghị đã được xác nhận chi trả |
| Kết quả | Đầu ra nào gắn với chỉ định, phiên bản nào? | Chứng từ nhận điểm hoặc quyết định phân bổ |
| Dòng giá trị dịch vụ | Căn cứ định lượng mô phỏng của dịch vụ, ở phiên bản nào? | Số đã nhận từ người bệnh |
| Bản đề nghị mô phỏng | Cơ sở đang đề xuất BT-M xem xét phần nào? | Phần BT-M đã xác nhận hoặc đã chuyển |
| Bản phân bổ xác nhận mô phỏng | Người bệnh, BT-M và các bên khác được phân phần như thế nào? | Sự kiện nhận điểm |
| Sự kiện nhận/hoàn mô phỏng | Đã ghi nhận nhận từ hoặc hoàn cho ai, bao nhiêu, gắn dòng nào? | Phần trách nhiệm cuối cùng |

Ví dụ, người bệnh NB-M có lịch HEN-M và lượt LUOT-M. Hai chỉ định CD-A, CD-B tạo hai dòng DONG-A, DONG-B. Một phiếu nhận mô phỏng có thể phân bổ cho cả hai dòng; một bản đề nghị cũng có thể tham chiếu cả hai dòng. Việc cùng tham chiếu một lượt không biến hai tài liệu thành cùng một loại dữ liệu.

## 3. Năm nhóm giá trị cần tách riêng

### 3.1. Giá trị nền của dịch vụ

Ký hiệu **L** là tổng giá trị dịch vụ của phạm vi đang xét sau những điều chỉnh đã có hiệu lực trong mô hình. Mỗi dòng phải chỉ rõ số lượng, mức điểm mô phỏng và phiên bản danh mục. Ví dụ, một dòng có số lượng 1 và mức 1.200 điểm mô phỏng thì giá trị dòng là 1.200.

L chưa nói ai chịu phần nào và chưa nói cơ sở đã nhận được gì. Nếu mới có lịch hẹn mà chưa có căn cứ tạo dòng giá trị theo quy tắc bài tập, không tự sinh L.

### 3.2. Phần cơ sở đề nghị BT-M xem xét

Ký hiệu **Q** là tổng điểm trong bản đề nghị mô phỏng gửi tới vai diễn BT-M trong lớp học. Trong bài này, Q được **định nghĩa riêng là phần cơ sở đề xuất BT-M xem xét**, không phải toàn bộ L và không phải số đề nghị người bệnh nộp.

Q có mã, phiên bản, các dòng nguồn và trạng thái riêng như “nháp mô phỏng”, “đã khóa bản mô phỏng”, “được bản mới thay thế”. Tất cả chỉ là trạng thái trong bộ dữ kiện học tập, không phát sinh giao tiếp với tổ chức thật.

Không suy Q từ số đã nhận của người bệnh. Nếu người bệnh nhận hoàn hoặc có thêm một sự kiện nhận mô phỏng, Q không tự tăng hoặc giảm theo sự kiện đó. Q chỉ đổi qua quy trình điều chỉnh đề nghị có căn cứ và lưu phiên bản.

**Lưu ý về thuật ngữ:** Không đồng nhất Q trong bài với mọi trường tổng của một chuẩn trao đổi dữ liệu. HL7 FHIR R4 mô tả Claim ở phía yêu cầu xem xét/cho phép, với mục đích sử dụng được chỉ rõ; tài liệu đó không định nghĩa công thức nội bộ Q của bài học này. Đây là sự phân biệt khái niệm, không phải hướng dẫn lập payload hay gửi hồ sơ. [HL7 FHIR R4 – Claim](https://hl7.org/fhir/R4/claim.html).

### 3.3. Phần trách nhiệm đã được xác nhận mô phỏng

Ký hiệu:

- **B**: phần người bệnh được phân trách nhiệm trong bản xác nhận mô phỏng.
- **I**: phần BT-M được phân trách nhiệm trong bản xác nhận mô phỏng.
- **K**: phần của bên khác, nếu bài tập có dữ kiện xác nhận.
- **G**: phần giảm/điều chỉnh được xác nhận, không chuyển thành trách nhiệm của các bên trên.

Chỉ khi toàn bộ phạm vi đã được phân bổ đầy đủ, cùng phiên bản và không còn khoản chưa phân loại, bài tập mới cho phép kiểm tra:

```text
L = B + I + K + G
```

Đây là phương trình kiểm tra của mô hình học tập, không phải quy định tài chính thực tế. Nếu mới xác nhận DONG-A còn DONG-B đang chờ, không ép phần còn lại vào B để làm cân tổng.

Q khác I là điều có thể xảy ra trong bộ dữ kiện. Chênh Q − I chỉ cho thấy khác biệt giữa đề xuất và phần đã xác nhận cho BT-M; nó **không tự là phần người bệnh chịu**, khoản thất thoát hoặc khoản đã nhận.

HL7 FHIR R4 phân biệt ClaimResponse với sự kiện đã thanh toán; phần phản hồi cũng phụ thuộc mục đích của yêu cầu ban đầu. Vì vậy, không chỉ nhìn chữ “phản hồi” hay “hoàn tất xử lý” rồi đổi thành “đã nhận”. [HL7 FHIR R4 – ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html).

### 3.4. Số đã nhận và đã hoàn mô phỏng từ người bệnh

Ký hiệu:

- **R**: tổng các sự kiện nhận mô phỏng từ người bệnh đã được xác nhận trong sổ dữ kiện.
- **F**: tổng các sự kiện hoàn mô phỏng cho người bệnh đã được xác nhận.
- **N = R − F**: số nhận ròng mô phỏng từ người bệnh.

Sự kiện nháp, yêu cầu hoàn đang chờ hoặc thông báo chưa được kiểm chứng không được đưa vào R hoặc F. Một sự kiện nhận lặp lại với cùng mã nguồn không được cộng lần hai.

Còn phải phân biệt **N toàn lượt** với **N đã gắn đúng dòng**. Nếu nhận 500 điểm mô phỏng cho lượt nhưng chưa biết chia cho DONG-A và DONG-B ra sao, có thể hiển thị tổng nhận ròng của lượt là 500; chưa được kết luận riêng từng dòng đã đủ hoặc còn thiếu.

Người thao tác ghi nhận không nhất thiết là người chịu trách nhiệm. Một khoản do vai diễn đại diện nộp thay vẫn cần nhận diện rõ “nguồn nhận mô phỏng” và “trách nhiệm đang được áp vào”, không suy từ tên người thao tác.

### 3.5. Những giá trị chưa đủ căn cứ

“Chưa xác định” khác “bằng 0”. Ví dụ:

| Dữ kiện hiện có | Có thể hiển thị | Phải để chưa xác định |
|---|---|---|
| Có Q và R, chưa có bản phân bổ xác nhận | Phần đề nghị; số nhận mô phỏng đã biết | B, I; phần thiếu/thừa so với trách nhiệm |
| Có B, nhưng thiếu dữ liệu nhận/hoàn của lượt | B đã xác nhận | N và chênh lệch người bệnh |
| Có I, chưa có dữ liệu nhận từ BT-M | I đã xác nhận | Số BT-M đã chuyển và chênh lệch còn lại |
| Có N toàn lượt, chưa có liên kết phân bổ cho từng dòng | Tổng nhận ròng của lượt | Chênh lệch từng dòng |
| Có bản phân bổ nháp mới, bản cũ vẫn hiệu lực | Bản cũ và cảnh báo đang rà soát | Kết luận bản nháp là trách nhiệm mới |

Trong giao diện, dùng nhãn “chưa có dữ liệu”, “chưa xác nhận” hoặc “đang rà soát” tùy nguyên nhân; không thay tất cả bằng 0. Giá trị 0 chỉ hợp lệ khi có dữ kiện đầy đủ xác nhận không phát sinh trong đúng phạm vi và mốc chốt.

## 4. Điều kiện mới được tính chênh lệch

BA cần ghi điều kiện tính, không chỉ công thức.

Với người bệnh, chỉ tính khi:

1. B đã được xác nhận cho đúng phạm vi dòng/lượt và đúng phiên bản hiệu lực.
2. Dữ liệu nhận/hoàn mô phỏng được xác nhận đầy đủ đến mốc chốt của bài tập.
3. Các sự kiện được gắn đúng phạm vi, không lặp và không còn phần chưa phân bổ ảnh hưởng đến phép tính.
4. Các giá trị cùng đơn vị điểm mô phỏng; không trộn số của lượt khác, người bệnh khác hoặc các ảnh chụp dữ liệu khác nhau.

Khi đủ điều kiện:

```text
Chênh lệch người bệnh = B − N đã phân bổ đúng phạm vi

Nếu kết quả > 0: phần còn thiếu theo phân bổ mô phỏng.
Nếu kết quả = 0: đã cân trong phạm vi và mốc chốt đang xét.
Nếu kết quả < 0: phần nhận ròng vượt phân bổ, cần rà soát cách xử lý.
```

Kết quả âm không phải lệnh hoàn. Nó có thể liên quan đến nhận nhầm lượt, nhận chưa phân bổ hoặc một điều chỉnh đang chờ. Chỉ sau rà soát và xác nhận mô phỏng mới tạo sự kiện xử lý tương ứng. Không biến số chênh lệch thành yêu cầu thu/hoàn thật.

Nếu muốn tính cho BT-M thì phải có I cùng dữ liệu nhận/hoàn tương ứng **từ BT-M** và đáp ứng điều kiện đầy đủ tương tự. Không lấy N của người bệnh để trừ vào I.

## 5. Hai luồng độc lập gặp nhau ở màn hình đối chiếu

```mermaid
flowchart TD
    A["Dòng dịch vụ và phiên bản nguồn"] --> B["Bản đề nghị mô phỏng Q"]
    B --> C["Bản phân bổ xác nhận: B, I, K, G"]
    D["Sự kiện nhận mô phỏng từ người bệnh"] --> E["Gắn vào đúng lượt và dòng"]
    F["Sự kiện hoàn mô phỏng đã xác nhận"] --> E
    E --> G["Nhận ròng mô phỏng N"]
    C --> H{"Đủ phạm vi, phiên bản và dữ kiện?"}
    G --> H
    H -->|"Có"| I["Tính B trừ N; hiển thị nguồn"]
    H -->|"Không"| J["Chưa xác định; nêu phần thiếu"]
    B -.-> K["Không tự đổi thành số đã nhận"]
```

Hai luồng có thể hoàn thành theo thứ tự khác nhau. Việc đã nhận mô phỏng trước khi xác nhận phân bổ không có nghĩa B bằng số đã nhận. Việc đã khóa bản đề nghị không có nghĩa có thêm sự kiện nhận.

Để đối chiếu một giá trị, màn hình tối thiểu phải cho biết: loại giá trị, số điểm, đơn vị, đối tượng, mã nguồn, phiên bản, trạng thái xác nhận và mốc dữ liệu. Một nhãn chung “đã thanh toán” không đủ thay cho các cột này.

## 6. Sản phẩm mẫu: một lượt, hai dòng, ba giai đoạn dữ liệu

### 6.1. Dữ kiện xuất phát

Tại cơ sở giả lập CS-M, NB-M có lượt LUOT-M. Lịch HEN-M chỉ là nguồn liên kết hành chính, không phải nguồn chứng minh đã nhận điểm. Hai chỉ định CD-A và CD-B lần lượt tạo DONG-A và DONG-B; KQ-A/v1 là tham chiếu kết quả của CD-A, không chứa nội dung lâm sàng trong bài.

Các mức điểm do bài tập đặt ra, không lấy từ danh mục thật:

| Dòng | Giá trị dịch vụ L | Phần đề nghị BT-M Q, bản DN-M/v1 |
|---|---:|---:|
| DONG-A | 1.200 | 900 |
| DONG-B | 800 | 600 |
| **Tổng điểm mô phỏng** | **2.000** | **1.500** |

Phiếu nhận mô phỏng NHAN-M đã được xác nhận, tổng 500: phân vào DONG-A là 300, DONG-B là 200. Chưa có hoàn. Bộ dữ kiện xác nhận đây là toàn bộ sự kiện nhận/hoàn **từ người bệnh** của lượt đến mốc T1. Không có dữ liệu nhận/hoàn từ BT-M; không được coi thiếu dữ liệu đó là 0.

### 6.2. Mốc T1: mới có đề nghị và nhận mô phỏng

Chưa có bản phân bổ xác nhận. Màn hình đúng phải hiển thị:

| Chỉ tiêu | Giá trị tại T1 |
|---|---|
| Tổng giá trị dịch vụ | 2.000 điểm mô phỏng |
| Phần cơ sở đề nghị BT-M | 1.500 điểm mô phỏng, DN-M/v1 |
| Nhận từ người bệnh | 500 điểm mô phỏng, NHAN-M |
| Hoàn cho người bệnh | 0, dữ kiện nhận/hoàn người bệnh đầy đủ đến T1 |
| Nhận ròng từ người bệnh | 500 điểm mô phỏng |
| Người bệnh được phân trách nhiệm B | Chưa xác định |
| BT-M được phân trách nhiệm I | Chưa xác định |
| Phần còn thiếu/thừa của từng bên | Chưa xác định |

Phép trừ 1.500 − 500 = 1.000 đúng số học nhưng **không trả lời câu hỏi nghiệp vụ nào về phần còn thiếu của người bệnh hoặc BT-M**, vì hai số thuộc hai loại khác nhau. Phép trừ 2.000 − 1.500 = 500 cũng chưa chứng minh B = 500, dù tình cờ bằng số đã nhận.

### 6.3. Mốc T2: có bản phân bổ xác nhận mô phỏng

Bài tập bổ sung PB-M/v1 đã được vai diễn người duyệt xác nhận, áp dụng cho cả hai dòng:

| Dòng | B: người bệnh | I: BT-M | K | G | Nhận ròng người bệnh |
|---|---:|---:|---:|---:|---:|
| DONG-A | 300 | 900 | 0 | 0 | 300 |
| DONG-B | 300 | 500 | 0 | 0 | 200 |
| **Tổng điểm mô phỏng** | **600** | **1.400** | **0** | **0** | **500** |

T2 không có thêm sự kiện nhận/hoàn từ người bệnh; bộ dữ kiện xác nhận sổ này tiếp tục đầy đủ đến T2. Kiểm tra trên cùng phiên bản:

- DONG-A: 1.200 = 300 + 900; chênh lệch người bệnh 300 − 300 = 0.
- DONG-B: 800 = 300 + 500; chênh lệch người bệnh 300 − 200 = 100.
- Toàn lượt: 2.000 = 600 + 1.400; phần còn thiếu theo phân bổ mô phỏng của người bệnh là 600 − 500 = **100**.
- Q vẫn là **1.500**, vì DN-M/v1 chưa thay đổi. I là **1.400** theo PB-M/v1.
- Q − I = 100 là chênh giữa đề nghị và phần xác nhận cho BT-M. Trong ca này nó tình cờ bằng chênh lệch người bệnh, nhưng hai giá trị có nguồn và ý nghĩa khác nhau.
- Số đã nhận từ BT-M và phần còn lại của BT-M vẫn **chưa xác định**. Không có bằng chứng để ghi đã nhận 1.400 hoặc còn thiếu 1.400.

Các phép tính này chỉ mô tả phân bổ và sổ sự kiện vận hành trong bộ dữ kiện giả lập; không đưa ra kết luận lâm sàng.

### 6.4. Mốc T3a: hủy DONG-B sau khi có nhận mô phỏng

Đây là nhánh tiếp nối T2, không phải ca độc lập để cộng thêm vào T2. Bài tập quy định rõ người có quyền đã xác nhận hủy toàn bộ DONG-B; một dòng điều chỉnh −800 giữ liên kết dòng gốc, làm L hiệu lực còn 1.200. Bản DN-M/v2 thay thế DN-M/v1 và chỉ còn đề nghị 900 cho DONG-A. PB-M/v2 thay thế PB-M/v1, xác nhận B = 300, I = 900, K = G = 0; phần của DONG-B bằng 0 theo căn cứ hủy đã xác nhận.

Chưa có sự kiện hoàn mô phỏng. Khi ấy:

```text
R = 500; F = 0; N = 500.
B = 300.
Chênh lệch người bệnh = 300 − 500 = −200 điểm mô phỏng.
```

Màn hình báo **nhận ròng vượt phân bổ 200, đang chờ xử lý mô phỏng**. Không xóa 200 khỏi NHAN-M, không đổi F thành 200 chỉ vì đã có dự kiến hoàn, không tiếp tục báo người bệnh thiếu 100 theo PB-M/v1.

Trong khoảng chuyển tiếp, nếu hủy đã được xác nhận nhưng PB-M/v2 còn chờ duyệt, màn hình phải cảnh báo phân bổ đang rà soát; không trình bày chênh lệch theo bản cũ như một kết luận mới đã chốt.

### 6.5. Mốc T3b: hoàn mô phỏng đã được xác nhận

Sự kiện HOAN-M tham chiếu NHAN-M và DONG-B, ghi hoàn mô phỏng 200, đã được xác nhận. Bộ dữ kiện xác nhận đầy đủ sổ người bệnh đến T3b:

```text
R = 500; F = 200; N = 300.
B = 300; chênh lệch người bệnh = 0.
Q = 900 theo DN-M/v2; I = 900 theo PB-M/v2.
Số BT-M đã chuyển = chưa xác định.
Chênh lệch còn lại của BT-M = chưa xác định.
```

Hai số Q và I bằng nhau tại T3b vẫn không tạo ra bằng chứng BT-M đã chuyển. Sổ mô phỏng phải giữ cả DN-M/v1, DN-M/v2, PB-M/v1, PB-M/v2, NHAN-M và HOAN-M để giải thích vì sao các mốc khác nhau có số khác nhau.

### 6.6. Các lựa chọn thiết kế và bộ tiêu chí nghiệm thu

Sản phẩm của ca này là **bộ quy tắc hiển thị đối chiếu có truy vết**: các bảng tại T1–T3b là đầu ra mong đợi; bảng dưới đây xác định điều kiện kiểm thử. Đây không phải biểu mẫu đề nghị hoặc chứng từ dùng ngoài lớp học.

1. **Tách nguồn Q, B/I và R/F:** mỗi nhóm trả lời một câu hỏi khác nhau. Nhờ vậy việc PB-M/v1 xác nhận I = 1.400 không ghi đè Q = 1.500 và không sinh thêm sự kiện nhận từ BT-M.
2. **Tính theo phạm vi và mốc chốt:** lưu phiên bản đề nghị, phân bổ và mức đầy đủ của từng sổ. Cách này cho phép tái hiện T2 sau khi đã có T3b mà không viết lại lịch sử.
3. **Giữ sự kiện gốc, ghi điều chỉnh riêng:** dòng hủy liên kết DONG-B; HOAN-M liên kết NHAN-M. Nhờ vậy nhận ròng giảm do một sự kiện hoàn được xác nhận, không do sửa mất lần nhận cũ.
4. **Tách quyền xác nhận khỏi quyền xem/ghi nhận:** người chuẩn bị Q không tự xác nhận I hoặc đánh dấu đã nhận. Điều này ngăn thao tác “làm khớp số” bỏ qua căn cứ nghiệp vụ.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | Đúng bộ dữ kiện T1, chưa có PB-M | Mở đối chiếu LUOT-M | Hiện Q = 1.500, N = 500 riêng; B, I và chênh lệch từng bên đều chưa xác định; không gán chênh Q − N cho bên nào |
| AC-02 | PB-M/v1 hiệu lực, sổ người bệnh đầy đủ đến T2 | Tính chênh lệch tại T2 | DONG-A = 0, DONG-B = 100, toàn lượt = 100 điểm mô phỏng; mỗi giá trị truy được về PB-M/v1 và NHAN-M |
| AC-03 | T2 không có sổ nhận/hoàn BT-M | Mở cột BT-M | Hiện I = 1.400; số đã nhận và còn lại của BT-M chưa xác định, không mặc định bằng 0 hoặc 1.400 |
| AC-04 | Hủy DONG-B đã xác nhận nhưng PB-M/v2 còn chờ | Tải ảnh chụp hiện tại | Nêu phân bổ đang rà soát; không trình bày số theo PB-M/v1 như kết luận mới đã chốt; ảnh chụp T2 vẫn giữ nguyên |
| AC-05 | PB-M/v2 hiệu lực tại T3a, hoàn 200 còn chờ | Tính lại với sổ người bệnh đầy đủ | R = 500, F = 0, N = 500, B = 300; hiện vượt phân bổ 200 và trạng thái chờ xử lý, không tự tạo hoàn |
| AC-06 | HOAN-M đã xác nhận, sổ đầy đủ đến T3b | Xem T3b rồi nhập lại cùng mã HOAN-M | F vẫn 200, N vẫn 300, chênh lệch người bệnh = 0; có vết xử lý lặp; giữ cả NHAN-M và HOAN-M |

Nhánh biên AC-04 khác AC-05: ở AC-04 chưa có phân bổ mới đủ căn cứ để chốt chênh lệch; ở AC-05 đã có phân bổ mới nhưng sự kiện hoàn vẫn chưa xảy ra trong sổ mô phỏng. Giao diện phải phân biệt hai nguyên nhân chờ này thay vì cùng gắn nhãn “đã hoàn tất”.

## 7. Mô hình dữ liệu nghiệp vụ tối thiểu

Đây là các thuộc tính cần thảo luận khi phân tích, không phải cấu trúc tích hợp hoặc hướng dẫn gửi hồ sơ thật.

| Nhóm bản ghi | Thuộc tính giúp tránh nhầm |
|---|---|
| Dòng giá trị dịch vụ | Mã lượt, mã chỉ định, mã dòng, phiên bản danh mục, số lượng, mức điểm, điều chỉnh tham chiếu dòng gốc, trạng thái hiệu lực |
| Bản đề nghị mô phỏng | Mã bản, phiên bản, bên được đề nghị, dòng nguồn và phiên bản, điểm đề nghị từng dòng, trạng thái, bản bị thay thế |
| Phân bổ xác nhận mô phỏng | Mã/phiên bản phân bổ, dòng và phiên bản nguồn, phần từng bên, phần giảm nếu có, phạm vi đã xác nhận, người duyệt, căn cứ |
| Sự kiện nhận/hoàn mô phỏng | Mã sự kiện nguồn, loại nhận/hoàn/đảo, nguồn và đích giả lập, số điểm, trạng thái xác nhận, liên kết sự kiện gốc, phạm vi phân bổ |
| Phân bổ sự kiện nhận | Mã sự kiện, lượt, dòng và số điểm được gắn; phần chưa gắn được giữ riêng |
| Ảnh chụp đối chiếu | Mốc chốt, các phiên bản nguồn, dữ liệu nào đầy đủ/chưa đầy đủ, kết quả tính hoặc lý do chưa tính |
| Nhật ký | Ai làm, vai trò nào, hành động gì, trước/sau, lý do và quan hệ thay thế/đảo |

Một sự kiện nhận cho nhiều dòng phải được chia thành các liên kết có tổng không vượt số điểm khả dụng của sự kiện; phần chưa phân bổ được hiển thị riêng. Khi hoàn, không vừa trừ vào sự kiện gốc vừa trừ lần nữa ở tổng lượt. Quy tắc chống lặp áp dụng cả lúc ghi nhận nguồn và lúc tổng hợp báo cáo.

Các khoản nhận từ BT-M nếu được bổ sung vào một bài tập khác phải nằm trong nhóm nguồn BT-M riêng, có dữ kiện xác nhận và liên kết riêng. Không dùng một cột “đã nhận” gộp người bệnh với BT-M rồi so với trách nhiệm của một bên.

HL7 FHIR R4 PaymentReconciliation tách việc đối chiếu giá trị thanh toán với các khoản liên quan, đồng thời nêu rằng ClaimResponse không chứng minh thanh toán đã xảy ra. Bài vận dụng sự tách biệt khái niệm đó; các sổ điểm nội bộ ở trên là thiết kế mô phỏng, không tuyên bố tuân thủ một chuẩn thanh toán. [HL7 FHIR R4 – PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html).

## 8. Ngoại lệ thường gặp trong vận hành y tế

### 8.1. Đặt trùng lịch

Hai lịch HEN-M và HEN-M2 cùng người bệnh không tự tạo hai lượt hợp lệ hoặc hai dòng giá trị. Tác vụ phát hiện trùng chỉ đưa vào danh sách rà soát. Sau khi người có quyền xác nhận lịch nào được giữ, hệ thống vẫn phải kiểm tra có thực sự hai lượt/dịch vụ khác nhau hay chỉ một nguồn bị lặp. Không xóa một sự kiện nhận hợp lệ chỉ vì hủy lịch trùng.

### 8.2. Gộp hồ sơ người bệnh trùng

Nếu NB-M2 được đề xuất là hồ sơ trùng của NB-M, phải có rà soát và phê duyệt trước khi gộp. Giữ ánh xạ mã cũ, chủ sở hữu nguồn và lịch sử quyết định. Gộp định danh không được sao chép NHAN-M sang mã mới rồi cộng cả hai, cũng không tự gộp các lượt độc lập thành một lượt. Khi cùng mã sự kiện nguồn xuất hiện qua hai đường liên kết, chỉ tính một lần và lưu vết phát hiện trùng.

### 8.3. Điều chỉnh kết quả có lưu vết

KQ-A/v2 thay thế KQ-A/v1 phải giữ quan hệ phiên bản và người có quyền xác nhận. Bản đề nghị đã khóa vẫn cho biết đã tham chiếu KQ-A/v1. Có phiên bản kết quả mới không tự tạo dịch vụ mới, nhận mô phỏng mới hoặc hoàn mô phỏng mới. Vai trò phụ trách rà soát tác động nghiệp vụ; nếu ảnh hưởng đến căn cứ của bản đề nghị thì tạo phiên bản đề nghị phù hợp sau phê duyệt. Bài không đánh giá ý nghĩa y khoa của việc sửa kết quả.

### 8.4. Nhận trước hoặc chưa phân bổ

Nếu xuất hiện NHAN-X 100 điểm mô phỏng chưa gắn được lượt, báo cáo nguồn có thể cho thấy sự kiện đã được ghi nhận nhưng không được tự cộng vào N của LUOT-M. Khi có căn cứ và phê duyệt gắn lại, lưu liên kết trước/sau. Nếu thiếu phân bổ dòng, chỉ hiển thị số đã biết ở cấp mà dữ kiện cho phép.

### 8.5. Phản hồi hoặc nguồn được nhập lại

Nhập lại cùng bản phân bổ không phải xác nhận trách nhiệm lần thứ hai để cộng dồn. Nhập lại NHAN-M không phải một lần nhận nữa. Bản mới thay thế bản cũ phải có quan hệ rõ; báo cáo hiện tại chọn bản hiệu lực thay vì cộng tất cả các phiên bản. Báo cáo lịch sử chọn nguồn tại đúng mốc chốt, không dùng phiên bản mới để viết lại những gì người dùng đã nhìn thấy trước đó.

## 9. Quyền truy cập và điểm bàn giao

| Vai trò mô phỏng | Cần thấy/thao tác | Giới hạn |
|---|---|---|
| Tiếp nhận | Định danh giả lập, lịch, lượt và cảnh báo trùng | Không tự đổi phần BT-M/người bệnh chịu |
| Người chuẩn bị đề nghị | Dòng nguồn được phép xem; tạo nháp Q và giải thích khác biệt | Không tự ghi đã nhận hoặc tự xác nhận phản hồi thay BT-M |
| Người ghi nhận nhận/hoàn mô phỏng | Nguồn sự kiện, dòng gắn, trạng thái xác nhận theo phân quyền | Không sửa Q/B/I để làm khớp số đã nhận |
| Người duyệt phân bổ/điều chỉnh | Căn cứ, phiên bản, chênh lệch và tác động | Không xóa lịch sử để che số cũ |
| Người duyệt gộp hồ sơ | Bằng chứng trùng và ánh xạ mã cần thiết | Không được nhân đôi hoặc xóa sự kiện nhận/hoàn hợp lệ |
| Người kiểm tra | Nguồn, phiên bản, nhật ký và lý do chưa xác định | Chỉ đọc trong phạm vi được cấp |

Không cần đưa nội dung kết quả chuyên môn vào màn hình đối chiếu nếu mã kết quả, phiên bản và trạng thái đã đủ cho nhiệm vụ. Khi bàn giao, người nhận phải biết mục nào đang thiếu căn cứ, ai có quyền xác nhận và bản nào đang hiệu lực. Không trao quyền sửa trách nhiệm cho người chỉ cần xem tình trạng tiếp nhận.

## 10. Quy tắc kiểm chứng và lỗi thiết kế cần tránh

| Tình huống kiểm chứng | Kết quả cần quan sát | Lỗi cần tránh |
|---|---|---|
| T1 có Q = 1.500, nhận người bệnh = 500, chưa có phân bổ | Hiển thị hai số riêng; phần thiếu/thừa chưa xác định | Báo người bệnh thiếu 1.000 hoặc kết luận B = 500 |
| T2 có đầy đủ phân bổ và sổ người bệnh | B = 600, N = 500, chênh lệch người bệnh = 100 | Thay B bằng số đã thu hoặc cộng Q vào số đã nhận |
| T2 chưa có sổ nhận/hoàn BT-M | I = 1.400; đã nhận từ BT-M và còn lại của BT-M chưa xác định | Mặc định cơ sở đã nhận đủ từ BT-M hoặc BT-M còn thiếu toàn bộ |
| Nhập lại NHAN-M cùng mã nguồn | N không tăng; có dấu vết xử lý lặp | Cộng thêm 500 |
| Hoàn 200 mới ở trạng thái chờ | F vẫn 0; hiển thị đang chờ xử lý | Coi yêu cầu hoàn là sự kiện hoàn đã xác nhận |
| T3b có HOAN-M đã xác nhận | R = 500, F = 200, N = 300, B = 300 | Xóa NHAN-M hoặc chỉ hiển thị 300 mà mất lịch sử |
| Nhìn lại ảnh chụp T2 sau T3b | Vẫn giải thích được PB-M/v1 và NHAN-M tại T2 | Dùng PB-M/v2 để sửa ngược báo cáo T2 |
| Chưa đủ quyền xem nguồn | Không lộ nguồn ngoài phạm vi; nêu giới hạn truy cập | Cho mở toàn bộ hồ sơ để giải thích một con số |

Ba câu cần hỏi khi gặp một cột số không rõ nghĩa:

1. Đây là đề xuất, xác nhận trách nhiệm hay sự kiện nhận/hoàn?
2. Nó thuộc ai, dòng/lượt nào, mốc chốt và phiên bản nào?
3. Dữ kiện đã đủ để suy kết quả đang hiển thị chưa?

Nếu không trả lời được cả ba, cần sửa định nghĩa dữ liệu hoặc cách hiển thị trước khi thêm một phép tính mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy Q − N để ghi phần người bệnh còn thiếu | Trộn đề nghị BT-M với sổ người bệnh; màn hình giao một trách nhiệm chưa được xác nhận cho sai bên | Chỉ dùng B − N khi đủ căn cứ. T1: ghi “chưa xác định”, không ghi thiếu 1.000 |
| Đặt B = L − Q dù chưa có phân bổ | Ngầm coi mọi phần ngoài đề nghị là của người bệnh; bỏ qua K, G và phần còn chờ | Đọc B từ bản phân bổ đúng phạm vi đã xác nhận. Nếu chưa đủ phân bổ, giữ giá trị chưa xác định dù tổng số học tình cờ khớp |
| Ghi BT-M đã chuyển đủ I ngay khi có PB-M/v1 | Nhầm xác nhận trách nhiệm với sự kiện đã nhận; che mất khoảng trống dữ liệu BT-M | Tách cột I khỏi nhận/hoàn BT-M. T2: I = 1.400 nhưng số đã nhận và chênh lệch BT-M vẫn chưa xác định |
| Cộng lại NHAN-M sau nhập lặp hoặc gộp hồ sơ | Khử trùng theo đường liên kết thay vì mã nguồn; N bị tăng mà không có sự kiện mới | Đối chiếu mã sự kiện và nguồn trước khi cộng, giữ ánh xạ mã hồ sơ sau phê duyệt. NHAN-M qua hai liên kết vẫn chỉ đóng góp tổng 500 |
| Đổi F thành 200 khi yêu cầu hoàn còn chờ | Gộp dự kiến xử lý với sự kiện xác nhận; báo đã cân khi sổ chưa có hoàn | Giữ F = 0 ở T3a; chỉ tăng F sau HOAN-M xác nhận. Không xóa NHAN-M hoặc trừ hoàn thêm lần thứ hai |
| Kết luận từng dòng đã đủ từ N toàn lượt | Thiếu liên kết phân bổ nhận nhưng tự chia số; tổng lượt đúng có thể che một dòng thiếu và một dòng vượt | Chỉ kết luận ở cấp có dữ kiện đầy đủ; giữ phần chưa gắn riêng, yêu cầu phân bổ có căn cứ trước khi tính từng dòng |
| Dùng PB-M/v2 để viết đè báo cáo T2 | Không lưu ảnh chụp và quan hệ thay thế; người kiểm tra không tái hiện được số từng thấy | Lưu mốc chốt cùng phiên bản nguồn. T2 vẫn dùng PB-M/v1; báo cáo hiện tại dùng bản hiệu lực phù hợp và nêu cảnh báo khi đang rà soát |

## Bài thực hành

Các bài dưới đây độc lập với ca LUOT-M, không cộng chéo số liệu.

### Bài 1: Phân loại và từ chối suy diễn

Lượt TH-X có L = 1.000, Q = 700. Sổ người bệnh giả lập đã được xác nhận đầy đủ: nhận 250, chưa có hoàn. Chưa có bản phân bổ xác nhận và không có dữ liệu nhận từ BT-X.

- Những chỉ tiêu nào biết được?
- Có thể nói người bệnh thiếu 50 vì 1.000 − 700 − 250 = 50 không?
- Cần thêm dữ kiện gì để tính chênh lệch người bệnh và BT-X?

### Bài 2: Nhận ròng không phải tổng nhận

Lượt TH-Y có phân bổ xác nhận đầy đủ: L = 900, B = 300, I = 600, K = G = 0. Q = 650. Sổ người bệnh đầy đủ, đã gắn đúng lượt: hai sự kiện nhận 200 và 150, một sự kiện hoàn đã xác nhận 50. Không có dữ liệu nhận từ BT-Y.

- Tính R, F, N và chênh lệch người bệnh.
- Q − I có nghĩa gì? Có thể kết luận BT-Y còn thiếu 600 không?
- Nếu sự kiện nhận 150 được nhập lại cùng mã nguồn, N có đổi không?

### Bài 3: Có tổng nhưng thiếu phạm vi

Lượt TH-Z có hai dòng. Tại mốc Z1, B đã xác nhận đúng phiên bản hiệu lực của dòng thứ nhất là 100, dòng thứ hai là 200. Sổ nhận/hoàn người bệnh đã được xác nhận đầy đủ đến Z1: chỉ có một sự kiện nhận mô phỏng 300 gắn đúng lượt, nhưng chưa được phân chia vào dòng. Không có hoàn.

- Có thể đối chiếu ở cấp lượt không?
- Có thể báo mỗi dòng đã đủ chưa?
- Cần lưu thêm gì trước khi hiển thị chênh lệch từng dòng?

### Bài 4: Thiết kế đối chiếu sau hủy và hoàn mô phỏng

Lượt TH-W độc lập có hai dòng, cùng đơn vị điểm mô phỏng. Dữ kiện phân bổ đã xác nhận đầy đủ tại W1:

| Dòng | L | B | I | K và G | Phân bổ sự kiện nhận NHAN-W |
|---|---:|---:|---:|---:|---:|
| W-A | 400 | 150 | 250 | Đều 0 | 150 |
| W-B | 600 | 250 | 350 | Đều 0 | 300 |

DN-W/v1 có Q = 700. PB-W/v1 là nguồn phân bổ trên. NHAN-W = 450 đã xác nhận; sổ người bệnh đầy đủ đến W1, không có hoàn. Tại W2, người có quyền xác nhận hủy toàn bộ W-B; DN-W/v2 có Q = 250 và PB-W/v2 xác nhận B = 150, I = 250, K = G = 0, L hiệu lực = 400. Yêu cầu hoàn 300 mới ở trạng thái chờ. Tại W3, HOAN-W = 300 tham chiếu NHAN-W và W-B được xác nhận. Sổ người bệnh đầy đủ đến từng mốc W2/W3; cả ba mốc đều chưa có dữ liệu nhận/hoàn BT-W. Vai trò NV-W chỉ được ghi nhận sự kiện theo phân quyền, không có quyền sửa hoặc duyệt phân bổ.

- Lập bảng W1/W2/W3 gồm phiên bản Q/PB, B, I, R, F, N, chênh lệch người bệnh và trạng thái số đã nhận/còn lại của BT-W.
- Viết một tiêu chí Cho trước–Khi–Thì ngăn việc hoàn đang chờ làm giảm N ở W2, và một tiêu chí ngăn NV-W sửa B cho khớp N.
- Liệt kê các liên kết phải giữ để người kiểm tra tái hiện W1 sau W3; không tạo bất kỳ hồ sơ hoặc sự kiện thật nào.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Biết L = 1.000, Q = 700, R = 250, F = 0, N = 250 tại phạm vi và mốc chốt đã cho. Chưa biết B, I và chênh lệch của từng bên. Không kết luận thiếu 50 vì Q chưa phải I và chưa có B xác nhận. Muốn tính cho người bệnh phải có phân bổ B đúng phạm vi/phiên bản. Muốn tính cho BT-X còn cần phân bổ I và sổ nhận/hoàn BT-X đầy đủ, gắn đúng nguồn. Cả hai cần cùng mốc dữ liệu và trạng thái xác nhận.

**Bài 2:** R = 350, F = 50, N = 300. Chênh lệch người bệnh là 300 − 300 = 0. Q − I = 50 chỉ là chênh giữa phần đề nghị và phần phân bổ đã xác nhận cho BT-Y; không phải một khoản nhận/hoàn hoặc phần tự động chuyển cho người bệnh. Chưa biết BT-Y đã chuyển và còn lại bao nhiêu. Nhập lại đúng mã nguồn của sự kiện nhận 150 không làm N đổi.

**Bài 3:** Đủ đối chiếu cấp lượt: B = 300, N = 300, chênh lệch = 0 trong phạm vi được nêu. Chưa đủ để kết luận từng dòng đã cân vì chưa có phân bổ sự kiện nhận cho các dòng. Cần các liên kết phân bổ có căn cứ và xác nhận, tổng phân bổ không vượt 300; sau đó tính từng dòng. Không tự chia đều hoặc tự gắn theo thứ tự dòng.

**Bài 4:** Bảng đầu ra mong đợi, mọi số là điểm mô phỏng:

| Mốc | Q và phiên bản | Phân bổ hiệu lực | B | I | R | F | N | B − N | Đã nhận / còn lại của BT-W |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| W1 | 700, DN-W/v1 | PB-W/v1 | 400 | 600 | 450 | 0 | 450 | −50 | Đều chưa xác định |
| W2 | 250, DN-W/v2 | PB-W/v2 | 150 | 250 | 450 | 0 | 450 | −300 | Đều chưa xác định |
| W3 | 250, DN-W/v2 | PB-W/v2 | 150 | 250 | 450 | 300 | 150 | 0 | Đều chưa xác định |

W1 đã có nhận vượt phân bổ 50 ở W-B; không ép B = 450 để che chênh lệch. W2 vượt 300 vì phân bổ mới đã hiệu lực nhưng hoàn còn chờ. W3 cân do HOAN-W xác nhận, không phải do Q bằng I.

- Tiêu chí 1: **Cho trước** W2 và yêu cầu hoàn còn chờ, **khi** làm mới đối chiếu, **thì** F vẫn 0, N vẫn 450, hiện vượt phân bổ 300 kèm chờ xử lý; không tạo sự kiện hoàn từ số chênh lệch.
- Tiêu chí 2: **Cho trước** NV-W không có quyền sửa phân bổ, **khi** thử đổi B từ 150 thành 450, **thì** từ chối, B vẫn theo PB-W/v2 và lưu dấu vết truy cập/thao tác bị từ chối phù hợp, không lộ dữ liệu ngoài quyền.
- Giữ dòng W-B và dòng điều chỉnh hủy tham chiếu nó; quan hệ DN-W/v2 thay DN-W/v1, PB-W/v2 thay PB-W/v1; NHAN-W cùng phân bổ 150/300; HOAN-W liên kết NHAN-W/W-B; căn cứ và vai trò duyệt; ảnh chụp W1/W2/W3 với mức đầy đủ của từng sổ. Các liên kết này giải thích được cả số cũ và số mới mà không cộng các phiên bản với nhau.

</details>

## Câu hỏi tự kiểm tra

1. Q và I có thể bằng nhau mà cơ sở vẫn chưa biết BT-M đã chuyển bao nhiêu không? Vì sao?
2. Khi nào “0” là dữ kiện hợp lệ, và khi nào phải hiển thị “chưa xác định” ở cột đã nhận từ BT-M?
3. Vì sao chênh lệch B − N âm chưa đủ để tự tạo sự kiện hoàn mô phỏng?
4. Gộp hồ sơ người bệnh sau phê duyệt có tự làm tăng N hoặc hợp nhất mọi lượt của hai mã hồ sơ không?
5. Nếu KQ-A/v2 thay KQ-A/v1, điều gì phải được giữ để giải thích một bản đề nghị đã khóa tham chiếu v1?
6. Vì sao cùng nhìn thấy chênh lệch 100 ở Q − I và B − N không cho phép gộp hai chỉ tiêu thành một cột?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Có.** Q là đề xuất và I là trách nhiệm xác nhận; cả hai không phải sổ nhận/hoàn BT-M. Cần dữ kiện xác nhận riêng của BT-M mới xác định được số đã nhận và phần còn lại.
2. **0 chỉ hợp lệ khi sổ tương ứng đầy đủ, đúng phạm vi và mốc chốt, xác nhận không có phát sinh phù hợp.** Không có sổ BT-M là thiếu căn cứ, phải ghi chưa xác định; không lấy sổ người bệnh bù vào.
3. **Số âm chỉ chỉ ra nhận ròng vượt phân bổ đang dùng.** Cần kiểm tra phạm vi, phiên bản, phân bổ và căn cứ xử lý; dự kiến hoàn chưa phải sự kiện hoàn đã xác nhận. Nếu tự tạo hoàn thì hệ thống ghi một sự kiện chưa xảy ra trong mô hình.
4. **Không.** Gộp định danh chỉ cập nhật liên kết có kiểm soát; phải giữ mã cũ, quyết định duyệt và mã nguồn nhận/hoàn. Lượt độc lập vẫn tách biệt, một sự kiện qua nhiều liên kết chỉ được tính một lần.
5. **Giữ cả hai phiên bản kết quả, quan hệ thay thế, người xác nhận và tham chiếu v1 của bản đề nghị đã khóa.** Sau đó rà soát tác động nghiệp vụ theo quyền; không sửa ngầm tham chiếu cũ, tự tạo dịch vụ mới hoặc suy diễn nội dung lâm sàng.
6. **Hai phép trừ có ý nghĩa và nguồn khác nhau.** Q − I so đề nghị với trách nhiệm của BT-M; B − N so trách nhiệm người bệnh với nhận ròng của người bệnh. Bằng số chỉ là tình cờ tại một mốc, không chứng minh chung đối tượng hoặc cùng sự kiện.

</details>

## Checklist trước khi xuất bản

- [ ] Gắn mỗi giá trị với một loại rõ ràng: L, Q, B/I/K/G hoặc R/F/N; không dùng nhãn “đã thanh toán” chung.
- [ ] Mỗi giá trị có đối tượng giả lập, phạm vi dòng/lượt, mã nguồn, phiên bản, trạng thái xác nhận và mốc chốt.
- [ ] Chỉ kiểm tra L = B + I + K + G khi toàn phạm vi đã phân bổ đầy đủ, không ép phần còn chờ vào B.
- [ ] Chỉ tính B − N sau khi kiểm chứng đủ bốn điều kiện tại mục 4; kiểm thử tình huống thiếu một điều kiện trả về lý do chưa tính.
- [ ] Tách sổ người bệnh khỏi sổ BT-M; không biến thiếu sổ BT-M thành đã nhận 0 hoặc còn thiếu toàn bộ I.
- [ ] Kiểm thử nhận có tổng cấp lượt nhưng thiếu phân bổ dòng: không kết luận từng dòng đã cân.
- [ ] Nhập lặp cùng NHAN-M hoặc HOAN-M không đổi tổng; gộp hồ sơ sau phê duyệt không nhân đôi sự kiện hoặc nhập các lượt độc lập làm một.
- [ ] Hủy DONG-B giữ dòng điều chỉnh liên kết gốc; hoàn còn chờ không tăng F; hoàn xác nhận không bị trừ hai lần.
- [ ] Tái hiện được cả T2 và T3b bằng đúng phiên bản; có cảnh báo khi hủy đã xác nhận nhưng phân bổ mới còn chờ.
- [ ] Lưu quan hệ KQ-A/v2 thay v1 và tham chiếu kết quả của đề nghị đã khóa; không tự sinh nhận/hoàn khi kết quả đổi.
- [ ] Kiểm thử vai trò chỉ đọc/ghi nhận không sửa được Q/B/I ngoài quyền; màn hình không lộ nội dung kết quả không cần thiết.
- [ ] Mọi số chỉ là điểm mô phỏng không quy đổi; không chứa dữ liệu cá nhân thật, điều khoản thật, biểu mẫu gửi thật hoặc chỉ dẫn thu/hoàn, tư vấn chuyên môn.

## Kết luận

Một thiết kế đối chiếu tốt giữ đồng thời ba sự thật: **cơ sở đã đề nghị gì, trách nhiệm đã được xác nhận ra sao và đã có những sự kiện nhận/hoàn mô phỏng nào**. Khi thiếu một trong các căn cứ cần thiết, “chưa xác định” là kết quả đúng, không phải lỗi cần lấp bằng số 0. Mọi kết luận phải truy được về đối tượng, phiên bản, mốc dữ liệu và quyền xác nhận tương ứng.

## Tài liệu tham khảo

Các nguồn sau chỉ dùng tra cứu cách phân tách khái niệm dữ liệu, không áp dụng điều khoản, xác định trách nhiệm thật hay lập/gửi hồ sơ thật. Công thức điểm và quy tắc xác nhận trong bài là mô hình học tập riêng, không tuyên bố tương thích triển khai FHIR.

1. [HL7 FHIR R4 (v4.0.1) – Claim, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/claim.html). Tra cứu vai trò của yêu cầu xem xét và mục đích sử dụng; giúp tránh coi phần đề nghị là kết quả xác nhận hoặc số đã nhận.
2. [HL7 FHIR R4 (v4.0.1) – ClaimResponse, Scope and Usage](https://hl7.org/fhir/R4/claimresponse.html). Tra cứu phản hồi xử lý và quan hệ với mục đích yêu cầu; dùng phân biệt phản hồi xác nhận với bằng chứng đã nhận.
3. [HL7 FHIR R4 (v4.0.1) – PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html). Tra cứu liên kết khoản thanh toán với các mục được đối chiếu và lưu ý ClaimResponse không chứng minh thanh toán đã xảy ra; dùng làm căn cứ khái niệm cho việc tách sổ nhận khỏi phân bổ trong bài.
