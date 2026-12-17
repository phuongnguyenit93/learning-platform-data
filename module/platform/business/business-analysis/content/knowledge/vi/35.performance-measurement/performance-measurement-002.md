# Phân biệt chỉ số đầu vào, đầu ra, kết quả và tác động

## 1. Mục tiêu của bài học

Một dự án có thể dùng hết ngân sách, hoàn thành chức năng và xử lý nhiều hồ sơ hơn nhưng người dùng vẫn chờ lâu, phiếu vẫn sai cấp hoặc công việc phía sau vẫn bị chậm. Ngược lại, một kết quả vận hành tốt lên chưa chắc do dự án: lưu lượng có thể giảm hoặc đơn vị đã bổ sung người xử lý. Cần biết mỗi chỉ số đang trả lời câu hỏi nào và còn thiếu mắt xích nào để kết luận về giá trị.

Bài học phân biệt **nguồn lực được đưa vào, sản phẩm/dịch vụ được tạo ra, thay đổi trực tiếp trong công việc và ảnh hưởng ở cấp rộng hơn**. Trong phân tích nghiệp vụ, cách phân biệt này giúp nối nhu cầu với yêu cầu, nghiệm thu và đánh giá sau thay đổi, thay vì dừng ở số chức năng đã bàn giao.

Sau bài này, người học có thể:

- Phân loại chỉ số theo vị trí trong chuỗi tạo kết quả, với phạm vi can thiệp được nêu rõ.
- Tách hoạt động khỏi nguồn lực/đầu ra và tách dữ liệu đầu vào của API khỏi chỉ số đầu vào của một thay đổi.
- Xây dựng chuỗi giả thuyết từ thay đổi giải pháp tới kết quả nghiệp vụ và tác động mong đợi.
- Đặt định nghĩa, tập đo, nguồn, mốc và giới hạn cho chỉ số chờ/sai cấp trong ca phiếu.
- Nhận ra số lượng đầu ra, UAT đạt hoặc chênh lệch trước–sau chưa tự chứng minh tác động do giải pháp.
- Chọn một bộ đo cân bằng, giữ điều kiện đúng nghiệp vụ, phần chưa biết và ảnh hưởng ngoài dự kiến.

Mọi con số, mã, mốc, tên giải pháp, cách đo và ngưỡng bổ sung trong bài là **giả lập hoặc đề xuất**. Chúng không là baseline, kết quả hay mục tiêu đã được xác nhận của tổ chức. Quy tắc/dữ kiện nguồn được nêu tại từng ca. Các bộ dữ liệu độc lập không cộng chung; bài không thu thập dữ liệu hoặc thực hiện giao dịch thật.

## 2. Bốn cấp chỉ số trong một chuỗi có phạm vi

### 2.1. Định nghĩa và câu hỏi quản lý

Trong cách dùng của bài:

| Cấp | Câu hỏi | Nội dung được đo | Ví dụ cho một thay đổi luồng phiếu |
|---|---|---|---|
| Đầu vào — input | đã có/đã dùng những nguồn lực gì? | tiền, thời gian, nhân lực, hạ tầng, dữ liệu/năng lực được huy động | giờ công thực dùng cho phân tích, cấu hình, kiểm thử và hỗ trợ |
| Đầu ra — output | đã tạo/cung cấp được gì? | sản phẩm, dịch vụ hoặc năng lực bàn giao trực tiếp từ hoạt động | luồng cấu hình đã kiểm chứng, tài liệu/quy tắc có phiên bản, dịch vụ định tuyến được cung cấp |
| Kết quả — outcome | cách làm việc hoặc tình trạng trực tiếp thay đổi ra sao? | thay đổi ở người dùng, quy trình hoặc tổ chức khi dùng đầu ra | phiếu đủ điều kiện ít bị định tuyến sai hơn, thời gian chờ tại cấp giảm |
| Tác động — impact | thay đổi ở cấp rộng hơn/có ý nghĩa chiến lược là gì? | ảnh hưởng cao hơn, có thể lâu dài, tích cực/tiêu cực, dự kiến/ngoài dự kiến | công việc phụ thuộc ít bị trễ do duyệt phiếu; giá trị ròng bền vững nếu được chứng minh |

OECD phân biệt nguồn lực, sản phẩm/dịch vụ, ảnh hưởng ngắn–trung hạn của đầu ra và ảnh hưởng ở cấp cao hơn; tác động có thể tích cực hoặc tiêu cực, trong hoặc ngoài dự kiến. Bài chuyển cách phân biệt đó thành ví dụ BA, không áp một quy định đánh giá phát triển cho mọi doanh nghiệp. Xem [OECD — Managing for sustainable development results](https://www.oecd.org/en/publications/development-co-operation-tips-tools-insights-practices_be69e0cf-en/managing-for-sustainable-development-results_8e326a5d-en.html).

Một “kết quả” trong lời nói chung có thể bao gồm đầu ra, outcome và impact. Vì vậy khi lập hồ sơ, ghi cả tên cấp và nội dung cụ thể. Đừng chỉ đặt cột Result rồi để người đọc đoán đó là số tính năng hay lợi ích đã đạt.

### 2.2. Hoạt động là mắt xích nối, không nên ép vào bốn ô

Nguồn lực được dùng để thực hiện hoạt động; hoạt động tạo đầu ra. Khảo sát, mô hình hóa BPMN/DMN, cấu hình, chạy thử và đào tạo là việc làm. Số cuộc khảo sát hoặc số lần chạy là chỉ báo hoạt động, không tự là số nguồn lực hay kết quả nghiệp vụ.

```mermaid
flowchart LR
    I[Đầu vào: nguồn lực] --> A[Hoạt động: việc thực hiện]
    A --> O[Đầu ra: sản phẩm hoặc dịch vụ]
    O --> R[Kết quả: thay đổi trực tiếp]
    R --> P[Tác động: ảnh hưởng cấp cao hơn]
    X[Giả định và bối cảnh] -.-> A
    X -.-> R
    X -.-> P
```

Mũi tên thể hiện quan hệ **được kỳ vọng và cần kiểm chứng**, chưa là bằng chứng nhân quả. Có thể có nhiều đường tác động, vòng phản hồi và phụ thuộc; sơ đồ gọn giúp làm rõ câu hỏi, không khẳng định thực tế luôn tuyến tính. NIFA mô tả logic model như cách nối đầu tư, hoạt động, đầu ra và kết quả, kèm giả định/yếu tố bên ngoài. Xem [NIFA — Logic Model Planning Process](https://www.nifa.usda.gov/logic-model-planning-process).

Ví dụ: “đã dành 20 giờ để phỏng vấn” đo thời gian nguồn lực; “đã thực hiện 6 buổi phỏng vấn” đo hoạt động; “bộ nhu cầu có nguồn và điểm chưa rõ được bàn giao” là đầu ra. Chưa chỉ số nào trong ba chỉ số đó chứng minh người dùng xử lý phiếu nhanh hơn. Các số 20/6 chỉ là minh họa giả lập.

### 2.3. Input không chỉ là các trường người dùng nhập

Số tiền và mã chứng từ là dữ kiện đầu vào của một quy tắc/API. Chúng chưa tự là **chỉ số đầu vào của dự án/can thiệp**. Với thay đổi luồng phiếu, đầu vào theo chuỗi kết quả có thể là giờ người phân tích, kinh phí hoặc năng lực nguồn xác minh được dành cho thay đổi.

Dữ liệu có thể là một nguồn lực, nhưng phải nói đang đo gì: số bộ dữ liệu đáng tin đã có để thực hiện hoạt động khác với giá trị tiền khai báo của các phiếu. Không gọi tổng tiền trên phiếu là chi phí triển khai hoặc giá trị đã tiết kiệm.

Tương tự, “output” của hàm là giá trị trả về; “output” trong chuỗi đánh giá là sản phẩm/dịch vụ của can thiệp. Một API trả 200 không tự là đầu ra nghiệp vụ hoàn tất, outcome đạt hoặc impact có thật. Phải chốt phạm vi thao tác và nguồn kết quả.

## 3. Phân loại theo câu hỏi và phạm vi, không theo hình thức số

### 3.1. Số lượng, tỷ lệ, thời gian có thể xuất hiện ở nhiều cấp

Chi phí, số người hoặc phần trăm không có cấp cố định. Cần đọc **đối tượng và ý nghĩa**:

| Phát biểu giả lập | Cấp phù hợp trong phạm vi đã nêu | Vì sao |
|---|---|---|
| 120 giờ công được phân bổ cho thay đổi luồng | đầu vào dự kiến | nguồn lực định dùng, chưa phải đã tiêu thụ |
| 95 giờ công đã dùng | đầu vào thực tế | mức tiêu thụ nguồn lực, không tự là hiệu quả tốt/xấu |
| 4 buổi hướng dẫn được tổ chức | hoạt động | việc đã làm |
| bộ hướng dẫn hiện hành đã được cung cấp tới nhóm đích | đầu ra | sản phẩm/dịch vụ hỗ trợ được cung cấp |
| tỷ lệ người tự hoàn thành nhiệm vụ đúng tăng | kết quả học tập/áp dụng của chương trình đã chọn | thay đổi khả năng làm việc, không chỉ tham dự |
| số tác vụ định tuyến được cung cấp trong kỳ | đầu ra của dịch vụ định tuyến | khối lượng dịch vụ, chưa nói đúng cấp hoặc giảm chờ |
| tỷ lệ sai cấp lần đầu giảm sau thay đổi | kết quả vận hành quan sát trong phạm vi cải tiến | thay đổi chất lượng công việc, cần chuẩn và mẫu số |
| công việc mua hàng phụ thuộc ít trễ vì duyệt hơn | tác động kỳ vọng ở cấp cao hơn luồng duyệt | cần nối tới kết quả ngoài luồng và xem yếu tố khác |

Tất cả con số trong bảng là giả lập, không là mục tiêu hay ngưỡng chấp nhận. “Nhiều hơn” không luôn tốt: thêm giờ công có thể cần thiết do phạm vi; thêm tác vụ có thể do lưu lượng hoặc tạo trùng. “Ít hơn” cũng không luôn tốt: giảm giờ hỗ trợ có thể là bỏ sót người cần giúp.

### 3.2. Một ranh giới phải được công bố trước khi phân loại

Nếu can thiệp là **đào tạo**, tài liệu/buổi được cung cấp là đầu ra; khả năng thực hiện đúng nhiệm vụ có thể là kết quả trực tiếp. Nếu can thiệp là **cải tiến toàn dịch vụ xử lý phiếu**, đào tạo là một hoạt động hỗ trợ và thay đổi khả năng chỉ là mắt xích dẫn tới kết quả vận hành.

Với một dịch vụ định tuyến, “tỷ lệ tác vụ đúng cấp trong số tác vụ cung cấp” có thể được dùng như chất lượng đầu ra. Trong bài cải tiến quy trình, thay đổi tỷ lệ sai cấp sau khi áp dụng giải pháp được chọn là outcome vận hành. Không cần tranh luận nhãn bằng mọi giá; cần ghi ranh giới, quan hệ và câu hỏi để người đọc hiểu phép đo hỗ trợ kết luận nào.

Sự linh hoạt này không cho phép đổi tên tùy lúc để báo thành công. Không gọi cùng số chức năng bàn giao là impact khi báo cáo lãnh đạo rồi lại gọi output khi cần giải thích chưa có lợi ích. Nếu thay ranh giới/định nghĩa, lưu bản và lý do; giữ khả năng so sánh hoặc nêu giới hạn.

### 3.3. Không đồng nhất cấp với thời gian hay mức kiểm soát tuyệt đối

Đầu ra thường quan sát gần hoạt động hơn, tác động thường có đường dài/phụ thuộc rộng hơn. Tuy nhiên không có quy tắc mọi số đo trong tháng là output, qua sáu tháng tự thành impact. Một số chức năng vẫn là output dù được đếm cuối năm. Một thay đổi ngoài dự kiến có thể xuất hiện sớm nhưng ở cấp ảnh hưởng rộng.

Nhóm thường can thiệp trực tiếp hơn vào nguồn lực/đầu ra và phải phối hợp nhiều bên hơn để có outcome/impact. Điều đó không có nghĩa đầu ra luôn hoàn toàn kiểm soát được, hoặc vì khó quy tác động nên không ai chịu trách nhiệm theo dõi. Ghi ai thực hiện, ai nhận vận hành/chỉ số và ai ra quyết định khi giả định không đúng.

### 3.4. Các trục phân loại khác không thay bốn cấp

- **Dẫn dắt/kết quả theo thời gian:** một chỉ báo được dùng để dự báo hay xác nhận điều gì? Tỷ lệ chứng từ được xác minh trước định tuyến có thể cảnh báo chất lượng phía sau, nhưng mối liên hệ cần evidence; không phải mọi input đều dự báo tốt.
- **Định lượng/định tính:** số phút chờ và nhận xét có phương pháp về khó khăn công việc đều có thể có ích; phải biết nguồn/cách thu và giới hạn.
- **Kinh tế/hiệu suất/hiệu quả:** dùng nguồn lực ít, tạo đầu ra với chi phí phù hợp và đạt kết quả mong muốn là các câu hỏi khác nhau. Chi phí trên tác vụ không thay tỷ lệ tác vụ đúng hoặc giá trị người dùng nhận.

Một KPI là chỉ số được chọn vì quan trọng với quyết định/mục tiêu, không phải một cấp thứ năm. Một chỉ số ở cấp cao hơn chưa tự đáng tin hơn hoặc đủ thay các điều kiện vận hành cần kiểm soát.

## 4. Xây chuỗi kết quả cho ca phiếu

### 4.1. Nhu cầu và quy tắc nguồn

Tình huống **giả lập**: đơn vị muốn việc duyệt phiếu đúng cấp, giảm phần chờ không cần thiết và có dữ liệu đủ để theo dõi. Giải pháp đề xuất gồm làm rõ nguồn chứng từ, kiểm tra/định tuyến, lưu lịch sử và cách sử dụng/hỗ trợ. Chưa có dữ kiện rằng đơn vị thật đang sai/chờ bao nhiêu hoặc giải pháp đã được triển khai.

Quy tắc nguồn bắt buộc:

1. Trước tiên số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước khi chọn cấp duyệt**.
3. Phiếu tiền hợp lệ và đủ chứng từ: dưới 20000000 đồng trưởng bộ phận; từ 20000000 đồng giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp, với định nghĩa/mốc/tập đo cần làm rõ.

FULL là đã xác minh đủ chứng từ cho đúng bộ/bản, không chỉ đã tải tệp. MISSING là thiếu đã xác nhận; UNKNOWN/lỗi nguồn chưa tự là FULL hoặc MISSING. Giữ chờ xác minh khi chưa biết là **hướng đề xuất cần xác nhận**, không phải cấp duyệt mới do nguồn bài cho sẵn.

Đúng 20000000/FULL phải giám đốc. Không làm tròn hoặc sửa dữ kiện để được đưa cấp khác. Số lượng phiếu được xử lý hoặc tỷ lệ PASS cao không bù vi phạm tiền/chứng từ/cấp bắt buộc.

### 4.2. Một logic model đề xuất

| Mắt xích | Nội dung giả lập/đề xuất | Bằng chứng/chỉ số ứng viên |
|---|---|---|
| Đầu vào | giờ BA/nghiệp vụ/kỹ thuật/QA, kinh phí, môi trường thử và năng lực nguồn chứng từ | giờ phân bổ/thực dùng theo phạm vi, chi phí theo định nghĩa, khả năng nguồn được xác nhận |
| Hoạt động | khảo sát mốc, diễn đạt BPMN/DMN/quy tắc, cấu hình, thử nghiệm, đào tạo/hỗ trợ | hoạt động đã thực hiện và bản/dữ kiện liên quan |
| Đầu ra | quy tắc có nguồn, luồng và hợp đồng được kiểm chứng trong phạm vi, báo cáo/log dùng được, học liệu được cung cấp | thành phần/nhóm đã được bàn giao theo tiêu chí, phạm vi đã dùng được, số dịch vụ cung cấp |
| Kết quả trực tiếp | phiếu được tiếp nhận/định tuyến đúng điều kiện, giảm sai cấp/sửa lại, chờ tại cấp được rút ngắn nếu điều kiện vận hành cho phép | tỷ lệ sai cấp lần đầu, vi phạm điều kiện trước, chờ hoàn tất/tuổi mở, công sức xử lý lại được xác nhận |
| Tác động kỳ vọng | công việc phụ thuộc ít bị gián đoạn vì phiếu; giá trị bền vững với tổng chi phí/chất lượng và nhóm người dùng phù hợp | chỉ số công việc phụ thuộc có liên kết nguyên nhân, chi phí/lợi ích được xác minh, bằng chứng theo dõi dài hơn khi cần |

“Luồng được triển khai” khác “luồng đã có bằng chứng đúng”. Output có thể cần tiêu chí chất lượng/khả năng dùng, không chỉ một file hoặc một lần deploy. Dù mọi đầu ra đạt nghiệm thu, outcome vẫn còn phụ thuộc lưu lượng, người xử lý, quyền, dữ liệu và cách áp dụng.

### 4.3. Viết giả định tại từng mũi tên

| Quan hệ kỳ vọng | Điều phải đúng để quan hệ có cơ sở | Dấu hiệu cần kiểm tra |
|---|---|---|
| nguồn lực → hoạt động/đầu ra | có người/năng lực/quyền và nguồn đủ nghĩa, không chỉ giờ trên kế hoạch | nguồn hasAttachment nhưng không xác minh đủ; môi trường không phản ánh phạm vi |
| luồng đúng → sai cấp giảm | dữ kiện/bản đúng, mọi kênh liên quan dùng điều kiện và tác vụ thực khớp | API nộp mới đúng nhưng dữ liệu nạp bypass điều kiện |
| đúng cấp → chờ giảm | tác vụ tới đúng người có khả năng nhận; nút thắt không chỉ nằm ở nơi khác | chờ xác minh giảm nhưng hàng đợi giám đốc tăng |
| chờ giảm → công việc phụ thuộc tốt hơn | duyệt phiếu là nguyên nhân có ý nghĩa, phần sau đủ năng lực và quyết định đạt chất lượng | vẫn trễ do nhà cung cấp, thiếu hàng hoặc lập kế hoạch |
| thay đổi → giá trị ròng | phần lợi ích có thật, không chuyển gánh nặng hoặc phát sinh chi phí/lỗi lớn hơn | người gửi phải làm thêm, hỗ trợ tăng, phát sinh sai quyền |

Không đặt các giả định này như sự thật đã được chứng minh. Ghi câu hỏi/bằng chứng cần thu và người có trách nhiệm khi giả định không đúng. Một sơ đồ có đủ ô bốn cấp chưa đủ để kết luận giải pháp tạo giá trị.

## 5. Đặc tả chỉ số trước khi thu hoặc tính

### 5.1. Cấp chỉ số chưa đủ thay một định nghĩa đo

Một tên như “tỷ lệ thành công” không cho biết đang đếm API, tác vụ hay quyết định. Một dòng thẻ chỉ số **đề xuất** cần có:

```text
Mã/bản, tên và cấp trong chuỗi có phạm vi:
Mục tiêu/câu hỏi quyết định; chiều mong muốn và điều kiện không được vi phạm:
Đối tượng/grain và khóa: hồ sơ, lần nộp, ý định, tác vụ hay lần nhận?
Tử số/mẫu số hoặc đại lượng, đơn vị và cách tính:
Điều kiện vào/ra tập, nhóm phân tích và kỳ/cohort:
Mốc bắt đầu/kết thúc/cắt báo cáo, múi giờ và loại lịch:
Nguồn, trường/sự kiện, ánh xạ/phiên bản và bằng chứng đối soát:
Cách giữ thiếu/không hợp lệ/chưa biết, số ca và độ bao phủ:
Baseline, mục tiêu đề xuất/đã được xác nhận và mốc xem lại:
Người tạo dữ liệu, người sở hữu chỉ số/nghiệp vụ và người nhận hành động:
Giới hạn kết luận, yếu tố khác và thay đổi định nghĩa:
```

Baseline là mức tham chiếu có nguồn/tập/thời điểm/định nghĩa, không là con số muốn đạt. Target là mục tiêu được đề xuất hoặc được đúng người xác nhận, không tự thành dữ kiện thực. Actual là phần đã quan sát. Nếu chưa có baseline/target, ghi chưa có và việc xác minh; không điền số giả của bài vào dashboard thực.

Mục tiêu “chờ giảm” chưa đủ nếu định nghĩa hoặc phạm vi thay đổi. Cần biết đang đo phần công việc nào và điều kiện chất lượng/quyền đi kèm. Không tự đặt SLA hoặc ngưỡng chấp nhận dựa vào một ví dụ.

### 5.2. Ví dụ thẻ chờ tại cấp

**MET-WAIT@0.1 — định nghĩa đề xuất:**

```text
Phạm vi: kết quả vận hành của thay đổi luồng duyệt phiếu
Đối tượng: một tác vụ/lần vào hàng đợi cấp duyệt được liên kết hồ sơ
Chờ đã kết thúc = mốc bắt đầu xử lý − mốc vào hàng đợi
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi,
                     khi đã xác nhận tác vụ vẫn còn chờ
```

Vào hàng đợi ở sau tiền hợp lệ/FULL và tác vụ đã được ghi; bắt đầu xử lý khác phê duyệt xong. Đề xuất đo thời gian trôi qua cùng múi giờ cho ví dụ. Nếu cần giờ làm việc/ngày nghỉ hoặc chờ xác minh/chờ bổ sung, xác nhận lịch và định nghĩa riêng; không âm thầm trừ giờ rồi giữ cùng tên.

Bộ **giả lập độc lập**, cùng ngày/múi giờ:

| Ca | Dữ kiện | Đại lượng tính được |
|---|---|---|
| W1 | vào 08:00, bắt đầu 08:30 | chờ đã kết thúc 30 phút |
| W2 | vào 08:10, xác nhận vẫn chờ lúc 11:00 | tuổi mở 170 phút; chưa có chờ đã kết thúc |
| W3 | thiếu mốc bắt đầu, trạng thái chưa rõ | chưa xác định được hai đại lượng theo định nghĩa này |

Không gán W2 bằng 0 để giảm trung bình chờ kết thúc; cũng không lấy 170 và 30 làm cùng đại lượng. W3 không tự là đang mở. Nếu chỉ báo trung bình chờ kết thúc của phần quan sát này thì là 30 phút trên đúng một ca W1, phải báo thêm W2 còn chờ/W3 chưa biết; chưa đại diện cả ba hoặc toàn hệ thống.

Khi có nhiều ca, có thể chọn trung bình, trung vị/phân vị và tuổi tồn tùy câu hỏi; ghi cách tính, tập ca và phần còn mở. Chỉ đo hồ sơ đã kết thúc có thể bỏ nhóm chờ lâu chưa bắt đầu. Không lấy một số trung bình tốt lên để bỏ qua backlog hoặc nhóm bị chờ nhiều.

Nguồn mốc có thể ở hệ thống tác vụ; thời điểm UI nhận API thành công không tự là mốc vào hàng đợi. Nếu chuyển hệ thống, giữ mốc gốc và liên kết task/lần; ngày nạp không tự bắt đầu lại chờ. Mốc âm/mâu thuẫn cần kiểm tra nguồn/đơn vị/chất lượng, không lấy trị tuyệt đối hoặc đặt 0 cho đẹp.

### 5.3. Ví dụ thẻ sai cấp lần đầu

**MET-ROUTE@0.1 — định nghĩa đề xuất:**

```text
Tập đủ điều kiện: tiền là số nguyên dương và FULL đã xác minh,
                  có hành vi định tuyến lần đầu trong phạm vi kỳ đã chọn
Sai cấp lần đầu = số phiếu đủ điều kiện có cấp thực lần đầu sai theo nguồn
                 / số phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Cấp kỳ vọng phải từ nguồn nghiệp vụ đúng và cùng dữ kiện/bản; cấp thực cần bằng chứng tác vụ/người nhận tại nơi thực thi. Cấp dự kiến trong payload chưa đủ nếu tác vụ thật ở cấp khác. Đúng 20000000/FULL là giám đốc, không sửa expected thành trưởng bộ phận để ca đạt.

Tập **hoàn toàn giả lập**, độc lập với W1–W3: 10 phiếu đủ điều kiện, 9 đủ log cấp đầu để xác định đúng/sai, gồm 8 đúng và 1 sai; 1 chưa xác nhận cấp thực.

```text
Sai cấp quan sát được = 1/9 × 100% ≈ 11.11%
Bao phủ log cấp đầu = 9/10 × 100% = 90%
Tỷ lệ sai cấp toàn 10 = chưa xác định từ bằng chứng này
```

Không dùng 1/10 như ca thiếu log chắc đúng. Hai bên đều không biết cấp không tự là khớp. 90% là kết quả bao phủ, không là ngưỡng chấp nhận đã được nguồn cho; log đầy đủ cũng chưa chứng minh log đúng nghĩa. Mẫu số 0 không tự là 0% sai.

Sửa cấp sau không xóa sai đầu. Nếu dữ kiện đổi hợp lệ, giữ bản/lịch sử để phân biệt đổi cấp đúng do dữ kiện mới với sửa cấp sai trên cùng dữ kiện. Phiếu tiền sai/MISSING mà vẫn chọn cấp là **vi phạm điều kiện tiếp nhận riêng** cần ghi nhận dù ngoài mẫu số đủ điều kiện này. Người ngoài phạm vi quyết định được là vấn đề quyền riêng dù định tuyến đúng cấp.

### 5.4. Chất lượng dữ liệu là điều kiện diễn giải

Độ bao phủ log, ánh xạ đúng hoặc số dòng lỗi thường là chỉ số chất lượng/khả năng quan sát, hỗ trợ các cấp trong chuỗi. Không cần ép nó thành impact. Một dự án chuyên cải thiện khả năng quan sát có thể coi thay đổi độ bao phủ đáng tin là kết quả trực tiếp; vẫn cần phạm vi và chất lượng nghĩa.

Tách receipt, ý định, hồ sơ, tác vụ và quyết định. Một ý định gửi lại có nhiều receipts nhưng không được tạo nhiều tác động ngoài hợp đồng. Nếu join bảng lịch sử/tác vụ nhiều dòng chỉ bằng caseId, có thể nhân dòng và sai mẫu số/tổng tiền; chuẩn hóa theo grain/khóa có nguồn trước khi tổng hợp. Không dùng DISTINCT hoặc SUM(DISTINCT amount) để chữa mù: hai giao dịch khác hợp lệ có thể cùng tiền.

Giữ phần thiếu/không hợp lệ/chưa biết và lý do, không âm thầm loại rồi báo tỷ lệ trên phần còn lại như toàn tập. Trước–sau cùng tên chỉ số nhưng khác bộ lọc/mốc/nguồn không tự so được. Lưu bản định nghĩa; tính lại lịch sử từ nguồn tin cậy khi có thể, nếu không thì nêu giới hạn thay vì tự tạo dữ kiện.

## 6. Từ số đo tới kết luận: không nhảy qua các mắt xích

### 6.1. Đầu ra đạt chưa tự là kết quả đạt

Các phát biểu **giả lập**:

| Có bằng chứng | Có thể kết luận | Chưa đủ kết luận |
|---|---|---|
| ba thành phần đã bàn giao theo tiêu chí bản thử | đầu ra trong phạm vi có bằng chứng | chờ đã giảm ngoài vận hành hoặc người dùng đã áp dụng |
| 500 phiếu được tiếp nhận trong kỳ | khối lượng tiếp nhận theo grain/nguồn đó | 500 phiếu đúng điều kiện, đúng cấp hoặc đã được duyệt |
| UAT 12/12 ca đạt | đáp ứng các ca/điều kiện/bản đã thử | mọi dữ liệu chuyển/tải/phạm vi sản xuất đều đạt hoặc impact đã có |
| toàn bộ người trong danh sách dự đào tạo | độ bao phủ tham dự trên danh sách | họ tự thực hiện được hoặc hành vi vận hành đã thay đổi |
| một báo cáo sai cấp được tạo | có sản phẩm báo cáo theo phạm vi | số liệu đúng, nguồn đủ hoặc sai cấp đã giảm |

Số đầu ra vẫn hữu ích: nếu chưa có năng lực đúng/khả năng dùng, outcome khó xuất hiện. Vấn đề là dùng nó đúng câu hỏi, không coi mọi chỉ số đầu ra là vô ích hoặc mặc định chúng đã là lợi ích cuối.

### 6.2. Chênh lệch quan sát khác phần thay đổi do giải pháp

Bộ **giả lập độc lập**: kỳ tham chiếu có 100 phiếu đủ điều kiện và đủ log, 5 sai cấp đầu; kỳ sau có 100 phiếu đủ điều kiện và đủ log, 2 sai. Theo cùng định nghĩa:

```text
Kỳ tham chiếu: 5/100 = 5%
Kỳ sau: 2/100 = 2%
Chênh: giảm 3 điểm phần trăm
Giảm tương đối so với mức tham chiếu: (5% − 2%)/5% = 60%
```

Có thể ghi “tỷ lệ quan sát giảm từ 5% xuống 2% trên hai tập này”. Không gọi giảm 3% khi muốn nói 3 điểm phần trăm, hoặc nói giảm 60 điểm phần trăm. Hai lỗi kỳ sau vẫn cần xác minh/khắc phục theo điều kiện bắt buộc; mức giảm không cho phép sai thẩm quyền còn lại.

Chưa có dữ kiện về cơ cấu tiền/chứng từ, người xử lý, lưu lượng, kênh, cấu hình hoặc thay đổi khác trong hai kỳ. Vì vậy chưa thể nói giải pháp **gây ra toàn bộ** mức giảm hoặc tạo lợi ích tài chính cụ thể. Cùng mẫu số không tự làm hai nhóm tương đương về mọi yếu tố.

CDC phân biệt theo dõi kết quả với đánh giá tác động nhân quả, trong đó cần xem kết quả so với điều kiện nếu can thiệp không xảy ra. Bài chỉ dùng nguyên tắc này để giới hạn kết luận; không áp thiết kế đánh giá y tế cho luồng phiếu. Xem [CDC Program Evaluation Framework 2024](https://www.cdc.gov/mmwr/volumes/73/rr/rr7306a1.htm).

### 6.3. Chọn bằng chứng phù hợp mức khẳng định

- Muốn biết **đã bàn giao gì**: tiêu chí đầu ra, phiên bản và bằng chứng nhận/sử dụng trong phạm vi.
- Muốn biết **công việc hiện thay đổi ra sao**: log/tác động thực, định nghĩa nhất quán, tập đo/độ bao phủ, dữ liệu trước–sau hoặc chuỗi thời gian thích hợp.
- Muốn nói **thay đổi do giải pháp**: thiết kế so sánh và bằng chứng giúp loại/xem các giải thích khác; có thể là nhóm so sánh, triển khai theo đợt hoặc phương pháp phù hợp được chuyên môn đánh giá xác nhận. Không tự coi nhóm khác bất kỳ là đối chứng hợp lệ.
- Muốn nói **tác động cấp cao hơn**: nối tới công việc/nhóm được hưởng hoặc chịu tác động, thời gian đủ cho cơ chế kỳ vọng và các yếu tố ngoài luồng; xem ảnh hưởng ngoài dự kiến.

Không phải mọi quyết định cần một thí nghiệm ngẫu nhiên. Chọn cách thu/so bằng chứng tương xứng câu hỏi và rủi ro, ghi giới hạn. Nếu chưa quy được tác động riêng, có thể nêu kết quả quan sát và giả thuyết đóng góp có căn cứ; không dùng chữ “đóng góp” để miễn cần evidence hoặc biến giả thuyết thành kết quả đã đạt.

### 6.4. Tránh biến thời gian rảnh thành tiết kiệm tiền đã hiện thực

Nếu chờ tại cấp giảm, người dùng nhận kết quả sớm hơn; điều đó không tự tương đương giảm số giờ lao động bỏ ra. Một tác vụ chờ 60 phút có thể không dùng 60 phút công sức của người xử lý. Nếu công sức thao tác giảm, vẫn cần biết phần thời gian đó được dùng thế nào và chi phí nào thực sự thay đổi.

Không lấy phút chờ nhân đơn giá nhân số phiếu rồi khẳng định tiền đã tiết kiệm. Một ước tính giá trị cần định nghĩa, nguồn/giả định, chi phí triển khai/vận hành/hỗ trợ và phần tránh tính hai lần; gắn nhãn ước tính khác actual. Chưa có dữ kiện lợi ích/cost phù hợp trong bài để tính lợi ích ròng hoặc ROI thật.

Giá trị có thể là khả năng nhận thêm việc, giảm gián đoạn hoặc chất lượng tốt hơn, không phải mọi lợi ích đều cần ép thành tiền. Cần chỉ số/bằng chứng cho đúng loại giá trị, thay vì đổi tên một output thành impact cho dễ báo cáo.

## 7. Chọn bộ chỉ số cân bằng để dùng trong quyết định

### 7.1. Không chỉ tối ưu số dễ tăng

| Khi chỉ nhìn một số | Cách số có thể đẹp lên nhưng việc xấu đi | Phép kiểm tra bổ sung đề xuất |
|---|---|---|
| số phiếu định tuyến | gửi lại tạo nhiều tác vụ hoặc đưa cả phiếu thiếu chứng từ vào cấp | ý định/tác vụ, điều kiện tiếp nhận, cấp thực và trùng tác động |
| chờ đã kết thúc | bỏ hồ sơ còn mở/đặt lại mốc hoặc chuyển chờ sang khâu khác | tuổi tồn, phần chưa biết, tổng hành trình và mốc gốc |
| tỷ lệ sai cấp | sửa sau ghi đè cấp đầu, bỏ log thiếu hoặc chọn phiếu dễ | lịch sử cấp/dữ kiện, độ bao phủ, cohort và nhóm biên |
| số người được đào tạo | chỉ đếm người tham dự | khả năng tự làm nhiệm vụ đúng, trợ giúp và điều kiện thử |
| chi phí trên tác vụ | tạo nhiều tác vụ làm mẫu số tăng, bỏ chi phí hỗ trợ | tác vụ hợp lệ/ý định, tổng chi phí theo phạm vi và chất lượng |
| ít ticket hỗ trợ | người dùng không tìm được nơi hỏi hoặc bỏ dùng | khả năng tìm hỗ trợ, kết quả công việc, phản hồi có phương pháp |

Các nguy cơ trên là giả lập để thiết kế phép đo, không khẳng định tổ chức đang thao túng số. Chọn chỉ số bổ sung theo phần có thể làm thay đổi quyết định; không cần tạo dashboard mọi thứ chỉ để đủ bốn cấp.

### 7.2. Bộ tối thiểu đề xuất cho thay đổi phiếu

Có thể chọn một phép đo nguồn lực thực dùng theo phạm vi; tình trạng đầu ra được kiểm chứng/nhóm đã sử dụng; chờ kết thúc cùng tuổi mở và độ bao phủ; sai cấp đầu cùng vi phạm điều kiện/quyền; một chỉ báo công việc phụ thuộc nếu có nhu cầu/bằng chứng. Với mỗi chỉ số, có người sở hữu và hành động khi không đạt.

Giữ điều kiện đúng nghiệp vụ như tiền/chứng từ/cấp và tác động không lặp bên cạnh kết quả tốc độ. Giảm chờ không cho phép bỏ xác minh hoặc duyệt sai thẩm quyền. Người có trách nhiệm cần xem số ca và chi tiết lỗi bắt buộc, không chỉ điểm tổng hợp.

Phân tích theo nhóm có ý nghĩa như cấp, kênh, bộ dữ kiện/phiên bản, loại phiếu hoặc giai đoạn chuyển, khi có dữ liệu/quyền phù hợp. Tổng tốt lên có thể che một nhóm bị ảnh hưởng xấu; không tự áp định kiến lên người/đơn vị từ một tỷ lệ nhỏ. Giữ độ bao phủ, cỡ tập và giới hạn để tránh suy quá mức.

### 7.3. Dùng kết quả để tìm mắt xích cần xử lý

Đầu ra chưa sẵn: xem nguồn lực, hoạt động, phụ thuộc và chất lượng bàn giao. Đầu ra có nhưng outcome không đổi: xem việc áp dụng, dữ kiện/quyền, cơ chế kỳ vọng và nút thắt khác. Outcome tốt nhưng impact chưa thấy: xem độ trễ kỳ vọng, công việc phụ thuộc, chi phí/ảnh hưởng khác và bằng chứng còn thiếu.

Không mặc định cần thêm tính năng hoặc cắt ngân sách mỗi khi chỉ số không đạt. Cũng không đổ cho người dùng không chịu đổi nếu chưa có evidence. BA liên kết chỉ số với nguồn quy tắc, hành vi và quyết định; chủ nghiệp vụ/vận hành/chỉ số xác nhận phần thuộc họ theo quyền được giao.

## 8. Vận dụng trong các ca độc lập của module

### 8.1. Hoàn tiền: tiền được hoàn không tự là nguồn lực đầu tư hay tác động

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận thành công, expected tổng hoàn 500000, còn 400000. Replay thứ hai không tạo khoản thứ ba. Các khoản hoàn là số nguyên dương; ngưỡng cấp duyệt phiếu 20 triệu không tự áp sang quyền/điều kiện hoàn tiền.

Với can thiệp **đề xuất cải thiện luồng hoàn tiền**, giờ công/kinh phí và năng lực tích hợp là đầu vào; diễn đạt hợp đồng gửi lại, triển khai/kiểm chứng và hướng dẫn là hoạt động; luồng/cơ chế theo dõi kết quả đúng và dịch vụ được cung cấp là đầu ra. Giảm tác động lặp, giảm công sức đối soát hoặc khách nhận kết quả đúng có thể là outcome nếu có dữ liệu/định nghĩa. Tác động tới niềm tin, duy trì khách hoặc giá trị kinh doanh là giả thuyết cấp rộng hơn, chưa được chứng minh từ một đơn hàng.

Ba receipts không phải ba ý định/tác động. Đếm số phản hồi thành công có thể làm output trông tăng trong khi tiền sai. Nếu actual ghi thêm 200000, tổng 700000/còn 200000 là tác động ngoài ý định, không là “giá trị hoàn được nhiều hơn”. Phải nhìn giao dịch nguồn/khóa/trạng thái, không chỉ màn hình còn 400000.

500000 là giá trị hoàn của bộ dữ kiện, không tự là chi phí triển khai, tiền tiết kiệm hoặc impact. Cùng tiền không tự là trùng; cùng mã khác nội dung cần hợp đồng. Nguồn đã hoàn nhưng bên gọi chưa biết cần tra/đối soát cùng ý định trước retry; chưa xác nhận khoản chờ thì không cộng như thành công. Bài không hoàn tiền thật.

### 8.2. Fit-Gap: hai CRM và lợi ích còn phải kiểm chứng

Ca Fit-Gap so sánh **đúng hai phương án CRM**, giả lập CRM-A/CRM-B. Với hoạt động đánh giá, giờ chuyên gia/môi trường thử là đầu vào; khảo sát/thử/đối chiếu là hoạt động; bảng Fit-Gap có tiêu chí/nguồn/phiên bản/evidence là đầu ra. “Đã so sánh hai phương án” chưa tự là cải thiện công việc khi dùng CRM.

Nếu chọn và triển khai sau này, việc người dùng thực hiện hành trình ít sửa lại hơn hoặc dữ liệu nhất quán hơn có thể là outcome trong phạm vi can thiệp được định nghĩa. Tăng doanh thu/giá trị khách hàng là giả thuyết tác động rộng hơn, không được suy từ số tính năng fit hoặc số buổi demo. Phân biệt kết quả của **quy trình đánh giá** với kết quả **vận hành CRM sau áp dụng**.

Prototype/mock nhóm dựng chưa chứng minh khả năng sản phẩm/cấu hình thật. Cần cùng tiêu chí và mức bằng chứng cho cả hai; không đổi nhu cầu theo bên ưa thích. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn thắng hoặc tính lợi ích ròng. Các số của ca hoàn tiền không chuyển sang CRM để tạo giá trị minh họa chung.

### 8.3. Nhà cung cấp: ba hồ sơ riêng, đầu ra nhiều không thay điều kiện đúng

Có **ba hồ sơ độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này. Giá/điểm không bù điều kiện chưa chứng minh.

Giờ đánh giá/nguồn bằng chứng là đầu vào; kiểm tra điều kiện/chấm là hoạt động; hồ sơ đánh giá có truy vết là đầu ra. Ba hồ sơ được nhận, hai đủ điều kiện, hai được chấm có thể hoàn toàn đúng theo bộ dữ kiện. Không đặt mục tiêu tăng số hồ sơ được chấm rồi bỏ điều kiện để đạt sản lượng.

Một quy trình đánh giá có thể hướng tới lựa chọn có căn cứ và ít phải xử lý lại; đó là outcome cần định nghĩa/bằng chứng theo phạm vi. Hiệu quả thực tế của nhà cung cấp sau ký kết/sử dụng là câu hỏi khác; nhận hồ sơ hoặc có bảng điểm chưa chứng minh tác động đó. Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3.

Nếu được phép bổ sung/xét lại, giữ nguồn/bằng chứng/kết luận/phiên bản từng lần, không viết quá khứ như NCC-2 đủ từ đầu hoặc khẳng định mãi mãi không đáp ứng. Không dùng hồ sơ/điểm CRM thay dữ kiện ba hồ sơ này.

### 8.4. API giao hàng: khối lượng truyền khác kết quả nghiệp vụ

Đối soát theo mã vận đơn/mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1→E2→E3 cho WB001; nhận E1,E3,E3,E2. Có bốn receipts và ba cặp khóa duy nhất; E3 trùng, E2 tới muộn; cuối chuỗi E2 đã có. Thứ tự nghiệp vụ là dữ kiện nguồn, không suy từ chữ mã hoặc mạng nhận.

Trong một thay đổi tích hợp, năng lực hệ thống/giờ kỹ thuật là đầu vào; cấu hình/thử/đối soát là hoạt động; luồng và dịch vụ nhận/xử lý có thể kiểm chứng là đầu ra. Receipt count là chỉ số khối lượng truyền nếu chọn ranh giới đó, chưa tự là outcome thành công. Trạng thái nhất quán theo hợp đồng, tránh tác động lặp và giảm việc sửa thủ công có thể là kết quả vận hành cần đo.

Chất lượng phục vụ hoặc giảm gián đoạn công việc phía sau là giả thuyết rộng hơn, không suy từ ba cặp khóa đã có. Đề chưa cho nghĩa trạng thái cụ thể/chính sách thông báo, không tự gán E3 là Đã giao hoặc thêm quy tắc một thông báo từ tình huống khác.

Không để E2 cũ làm lùi vì tới sau E3; cùng khóa khác nội dung cần xử lý xung đột theo hợp đồng. Đã thấy khóa chưa tự là đã xử lý xong; bản trùng phải nối cùng công việc để tra/tiếp tục khi cần, không tạo thêm tác động. Chưa thấy E2 ngay sau E3 chưa đủ gọi thất lạc: cần tập kỳ vọng, mốc/hạn và đối soát hai bên. eventId rỗng trong một bản nhận là lỗi dữ liệu khác sự kiện không tới. API thành công theo phạm vi lời hứa chưa tự là nghiệp vụ hoàn tất; bài không replay thật.

## 9. Bài tập thực hành

Dùng dữ liệu giả lập và làm trước khi xem phần tự đối chiếu. Chỉ lập bảng/logic model/thẻ chỉ số, không thu thập hoặc sửa dữ liệu thật. Với mỗi phân loại, ghi can thiệp/phạm vi và lý do; nếu thiếu bối cảnh, nêu điều cần làm rõ thay vì đoán.

### Bài 1. Phân loại và giới hạn kết luận

Giả định can thiệp là cải tiến luồng phiếu từ tiếp nhận tới định tuyến, kèm hỗ trợ sử dụng và phép đo. Phân loại các phát biểu sau thành đầu vào, hoạt động, đầu ra, outcome, impact kỳ vọng hoặc chỉ báo bổ trợ; giải thích kết luận nào chưa được chứng minh:

1. Đã phân bổ 120 giờ công, thực dùng 95 giờ.
2. Đã thực hiện bốn buổi đào tạo.
3. Bộ quy tắc và luồng cấu hình đã bàn giao theo tiêu chí thử có phiên bản.
4. Có 500 lần nhận API trong kỳ, chưa đối soát số ý định/tác vụ thật.
5. Tỷ lệ sai cấp đầu quan sát giảm theo cùng định nghĩa.
6. Người dùng ít phải chuyển phiếu sai người và thời gian chờ tại cấp giảm.
7. Công việc phụ thuộc sẽ ít trễ hơn, nhưng chưa có dữ liệu liên kết.
8. Log cấp đầu có độ bao phủ 90% trên tập cần đo.
9. Trường amount của API được gọi là input; người soạn muốn đưa tổng amount vào chi phí đầu vào dự án.

Số liệu và phát biểu thay đổi đều giả lập; không coi chúng là kết quả của module thật. Mục 7 là phát biểu dự kiến, chưa actual.

### Bài 2. Nối bốn cấp và giả định

Viết chuỗi cho nhu cầu duyệt đúng cấp/giảm chờ. Chọn ít nhất một nguồn lực, hoạt động, đầu ra, outcome và tác động kỳ vọng. Viết giả định ở hai mũi tên, nguồn evidence cần có và một ảnh hưởng ngoài dự kiến cần xem.

Giữ nguồn: tiền nguyên dương trước; hợp lệ/MISSING trả bổ sung trước cấp; FULL/hợp lệ dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc. Với 0/MISSING, 12000000/MISSING, 19999999/FULL, 20000000/FULL và 12000000/chỉ có tệp/chưa biết đủ, nêu kết quả đúng. Không dùng tốc độ hoặc số phiếu tăng để bù sai điều kiện.

### Bài 3. Thẻ chỉ số và dữ liệu chưa biết

Đề xuất thẻ chờ tại cấp và sai cấp đầu. Dùng tập W1 08:00→08:30; W2 vào 08:10, xác nhận còn chờ lúc 11:00; W3 thiếu mốc bắt đầu và trạng thái chưa rõ. Tập độc lập có 10 phiếu đủ điều kiện, 9 đủ log cấp đầu gồm 8 đúng/1 sai và 1 chưa xác nhận.

Tính đại lượng/tỷ lệ có thể báo, độ bao phủ và phần chưa biết. Có thể lấy trung bình 30 phút cho cả ba, coi W3 mở hoặc lấy 1/10 làm tỷ lệ sai toàn tập không? Nếu sửa cấp sau, có xóa sai đầu không? Phiếu MISSING vẫn định tuyến hoặc sai quyền cần ghi ở đâu?

### Bài 4. Đầu ra cao, outcome chưa rõ

Báo cáo giả lập ghi: “Bàn giao ba thành phần; UAT 12/12 ca đạt; 500 lần nhận API; tất cả người trong danh sách dự học. Vì vậy chờ giảm và tác động kinh doanh đã đạt”. Chưa có dữ liệu vận hành/nhóm ngoài lớp, các bản gửi lại chưa được đối soát.

Viết lại báo cáo theo phần có bằng chứng và phần chưa đủ. Đề xuất phép đo bổ sung và một quyết định kiểm tra mắt xích còn thiếu. Không coi đầu ra là vô ích và không tự điền số lợi ích để hoàn chỉnh bảng.

### Bài 5. Đọc mức giảm và bằng chứng nhân quả

Hai kỳ giả lập độc lập cùng định nghĩa/có đủ log: kỳ tham chiếu 100 phiếu đủ điều kiện/5 sai cấp; kỳ sau 100/2 sai. Tính tỷ lệ, chênh điểm phần trăm và mức giảm tương đối. Viết hai câu: một câu kết luận quan sát có căn cứ; một câu không nên kết luận từ dữ kiện này.

Nêu yếu tố khác cần xem và loại bằng chứng có thể hỗ trợ đánh giá đóng góp/nhân quả. Nếu chờ giảm, có nhân mọi phút chờ với đơn giá để báo tiền tiết kiệm đã hiện thực không? Nếu hai lỗi còn lại vi phạm nguồn, mức giảm có cho phép bỏ qua không?

### Bài 6. Các tình huống độc lập

**a. Hoàn tiền.** Đơn 900000, hai ý định hoàn 300000/200000, yêu cầu thứ hai gửi trùng. Tính expected tổng/còn lại khi đã xác nhận hai khoản. Đề xuất ví dụ đầu vào/đầu ra/outcome/impact kỳ vọng cho thay đổi luồng hoàn; phân biệt receipts, ý định và tác động. Có gọi 500000 là tiền tiết kiệm hoặc ROI không?

**b. Fit-Gap.** Đúng hai CRM-A/CRM-B mới được thử một phần bằng mock/prototype, chưa có dữ liệu đáp ứng/chi phí đủ. Bảng Fit-Gap là gì trong can thiệp đánh giá? Có tự chứng minh công việc khi dùng CRM tốt hơn hoặc chọn được thắng không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập CRM: NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh điều kiện bắt buộc. Có đặt mục tiêu chấm đủ ba bằng cách lấy giá/điểm bù điều kiện không? Chưa điểm/trọng số thì xếp hạng được không? Phân biệt hồ sơ đánh giá hoàn thành với hiệu quả nhà cung cấp sau sử dụng.

**d. API.** Nguồn xác nhận E1→E2→E3/WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất, phân loại trùng/muộn/thiếu cuối. Nêu vì sao tăng receipts không tự là outcome và bằng chứng nào còn thiếu để nói tác động công việc phía sau tốt lên.

## 10. Gợi ý tự đối chiếu

Các gợi ý là hướng giải cho dữ liệu giả lập, không là actual sản phẩm/hoạt động thật. Phân loại có thể khác theo một ranh giới hợp lý được công bố; bằng chứng và giới hạn không được đổi chỉ để làm kết luận đẹp hơn.

### 10.1. Đối chiếu Bài 1

| Mục | Hướng phân loại | Giới hạn |
|---|---|---|
| 1 | đầu vào phân bổ/thực dùng | 95 ít hơn 120 chưa tự là hiệu quả; cần phạm vi/đầu ra/chất lượng |
| 2 | hoạt động | dự học chưa là tự làm đúng hoặc hành vi thay đổi |
| 3 | đầu ra có tiêu chí/phiên bản | chưa chứng minh outcome vận hành/impact |
| 4 | khối lượng truyền ở ranh giới API; có thể là chỉ báo đầu ra dịch vụ tiếp nhận nếu định nghĩa như vậy | chưa là 500 ý định, tác vụ đúng hoặc quyết định hoàn tất |
| 5 | outcome quan sát trong cải tiến luồng; cũng là chất lượng dịch vụ cần giữ | cần tập/mốc/nguồn và bằng chứng đóng góp, không tự nhân quả |
| 6 | outcome trực tiếp được nêu | chỉ được ghi actual khi có phép đo phù hợp, chưa tự tới lợi ích kinh doanh |
| 7 | tác động kỳ vọng cấp công việc phụ thuộc | chưa có evidence nên vẫn là giả thuyết, không báo đã đạt |
| 8 | chỉ báo chất lượng/khả năng quan sát hỗ trợ phép đo | 90% không tự là ngưỡng đạt hoặc mọi log đúng nghĩa |
| 9 | nhầm dữ kiện input của API với nguồn lực can thiệp | tổng amount là giá trị khai báo phiếu, chưa là chi phí dự án |

Cần giữ hoạt động như một mắt xích riêng thay vì ép mọi mục vào bốn loại. Với mục 4/5/8, ghi rõ mục đích và ranh giới để các bên không hiểu khác. Không dùng việc tên gọi có thể phụ thuộc ngữ cảnh làm lý do bỏ định nghĩa.

### 10.2. Đối chiếu Bài 2

Một hướng là nguồn lực BA/nghiệp vụ/kỹ thuật và năng lực nguồn → làm rõ/quy tắc/cấu hình/thử/đào tạo → luồng/quy tắc/log có phiên bản được bàn giao → ít sai cấp/ít sửa lại và chờ phù hợp → công việc phụ thuộc ít trễ hoặc giá trị bền vững nếu được chứng minh. Đây là chuỗi đề xuất, không là tác động thật.

Giả định có thể gồm nguồn xác minh đầy đủ cho đúng bộ/bản, mọi kênh dùng cùng điều kiện và người đúng quyền đủ năng lực nhận; phía sau duyệt không có nút thắt khiến công việc vẫn trễ. Cần ca/tác vụ/log nguồn, dữ liệu áp dụng và nguồn công việc phụ thuộc. Ảnh hưởng ngoài dự kiến có thể là đẩy công sức sang người gửi hoặc tăng chờ xác minh; cần đo thay vì khẳng định đã xảy ra.

0/MISSING xử lý tiền sai trước/chưa cấp. 12000000/MISSING trả bổ sung trước cấp. 19999999/FULL trưởng bộ phận; 20000000/FULL giám đốc. Có tệp/chưa biết đủ chưa là FULL, theo cơ chế xác minh được chốt; chờ xác minh là hướng đề xuất, khác MISSING đã xác nhận. Tốc độ/khối lượng không bù vi phạm những điều kiện này.

### 10.3. Đối chiếu Bài 3

Thẻ cần phạm vi/mục tiêu, grain/khóa, công thức, điều kiện tập/mốc, nguồn/bản, phần thiếu/độ bao phủ và người nhận hành động. Mốc vào hàng đợi khác API thành công, bắt đầu xử lý khác duyệt xong. Giữ mốc gốc/phiên bản, không tự chọn ngày chuyển cho dữ liệu thiếu.

W1 chờ kết thúc 30 phút; W2 tuổi mở 170 phút tại 11:00/chưa có chờ kết thúc; W3 chưa biết. Trung bình chờ kết thúc trên phần có dữ kiện chỉ là 30 phút của một ca W1, không cả ba. Không gán W3 mở/0 hoặc trộn 170 như cùng đại lượng.

Sai cấp quan sát 1/9≈11.11%, bao phủ 9/10=90%, toàn 10 chưa biết. Không điền ca thiếu theo expected. Sửa sau giữ sai đầu; dữ kiện đổi hợp lệ phải có bản/lịch sử. MISSING vẫn định tuyến là vi phạm điều kiện tiếp nhận riêng; sai người có quyền quyết định là lỗi quyền riêng. Hai vấn đề cần hiện trong bộ đo/issue phù hợp dù không nằm trong mẫu số đủ điều kiện này.

### 10.4. Đối chiếu Bài 4

Có thể báo ba thành phần bàn giao và UAT đạt 12/12 trong bản/ca/dữ liệu đã thử, 500 lần nhận tại ranh giới và độ bao phủ tham dự trên danh sách. Chưa có dữ liệu để báo người dùng tự làm đúng, 500 tác vụ hợp lệ, chờ giảm hoặc impact kinh doanh đạt.

Cần kiểm tra ý định/tác động thực và phần replay; quan sát áp dụng ngoài lớp/đúng quyền; định nghĩa chờ/sai cấp/độ bao phủ và dữ liệu vận hành; bằng chứng công việc phụ thuộc nếu muốn đánh giá impact. Quyết định hiện tại có thể là thu đúng phần thiếu và kiểm chứng giả định trước mở rộng hoặc tuyên bố lợi ích, theo phạm vi/quyền đã được giao. Không tự suy có lỗi thật ở mọi phần hoặc yêu cầu làm lại đầu ra đã đủ bằng chứng không liên quan.

Output giúp biết điều kiện/năng lực đã được cung cấp. Outcome/impact giúp trả lời nó tạo thay đổi/giá trị gì. Giữ cả hai, không đổi tên output thành lợi ích để hoàn chỉnh báo cáo.

### 10.5. Đối chiếu Bài 5

Kỳ tham chiếu 5%, kỳ sau 2%, giảm 3 điểm phần trăm, giảm tương đối 60% so mức 5%. Câu có căn cứ: “Tỷ lệ sai cấp quan sát trong hai tập đủ log theo cùng định nghĩa giảm từ 5% xuống 2%.” Câu chưa đủ căn cứ: “Giải pháp gây ra toàn bộ mức giảm 60% và lợi ích tài chính đã được hiện thực.”

Cần xem cơ cấu tiền/chứng từ, kênh/lưu lượng, người xử lý, mùa vụ/quyền, nguồn log và các thay đổi khác. Thiết kế so sánh phù hợp, chuỗi dữ liệu và bằng chứng cơ chế có thể tăng khả năng đánh giá đóng góp; không tự coi bất kỳ nhóm khác là đối chứng tương đương hoặc bắt buộc một loại thí nghiệm cho mọi quyết định.

Chờ giảm không tự là giờ lao động giảm; giờ thao tác giảm không tự là chi phí tiền mặt giảm. Cần nguồn/giả định, cách dùng năng lực và chi phí liên quan; ghi ước tính khác actual và tránh tính lợi ích hai lần. Hai ca sai còn lại vẫn cần giải quyết theo nguồn bắt buộc; tỷ lệ tốt lên không cấp quyền duyệt sai.

### 10.6. Đối chiếu Bài 6

**a.** Tổng hoàn đúng 500000/còn 400000 khi hai khoản đã xác nhận; replay không khoản thứ ba. Giờ/cost/năng lực là đầu vào; luồng/hợp đồng/dịch vụ đã kiểm chứng là đầu ra; tránh tác động trùng/công sức đối soát giảm theo dữ liệu là outcome; niềm tin/giá trị kinh doanh là impact kỳ vọng cần evidence. Ba receipts có thể hai ý định/hai tác động; cùng tiền không tự là trùng. 500000 là giá trị hoàn theo dữ kiện, chưa tiền tiết kiệm/ROI. Màn hình/2xx chưa thay nguồn giao dịch; không hoàn thật.

**b.** Bảng Fit-Gap có nguồn/phiên bản/evidence là đầu ra của quy trình đánh giá hai CRM. Mock/prototype chỉ hỗ trợ phần mô phỏng, chưa năng lực sản phẩm/cấu hình thật hoặc outcome sau áp dụng. Chưa đủ đáp ứng/chi phí thì chưa chọn thắng. Không thay nhu cầu theo bên ưa thích hoặc đưa hồ sơ nhà cung cấp vào làm CRM thứ ba.

**c.** NCC-2 chưa chứng minh đủ phải loại trước chấm; chỉ NCC-1/NCC-3 vào chấm ở lần xét này, giá/điểm không bù điều kiện. Chưa điểm/trọng số thì chưa xếp hai bên. Hoàn thành hồ sơ đánh giá là đầu ra, hiệu quả cung cấp sau sử dụng là câu hỏi khác cần dữ liệu. Bổ sung/xét lại nếu được phép giữ từng lần/bằng chứng, không viết quá khứ như đã đủ. Ca độc lập CRM.

**d.** Bốn receipts/ba cặp khóa duy nhất; E3 trùng, E2 muộn theo nguồn; cuối chuỗi E2 đã tới. Khối lượng nhận có thể tăng do replay, chưa thành công nghiệp vụ. Cần đối soát nhận/sự kiện/xử lý/tác động, ngữ nghĩa trạng thái và công việc phía sau; chưa thấy ngay sau E3 không đủ gọi mất nếu chưa có tập kỳ vọng/mốc/hạn. Đã thấy khóa chưa tự xong; không để E2 cũ làm lùi hoặc cùng khóa khác nội dung bị ghi đè tùy ý. Chưa có nguồn về trạng thái/thông báo cụ thể thì không tự thêm. Tác động công việc phía sau tốt lên vẫn cần nguồn/định nghĩa/bằng chứng liên kết và xem giải thích khác.

## 11. Những lỗi thường gặp khi chọn và diễn giải chỉ số

| Lỗi | Cách sửa |
|---|---|
| Gọi mọi trường API là chỉ số đầu vào dự án | phân biệt dữ kiện xử lý với nguồn lực can thiệp |
| Ép số buổi họp vào đầu ra hoặc kết quả để đủ bốn ô | giữ hoạt động riêng và nói sản phẩm/thay đổi nào cần tạo |
| Chỉ đếm số chức năng, ca PASS hoặc tài liệu | thêm bằng chứng khả năng dùng, kết quả vận hành và giả định tới giá trị |
| Outcome/impact chỉ khác nhau vì qua một mốc tháng | xác định cấp ảnh hưởng, phạm vi can thiệp và đường thay đổi |
| Thay nhãn cùng chỉ số để báo cấp cao hơn | giữ định nghĩa/ranh giới/bản và kết luận được phép |
| Input ít hoặc output nhiều tự là tốt | xét phạm vi, nhu cầu, chất lượng, tác động trùng và nguồn lực thực dùng |
| Tốc độ được bù cho sai tiền/chứng từ/cấp | giữ điều kiện bắt buộc và quan sát tác động thực |
| Chờ mở/thiếu log thành 0 hoặc đúng | báo phần biết/mở/chưa biết, mẫu số và độ bao phủ |
| Sửa cấp sau xóa sai đầu | giữ lịch sử/dữ kiện/bản, phân biệt đổi dữ kiện đúng với sửa lỗi |
| Giảm 5% xuống 2% bị viết giảm 3% hoặc 60 điểm phần trăm | ghi giảm 3 điểm phần trăm, 60% tương đối so mức tham chiếu |
| Trước–sau khác nhau tự là do giải pháp | xem thiết kế so sánh, bối cảnh và bằng chứng cơ chế, giới hạn kết luận |
| Phút chờ giảm tự thành tiền tiết kiệm | phân biệt chờ/công sức/năng lực/chi phí thực và giá trị ước tính |
| Receipts/2xx được đếm như ý định/tác động thành công | chốt grain/khóa và đối soát nơi thực thi |
| Tổng tốt che một nhóm bị ảnh hưởng xấu | phân nhóm có ý nghĩa, giữ cỡ tập/bao phủ và ảnh hưởng ngoài dự kiến |
| Có đủ chỉ số bốn cấp là logic đã được chứng minh | viết giả định/nguồn và kiểm chứng từng liên kết phù hợp |
| Đầu ra đạt nên impact chưa đo được cũng ghi đạt | giữ trạng thái chưa có evidence và kế hoạch theo dõi có người nhận |

Một bộ chỉ số có ích cho biết đã dùng gì, tạo được gì, công việc thay đổi ra sao và ảnh hưởng rộng hơn nào có bằng chứng hoặc còn là giả thuyết. Khi giữ rõ các cấp, phạm vi và giới hạn, BA có thể đề xuất đúng việc cần kiểm chứng hoặc điều chỉnh thay vì để số lượng bàn giao thay câu trả lời về giá trị.
