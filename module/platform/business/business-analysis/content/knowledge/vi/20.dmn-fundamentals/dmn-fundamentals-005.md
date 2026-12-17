# Mô tả quan hệ phụ thuộc thông tin, tri thức và thẩm quyền

Một sơ đồ có ba đường cùng đi vào quyết định “Xác định cấp mục tiêu”: một đường từ số tiền, một đường từ hàm phân cấp, một đường từ chính sách phê duyệt. Nếu dùng cùng một kiểu đường và chỉ ghi “phụ thuộc”, người đọc không biết đâu là dữ liệu của phiếu, đâu là logic được gọi và đâu là nguồn làm căn cứ. Nhầm ba vai trò này có thể khiến một tài liệu chính sách bị coi là chương trình tự chạy hoặc một nhãn giám đốc bị hiểu thành đã kiểm tra quyền người duyệt.

Trong DMN, ba quan hệ giúp mô tả đúng ba câu hỏi: **cần biết thông tin gì, cần gọi tri thức nào và dựa trên nguồn thẩm quyền nào?** Bài học tập trung vào ý nghĩa, hướng kết nối và cách ghi nhận những quan hệ đó. Một sơ đồ đúng cần đi cùng mô tả đầu vào, lời gọi, nguồn và phạm vi; hình vẽ không tự thực hiện các bước nghiệp vụ.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt Information Requirement, Knowledge Requirement và Authority Requirement.
- Chọn đúng loại phần tử ở hai đầu, hướng kết nối và cách đọc một quan hệ.
- Phân biệt đầu vào của một trường hợp, hàm logic tái sử dụng và nguồn căn cứ cho logic.
- Làm rõ một quyết định gọi BKM với tham số nào, thay vì chỉ vẽ đường tri thức.
- Mô tả phụ thuộc trong ví dụ phiếu, giữ thứ tự tiền → chứng từ → cấp ở luồng thực hiện.
- Nhận ra mũi tên bị đảo, thiếu dữ liệu, vòng phụ thuộc thông tin và sự nhầm lẫn giữa thẩm quyền nguồn với quyền hành động.

Tình huống phiếu dùng quy tắc đã được cung cấp. Những mã phần tử, kết quả trung gian, cấu trúc đầu ra và vai trò nguồn bổ sung là **đề xuất học tập**, cần xác nhận nếu chuyển thành đặc tả thực tế. Các sơ đồ Mermaid bên dưới minh họa quan hệ có gắn nhãn, không phải tệp DMN hay bộ ký hiệu DRD chuẩn để chạy trực tiếp.

## 2. Ba quan hệ trả lời ba câu hỏi khác nhau

Một Decision Requirements Graph (DRG) mô tả miền quyết định; Decision Requirements Diagram (DRD) là hình biểu diễn một góc nhìn của đồ thị. DMN phân biệt phụ thuộc thông tin, lời gọi tri thức và nguồn căn cứ. Theo ký pháp chuẩn, thông tin dùng nét liền/đầu mũi tên đặc; tri thức dùng nét đứt/đầu mũi tên rỗng; thẩm quyền dùng nét đứt/đầu tròn đặc. [OMG — DMN 1.5, mục 6.1–6.2.2](https://www.omg.org/spec/DMN/1.5/PDF).

| Quan hệ | Câu hỏi cần trả lời | Cách đọc điển hình | Không có nghĩa |
|---|---|---|---|
| Information Requirement — phụ thuộc thông tin | Để kết luận, quyết định cần giá trị nào? | Số tiền cung cấp thông tin cho quyết định cấp | Bước nhập tiền đã hoàn tất hoặc dữ liệu chắc chắn đúng |
| Knowledge Requirement — phụ thuộc tri thức | Logic của phần tử này gọi hàm/tri thức nào? | BKM phân cấp được quyết định cấp gọi với tham số | Một quy tắc được biết tên nhưng không thực sự được dùng |
| Authority Requirement — phụ thuộc thẩm quyền/căn cứ | Logic phải theo nguồn nào hoặc do ai định nghĩa/quản lý? | Chính sách phân cấp làm căn cứ cho BKM | Người dùng đã đăng nhập đúng quyền, đã ký duyệt hoặc công cụ tự đọc chính sách |

Hướng mũi tên ở trường hợp thông thường đi **từ phần cung cấp tới phần cần nó**. Vì vậy, khi nói “D phụ thuộc vào X”, hình thường là `X → D`, không phải `D → X`. Với tri thức, đầu mũi tên hướng tới nơi gọi vì nó thể hiện phụ thuộc vào kết quả đánh giá hàm, không phải sơ đồ thông điệp gọi hàm rồi trả lời.

Trong các ví dụ của bài, dùng nhãn **I**, **K**, **A** bên cạnh đường để đọc rõ ý nghĩa. Đây là quy ước trình bày của bài, không thay thế ký pháp chuẩn khi tạo mô hình bằng công cụ DMN.

## 3. Nhận diện đúng phần tử trước khi nối

| Phần tử | Vai trò | Ví dụ trong bài |
|---|---|---|
| Input Data | Thông tin đầu vào cho một hoặc nhiều quyết định trong phạm vi mô hình | Số tiền theo đồng, kết quả xác minh chứng từ của phiên bản phiếu |
| Decision | Xác định kết quả cho trường hợp đang xét | Kết quả kiểm tra tiền; trạng thái đủ điều kiện; kết quả phân cấp |
| Business Knowledge Model — BKM | Hàm đóng gói logic có thể gọi với tham số | Hàm phân cấp theo số tiền hợp lệ |
| Knowledge Source | Nguồn căn cứ cho logic hoặc việc quản lý logic | Chính sách phân cấp, chủ chính sách được xác nhận |
| Decision Service | Tập quyết định tái sử dụng có giao diện để gọi | Một dịch vụ quyết định được dùng ở nơi khác, nếu phương án có nhu cầu |

Tài liệu triển khai của Red Hat phân biệt các phần tử và liệt kê các kết nối được phép. Đặc biệt, kết nối tri thức có thể xuất phát từ BKM hoặc Decision Service tới Decision/BKM; kết nối thông tin đi vào Decision. [Red Hat — DMN components and DRD connector rules](https://docs.redhat.com/en/documentation/red_hat_process_automation_manager/7.12/html/developing_decision_services_in_red_hat_process_automation_manager/dmn-con_dmn-models).

Phân loại theo **vai trò trong mô hình**, không chỉ theo tên tệp hoặc người cung cấp:

- Số tiền 20.000.000 đồng là dữ kiện của trường hợp, không phải nguồn thẩm quyền.
- Tài liệu ghi ngưỡng phân cấp là nguồn căn cứ; phần logic đã chuyển thành một hàm là BKM, không phải chính tệp tài liệu đó.
- Kết quả “chứng từ đủ” do một cơ chế ngoài phạm vi tạo ra có thể là Input Data. Nếu mô hình bao gồm quyết định xác định kết quả đó, kết quả đến từ Decision và cần thể hiện phụ thuộc tương ứng.
- Một người có thể là chuyên gia định nghĩa quy tắc, người cung cấp dữ liệu hoặc người duyệt phiếu. Ba vai trò không đồng nghĩa; cần đặt đúng vào từng quan hệ.

Không cần tách mỗi quy tắc thành một BKM. Logic đơn giản có thể nằm ngay trong Decision. Chỉ đưa BKM vào khi muốn mô tả một hàm có giao diện và cách gọi rõ; không thêm biểu tượng chỉ để sơ đồ trông đầy đủ.

## 4. Phụ thuộc thông tin: quyết định cần những giá trị nào?

### 4.1. Hai kết nối cơ bản

```text
Input Data ── Information Requirement ──▶ Decision
Decision A ── Information Requirement ──▶ Decision B
```

Ví dụ:

```text
Số tiền của phiếu ──I──▶ Kết quả kiểm tra tiền
Kết quả kiểm tra tiền ──I──▶ Trạng thái đủ điều kiện
Kết quả xác minh chứng từ ──I──▶ Trạng thái đủ điều kiện
```

Cách đọc cạnh thứ hai: quyết định “Trạng thái đủ điều kiện” cần **kết quả** của quyết định “Kết quả kiểm tra tiền”. Nó không có nghĩa một hồ sơ được giao từ nhân viên này sang nhân viên khác.

Với mỗi cạnh, BA nên ghi giá trị được dùng. “Dữ liệu phiếu → quyết định” có thể quá rộng nếu người đọc không biết quyết định dùng số tiền, đơn vị, trạng thái hay phiên bản nào. Có thể dùng một cấu trúc dữ liệu chung nhưng vẫn cần mô tả trường và ý nghĩa liên quan.

### 4.2. Đầu vào trực tiếp và thông tin truyền qua kết luận trung gian

Giả sử D2 kết luận `ĐỦ_ĐIỀU_KIỆN` từ kết quả tiền và chứng từ. D3 cần D2 để biết có được chọn cấp hay chưa, nhưng vẫn cần **số tiền** để phân biệt dưới hay từ 20 triệu. Chỉ có cạnh `D2 → D3` chưa cung cấp số tiền nếu đầu ra D2 chỉ là một trạng thái.

Có hai cách đặc tả có thể xem xét:

1. D3 trực tiếp cần số tiền và trạng thái từ D2.
2. D2 trả một cấu trúc đã được xác định rõ gồm trạng thái và số tiền/phiên bản, rồi D3 dùng các trường đó.

Bài dùng cách thứ nhất cho dễ thấy. Không vẽ cạnh thừa chỉ vì hai nút liên quan, nhưng không bỏ cạnh đầu vào thật vì nghĩ thông tin “chắc đã đi qua trước đó”. Cần khớp biểu thức của D3 với những giá trị được khai báo là nó cần.

Một kết quả tóm tắt có thể làm mất chi tiết. Nhãn `HỢP_LỆ` không chứa số tiền; nhãn `ĐÚNG_CẤP` không chứa cấp thực tế lần đầu. Mô tả cấu trúc đầu ra là cách tránh suy đoán dữ liệu qua mũi tên.

### 4.3. Phụ thuộc không chứng minh dữ liệu đã sẵn sàng hay đáng tin

Input Data chỉ cho biết mô hình cần thông tin đó trong phạm vi; còn phải xác định nơi cung cấp, kiểu, đơn vị, trạng thái xác minh và mốc thời gian. Cờ “đủ chứng từ” từ phiên bản cũ không tự dùng được cho phiếu đã sửa chứng từ hoặc tiền.

Nên bổ sung cho mỗi đầu vào:

```text
Tên/ý nghĩa và kiểu giá trị:
Nguồn, người/cơ chế chịu trách nhiệm:
Đơn vị, miền hợp lệ và phiên bản:
Khi nào được cung cấp/cập nhật:
Thiếu, chưa rõ hoặc xung đột được biểu diễn thế nào:
Quyết định nào trực tiếp dùng trường nào:
```

Ví dụ tiền là số có phần lẻ vẫn có kiểu số nhưng vi phạm yêu cầu nguyên dương. Chưa có tiền không đồng nghĩa bằng 0. Có tệp không đồng nghĩa chứng từ đã đủ. DRD không tự giải quyết các khác biệt đó.

### 4.4. Không đưa đầu mũi tên requirement vào Input Data

Input Data không phải một quyết định đang chờ được tính trong cùng mô hình. Nếu vẽ “Kết quả tiền → Số tiền” để nói hệ thống cập nhật tiền sau kiểm tra, đó là hành động hoặc chuyển đổi dữ liệu cần mô tả ở nơi phù hợp. Không biến nó thành cạnh phụ thuộc thông tin kết thúc tại Input Data.

Nếu có bước chuẩn hóa tạo giá trị mới, có thể mô hình hóa một quyết định/kết quả riêng và để quyết định khác cần kết quả đó. Cần nói rõ đó là chuẩn hóa được phép, không tự làm tròn tiền lẻ để hợp lệ.

### 4.5. Vòng phụ thuộc thông tin làm mô hình không xác định được đầu vào

DMN yêu cầu các Information Requirement của một DRG hợp lệ tạo đồ thị có hướng không chu trình. Quan hệ tri thức còn phải khớp lời gọi và tham số trong logic; không thể dùng đường nối như chú thích chung. [OMG — DMN 1.5, mục 6.2.2.1–6.2.2.2](https://www.omg.org/spec/DMN/1.5/PDF).

Ví dụ vòng cần sửa:

```text
D2: Đủ điều kiện ──I──▶ D3: Cấp mục tiêu
D3: Cấp mục tiêu ──I──▶ D2: Đủ điều kiện
```

Trong tình huống, điều kiện tiền/chứng từ không cần biết cấp để xác định, nên cạnh thứ hai không có cơ sở. Nếu một bài toán thực sự có bước đánh giá lại theo vòng trong thời gian, cần tách các lần, trạng thái và cơ chế điều phối, không giả làm một chu trình đầu vào đồng thời.

Không suy rộng rằng mọi đường trong mọi loại đồ thị đều mang cùng quy tắc tính toán. Bài đang nói cụ thể về phụ thuộc thông tin và tránh dùng một cạnh chung để che khác biệt ngữ nghĩa.

## 5. Phụ thuộc tri thức: logic nào thực sự được gọi?

### 5.1. BKM là hàm, không phải kết quả đã có của một phiếu

Giả sử đề xuất K1 — “Phân cấp theo tiền” là hàm:

```text
Tên: Phân cấp theo tiền
Tham số: tiềnTheoĐồng
Miền sử dụng: số nguyên dương của phiếu đã đủ điều kiện chọn cấp
Kết quả: trưởng bộ phận nếu tiềnTheoĐồng < 20.000.000;
         giám đốc nếu tiềnTheoĐồng ≥ 20.000.000.
```

Đây là chữ ký và logic bằng lời để phân tích, chưa phải cú pháp FEEL chạy trực tiếp. Hàm không biết phiếu P-01 cho tới khi nơi gọi cung cấp giá trị. Kết quả của một lần gọi với 20.000.000 đồng là giám đốc; bản thân K1 là logic có thể được gọi lại với tham số khác.

Bởi vậy:

```text
K1: Phân cấp theo tiền ──K──▷ D3: Kết quả phân cấp
```

khác với:

```text
D3: Kết quả phân cấp ──I──▶ D4: Đối chiếu cấp thực tế
```

D3 gọi hàm K1; D4 dùng giá trị kết quả của D3. Không dùng cạnh tri thức từ D3 tới D4 chỉ vì cả hai đều có logic nghiệp vụ.

### 5.2. Đường tri thức phải đi cùng ánh xạ tham số

Một mô tả lời gọi đề xuất:

| Thành phần | Nội dung |
|---|---|
| Nơi gọi | Logic của D3 — Kết quả phân cấp |
| Thành phần được gọi | BKM K1 — Phân cấp theo tiền, đúng phiên bản |
| Tham số chính thức của K1 | `tiềnTheoĐồng` |
| Giá trị truyền | Trường số tiền của phiên bản phiếu mà D3 nhận |
| Điều kiện gọi | D2 đã kết luận đủ điều kiện trên cùng phiên bản |
| Kết quả sử dụng | Đưa cấp do K1 trả về vào kết quả D3 |
| Ngoài miền/thiếu dữ liệu | Không suy một cấp mặc định; xử lý trạng thái/lỗi theo hợp đồng cần xác nhận |

Một đường K1 → D3 mà logic D3 không gọi K1 là mô tả không khớp. Tương tự, nếu K1 cần tiền theo đồng nhưng D3 truyền một cấu trúc phiếu không rõ trường nào, đường nối chưa đặc tả đủ.

Đề xuất diễn đạt giả mã của D3:

```text
Nếu D2 là ĐỦ_ĐIỀU_KIỆN:
    gọi K1 với tiềnTheoĐồng = số tiền của phiên bản đang xét;
    trả trạng thái ĐÃ_XÁC_ĐỊNH_CẤP và cấp vừa nhận.
Nếu D2 chưa đủ điều kiện:
    trả trạng thái CHƯA_CHỌN_CẤP và lý do tương ứng;
    không gọi K1 để chọn cấp.
```

Việc trả “chưa chọn cấp” là kết quả đánh giá điều kiện, không phải cấp thứ ba và không phải quyết định từ chối/hủy phiếu. Khi triển khai, cần đặc tả chính xác kiểu, kết quả và điều kiện đánh giá trên công cụ chọn dùng. Giả mã không thay bằng chứng thực thi.

### 5.3. Truyền dữ liệu cho BKM không tạo cạnh thông tin trực tiếp vào BKM

Trong cách mô hình hóa này, D3 nhận số tiền qua Information Requirement và truyền nó khi gọi K1 qua Knowledge Requirement. Không vẽ `Input Data số tiền → BKM K1` bằng cạnh thông tin để thay ánh xạ tham số.

Điều đó không có nghĩa BKM không nhận giá trị. Nó nhận giá trị qua **tham số của lời gọi**. Sơ đồ phụ thuộc và biểu thức lời gọi là hai phần phải khớp nhau.

Nếu BKM lớn gọi một BKM khác, cần cạnh tri thức từ BKM được gọi tới BKM gọi, cùng ánh xạ tham số ở logic. Không gọi một tài liệu chính sách bằng cạnh tri thức; tài liệu không phải hàm chỉ vì nó chứa các quy tắc.

### 5.4. Khi không cần BKM

D3 có thể chứa trực tiếp bảng hai dòng theo tiền, nhận dữ liệu cần thiết và có nguồn căn cứ. Khi đó không cần cạnh tri thức tới một BKM không tồn tại. Hai cách có thể cùng đúng về ý nghĩa nếu giữ quy tắc, phạm vi và hợp đồng.

BKM hữu ích khi có lý do đóng gói logic với giao diện hoặc tái sử dụng. Việc hai quyết định cùng nói tới tiền không đủ để gộp logic. Chẳng hạn xác định cấp phiếu và tính tổng đã hoàn là hai câu hỏi khác nhau; không tái sử dụng ngưỡng duyệt phiếu làm quyền hoàn tiền.

Decision Service cũng có thể là phần tử được gọi qua quan hệ tri thức trong mô hình phù hợp. Đây là khái niệm rộng hơn hàm K1 trong ví dụ; không cần tạo dịch vụ chỉ để vẽ một cạnh mới. Bài tập dùng BKM để tập trung vào cách gọi và tham số.

## 6. Phụ thuộc thẩm quyền: căn cứ nào điều chỉnh logic?

### 6.1. Thẩm quyền ở đây là vai trò của nguồn

Một Knowledge Source có thể đại diện chính sách, nhóm/chuyên gia định nghĩa logic hoặc nguồn căn cứ khác được xác định trong mô hình. Nó khác một đầu vào của từng phiếu và khác hàm thực thi. Tài liệu Camunda cũng lưu ý Knowledge Source không có ngữ nghĩa thực thi khi đánh giá mô hình trên nền tảng đó. [Camunda — Knowledge source in a decision requirements graph](https://docs.camunda.io/docs/8.9/components/modeler/dmn/decision-requirements-graph/).

Ví dụ đề xuất:

```text
S1: Chính sách phân cấp ──A──● K1: Phân cấp theo tiền
S2: Quy định điều kiện đầu vào ──A──● D1: Kết quả kiểm tra tiền
S2: Quy định điều kiện đầu vào ──A──● D2: Trạng thái đủ điều kiện
```

Cách đọc cạnh đầu: K1 phải dựa vào chính sách phân cấp đã xác định. Nó không nói công cụ tự mở tài liệu rồi hiểu đúng mọi quy tắc, cũng không chứng minh bản K1 đang chạy đã được người có quyền xác nhận.

Nguồn trong ví dụ là cách tổ chức các quy tắc tiền/chứng từ/cấp đã được cung cấp, không phải tên các tệp cần tìm thêm. Nếu dùng mô hình thực tế, cần liên kết tới nguồn và phiên bản có hiệu lực thật.

### 6.2. Nguồn căn cứ không phải dữ liệu điều khiển tùy ý

Có thể một hệ thống nhận giá trị tham số từ kho cấu hình. Khi đó giá trị được đọc để tính có vai trò dữ liệu; văn bản quyết định giá trị ấy là nguồn căn cứ. Hai vai trò có thể liên quan cùng một chính sách nhưng cần tách.

Ví dụ, trong bài ngưỡng 20 triệu là dữ kiện bắt buộc. Nếu phương án đưa ngưỡng vào tham số cấu hình, vẫn phải chứng minh nguồn, quyền thay và phiên bản bảo đảm đúng 20 triệu. Không cho người gọi tự truyền 30 triệu rồi nói mô hình vẫn đúng vì chỉ làm theo đầu vào.

Một đường thẩm quyền từ chính sách tới K1 không thay việc kiểm tra giá trị cấu hình. Ngược lại, một cột giá trị 20 triệu không tự chứng minh chính sách được xác nhận, ai được đổi hoặc từ khi nào áp dụng.

### 6.3. Có thể mô tả nguồn của một nguồn

Giả định học tập: trong tổ chức mẫu có vai trò “chủ chính sách phân cấp” chịu trách nhiệm ban hành/duy trì văn bản S1 theo quyền đã được xác nhận. Có thể mô tả:

```text
S0: Chủ chính sách phân cấp ──A──● S1: Chính sách phân cấp
S1: Chính sách phân cấp ──A──● K1: Phân cấp theo tiền
```

S0 và S1 đều là Knowledge Source trong góc nhìn này. Cạnh không tự tạo ra quyền cho S0; quyền là điều cần xác minh từ cơ chế quản trị. Nếu chưa biết ai có quyền, ghi vấn đề còn mở thay vì đặt một chức danh bất kỳ để hoàn thiện sơ đồ.

Không nhầm “giám đốc” là đầu ra cấp trong K1 với S0 là người quản lý chính sách. Một người có thể giữ cả hai vai trò trong thực tế, nhưng quyền duyệt phiếu từ 20 triệu không tự chứng minh quyền thay ngưỡng, miễn chứng từ hoặc chấp nhận mọi rủi ro quy trình.

### 6.4. Authority Requirement không phải kiểm soát phân quyền thực thi

Cần đặt riêng các câu hỏi:

| Câu hỏi | Nội dung phải mô tả |
|---|---|
| Logic căn cứ vào đâu? | Knowledge Source và Authority Requirement |
| Ai có quyền định nghĩa/thay quy tắc? | Cơ chế quản trị, nguồn ủy quyền, trách nhiệm và hiệu lực |
| Cá nhân hiện tại có quyền nhận/duyệt phiếu này không? | Dữ liệu danh tính/phân quyền, phạm vi, thời điểm và logic kiểm tra tương ứng |
| Ai đã làm hành động thực tế? | Sự kiện và dấu vết quy trình/hệ thống |

Không chỉ vẽ nút “giám đốc” nối thẩm quyền vào quyết định rồi kết luận mọi tài khoản tên giám đốc được duyệt. Cũng không coi đường thẩm quyền là thông điệp xin ký hoặc hành động phê duyệt của một người.

### 6.5. Trường hợp mở rộng: dữ liệu làm căn cứ cho mô hình phân tích

DMN còn cho phép Input Data/Decision nối thẩm quyền tới Knowledge Source để mô tả nguồn gốc tri thức phân tích, chẳng hạn dữ liệu và kết quả lịch sử làm căn cứ xây mô hình. Đây không phải đường truyền dữ liệu đầu vào thông thường tới một Decision. [OMG — DMN 1.5, mục 6.2.2.3](https://www.omg.org/spec/DMN/1.5/PDF).

Ví dụ giả định ngoài phần phân cấp: nhóm xây một mô hình dự báo thời gian chờ từ hồ sơ lịch sử đã được phép sử dụng. Knowledge Source có thể ghi nguồn/mô hình phân tích dùng làm căn cứ cho một BKM dự báo. Cạnh nguồn gốc không tự chạy huấn luyện, cấp quyền dữ liệu hoặc bảo đảm dự báo đúng; những hoạt động đó cần phương pháp, quyền và bằng chứng riêng.

Không cần dùng trường hợp mở rộng này cho ngưỡng 20 triệu đã được quy định. Dữ liệu quá khứ có nhiều phiếu sai cấp không làm chính sách đổi thành cách làm sai đó.

## 7. Bảng kết nối để đối chiếu khi vẽ

Bảng sau gom các cặp phần tử theo vai trò, giúp kiểm tra mô hình. Nguồn tài liệu triển khai IBM cũng liệt kê các loại kết nối tương ứng. [IBM — DMN reference, DRD connector rules](https://www.ibm.com/docs/en/ibamoe/9.3.x?topic=reference-decision-model-notation-dmn).

| Bắt đầu từ | Hướng tới phần tử cần/phụ thuộc | Loại |
|---|---|---|
| Input Data | Decision | Information Requirement |
| Decision | Decision khác | Information Requirement |
| BKM | Decision hoặc BKM gọi nó | Knowledge Requirement |
| Decision Service | Decision hoặc BKM gọi nó | Knowledge Requirement |
| Knowledge Source | Decision | Authority Requirement |
| Knowledge Source | BKM | Authority Requirement |
| Knowledge Source | Knowledge Source khác | Authority Requirement |
| Input Data hoặc Decision | Knowledge Source trong trường hợp nguồn gốc tri thức đã giải thích | Authority Requirement |

Không biến bảng thành danh sách cạnh phải có. Chỉ vẽ khi quan hệ thật sự tồn tại và ghi được nghĩa cụ thể. Một mô hình nhỏ có thể không có BKM; một góc nhìn phục vụ nghiệp vụ có thể ẩn một số phần tử nhưng cần nói rõ đó là góc nhìn chưa hiển thị toàn bộ phụ thuộc.

Text Annotation là ghi chú; đường liên kết ghi chú không thay cho I/K/A. Một lời nhắc “phải có tiền” trong ghi chú cũng chưa thay thế việc khai báo phụ thuộc nếu biểu thức thật sự dùng tiền.

### 7.1. Các cách nối cần sửa

| Cách nối/diễn giải | Vấn đề | Hướng sửa |
|---|---|---|
| Decision → Input Data bằng cạnh thông tin | Đảo hướng hoặc nhầm cập nhật dữ liệu với requirement | Để đầu vào hướng tới Decision; mô tả cập nhật ở quy trình nếu có |
| Tài liệu chính sách → Decision bằng cạnh tri thức | Tài liệu chưa phải hàm được gọi | Dùng nguồn thẩm quyền; tách BKM nếu thực sự đóng gói logic |
| BKM → Decision bằng cạnh thông tin để nói gọi hàm | Nhầm hàm với kết quả một lần đánh giá | Cạnh tri thức và lời gọi có tham số; kết quả quyết định khác dùng cạnh thông tin |
| Input Data → BKM bằng cạnh thông tin | Nhầm nguồn tham số với cặp kết nối DRD | Decision nhận dữ liệu và truyền vào lời gọi BKM |
| Người duyệt → Decision bằng thẩm quyền để chứng minh đã duyệt | Thiếu hành động và kiểm tra quyền thực tế | Tách căn cứ logic, quyền và sự kiện duyệt |
| Decision A → Decision B nhưng không nói B dùng giá trị nào | Quan hệ có thể chỉ là liên quan chung | Ghi đầu ra/trường được dùng; bỏ cạnh nếu không có phụ thuộc thật |

## 8. Ghép ba loại quan hệ trong tình huống phiếu

### 8.1. Quy tắc phải giữ

Dữ kiện giả lập yêu cầu:

1. Kiểm tra tiền **nguyên dương trước tiên**.
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước chọn cấp**.
3. Đủ điều kiện: tiền **< 20.000.000** chọn trưởng bộ phận; tiền **≥ 20.000.000** chọn giám đốc.
4. Đo chờ và sai cấp.

Có tệp chưa phải đủ chứng từ; chưa xác định không mặc định đủ. Đúng 20 triệu phải giám đốc; số lẻ không được làm tròn để qua kiểm tra. Chọn cấp không phải chấp thuận cuối, không tự cho phép thanh toán hoặc hủy phiếu.

### 8.2. Phần tử đề xuất và hợp đồng thông tin

| Mã | Loại | Nội dung trong ví dụ |
|---|---|---|
| I1 | Input Data | Số tiền theo đồng và mã phiên bản phiếu; cách diễn giải đã rõ, hoặc có dấu hiệu chưa xác định |
| I2 | Input Data | Kết quả chứng từ trên cùng phiên bản: đủ/thiếu/chưa xác định/chưa xét |
| D1 | Decision | Kết quả kiểm tra tiền: hợp lệ/không hợp lệ/chưa xác định |
| D2 | Decision | Trạng thái điều kiện: lỗi/chưa rõ tiền, trả bổ sung, cần xác minh, hoặc đủ điều kiện |
| D3 | Decision | Kết quả phân cấp: chưa chọn cấp cùng lý do, hoặc đã xác định cấp |
| K1 | BKM | Hàm phân cấp theo tiền hợp lệ, chỉ gọi khi D2 đủ điều kiện |
| S1 | Knowledge Source | Căn cứ phân cấp dưới/từ 20 triệu |
| S2 | Knowledge Source | Căn cứ kiểm tra tiền và chứng từ theo thứ tự đã cho |

Các nhãn trạng thái là đề xuất, không phải cú pháp chuẩn bắt buộc của DMN. `Chưa xét` ghi rằng chưa thực hiện bước chứng từ; nó khác đã xem mà chưa kết luận. Phạm vi I2 là kết quả do cơ chế xác minh cung cấp, không tuyên bố DMN tự xác minh nội dung tệp.

Đầu ra D2 chỉ là trạng thái/lý do. D3 vì vậy cần trực tiếp I1 để có số tiền, bên cạnh trạng thái từ D2. I1 và I2 phải khớp phiên bản; không lấy kết quả đủ từ phiên bản cũ để chọn cấp cho tiền đã sửa.

### 8.3. Sơ đồ có nhãn quan hệ

```mermaid
flowchart BT
    I1([I1: Số tiền và phiên bản]) -->|I| D1[D1: Kết quả kiểm tra tiền]
    D1 -->|I| D2[D2: Trạng thái điều kiện]
    I2([I2: Kết quả chứng từ cùng phiên bản]) -->|I| D2
    D2 -->|I| D3[D3: Kết quả phân cấp]
    I1 -->|I| D3
    K1[K1: BKM phân cấp theo tiền] -.->|K| D3
    S1[S1: Căn cứ phân cấp] -.->|A| K1
    S2[S2: Căn cứ điều kiện đầu vào] -.->|A| D1
    S2 -.->|A| D2
```

Sơ đồ Mermaid dùng hình và đầu đường thông thường của Mermaid, không thay thế ký hiệu chuẩn. Nhãn I/K/A xác định loại quan hệ cần thể hiện bằng đúng ký pháp khi chuyển sang công cụ DMN. Nó không dùng một nét đứt chung để nói K và A có cùng ngữ nghĩa.

Đọc ba cạnh tiêu biểu:

- I1 → D3: D3 cần giá trị tiền của phiên bản đang xét.
- K1 → D3: logic D3 gọi K1 với tiền đó khi đủ điều kiện; phải có ánh xạ tham số.
- S1 → K1: K1 dựa vào quy tắc phân cấp của nguồn, không phải S1 tự chạy phép so sánh.

Không có cạnh thông tin I2 → D3 vì D3 dùng kết luận D2 và không đọc lại trường chứng từ trong phương án này. Nếu thiết kế sau cho D3 trực tiếp dùng I2 để kiểm tra khác, phải cập nhật phụ thuộc và hợp đồng, không để sơ đồ và biểu thức lệch nhau.

### 8.4. Sổ quan hệ giúp giải thích từng đường

Có thể bổ sung bảng sau cùng sơ đồ. Đây là hồ sơ đề xuất; bằng chứng trong cột cuối là điều cần có khi đặc tả/kiểm chứng, chưa phải kết quả đã thực hiện.

| Quan hệ | Nghĩa cụ thể | Điều cần đối chiếu |
|---|---|---|
| I1 → D1, I | D1 đọc giá trị tiền để kiểm tra nguyên dương | Kiểu, đơn vị, cách xử lý tiền chưa xác định, ca 0/âm/phần lẻ |
| D1 → D2, I | D2 dùng trạng thái tiền, không chỉ có/không có tiền | Mọi trường hợp tiền không đạt/chưa rõ chưa tạo đủ điều kiện |
| I2 → D2, I | D2 dùng kết quả chứng từ theo phiên bản | Nguồn xác nhận, đủ/thiếu/chưa rõ/chưa xét không bị gộp |
| D2 → D3, I | D3 chỉ tạo cấp khi trạng thái đủ điều kiện | Logic phân nhánh và bằng chứng không chọn cấp khi chưa đủ |
| I1 → D3, I | D3 có số tiền để truyền K1 | Tiền và trạng thái D2 khớp phiên bản |
| K1 → D3, K | D3 gọi hàm K1 với `tiềnTheoĐồng` | Biểu thức gọi, ánh xạ, kết quả dùng; không gọi để chọn cấp khi chưa đủ |
| S1 → K1, A | Hàm phải theo ngưỡng từ nguồn phân cấp | Nội dung nguồn, phiên bản, hiệu lực và xác nhận nghiệp vụ |
| S2 → D1/D2, A | Logic tiền/điều kiện phải theo nguồn đầu vào | Nguồn quy tắc và những câu hỏi chưa được nguồn quy định |

Bảng phân biệt **đầu vào cần đọc**, **logic cần gọi** và **căn cứ cần kiểm tra**. Một bản ghi kỹ thuật “thành công” không tự chứng minh cả ba: lời gọi có thể thành công nhưng dùng sai phiên bản, truyền sai tiền hoặc không khớp nguồn nghiệp vụ.

## 9. Đặt DRD cạnh quy trình để giữ đúng thứ tự

### 9.1. Đồ thị phụ thuộc không phải mô hình bàn giao công việc

I1, I2 và D1 cùng xuất hiện trong DRD không có nghĩa phải thu/xác minh chúng đồng thời. Trong tình huống, hoạt động cần được điều phối theo quy tắc đã cho:

```text
Tiếp nhận dữ liệu tiền
  → kiểm tra nguyên dương
  → nếu chưa đạt: xử lý tiền, chưa xét chứng từ/chọn cấp
  → nếu đạt: xác minh chứng từ theo tiêu chuẩn được chốt
      → thiếu: trả bổ sung trước chọn cấp
      → chưa rõ: làm rõ, chưa chọn cấp
      → đủ: xác định cấp và thực hiện bàn giao đúng quyền
```

D2 có thể dùng kết quả D1 cùng trạng thái I2 để biểu diễn điều kiện, nhưng DRD chưa mô tả ai thực hiện xác minh chứng từ, lúc nào dữ liệu đó được tạo hoặc khi nào gửi yêu cầu bổ sung. Những nội dung đó cần quy trình/BPMN và cơ chế điều phối tương ứng.

Nếu công cụ tự đánh giá các quyết định phụ thuộc, vẫn cần kiểm chứng cách gọi và cách lấy dữ liệu bảo đảm thứ tự bắt buộc. Không kết luận “đã có mũi tên D1 → D2 nên chắc chắn chưa đụng tới chứng từ trước khi tiền hợp lệ”. Mũi tên cũng không thay điều kiện chỉ gọi K1 khi đủ điều kiện.

### 9.2. Theo dấu ba trường hợp

| Trường hợp | Kết quả logic đề xuất | Điều quy trình phải giữ |
|---|---|---|
| Tiền 0; người gửi có chuẩn bị tài liệu | D1 không hợp lệ; D2 không đủ điều kiện vì tiền; D3 không tạo cấp | Xử lý tiền trước, chưa đi tiếp xét chứng từ/chọn cấp |
| Tiền 12 triệu; xác nhận thiếu chứng từ | D1 hợp lệ; D2 trả bổ sung; D3 chưa chọn cấp | Trả bổ sung trước chọn cấp; chưa gọi K1 để chọn trưởng bộ phận |
| Tiền đúng 20 triệu; chứng từ được xác nhận đủ | D1 hợp lệ; D2 đủ điều kiện; D3 gọi K1(20.000.000), nhận giám đốc | Sau đó phân công người nhận đúng cấp; không tự chấp thuận cuối |

Người gửi có thể chuẩn bị tài liệu trước; điều đó không làm bước kiểm tra nghiệp vụ được bỏ thứ tự. Phạm vi “chưa xét” nói về việc đánh giá trong luồng, không phải cấm mọi thao tác chuẩn bị của người dùng.

Với tiền 1.000,5 đồng, kiểm tra tính dương riêng chưa đủ; không dùng K1 để đưa đầu vào sai vào một cấp. Với tiền 25 triệu nhưng chứng từ chưa rõ, không gọi phân cấp chỉ vì so sánh tiền đã dễ thực hiện. Có kết quả cấp từ một lời gọi trái điều kiện chưa phải một kết quả nghiệp vụ được phép sử dụng.

### 9.3. Thay đổi đầu vào và gửi lại cần ngữ cảnh

Nếu tiền đổi từ 19 triệu lên 21 triệu, cần biết kết quả D1/D2 trước đó có còn áp dụng hay không và quy trình tái kiểm tra ra sao. Không ghép tiền mới với chứng từ/điều kiện của phiên bản cũ mà không có chính sách cho phép. Cần ghi mã phiên bản hoặc một cơ chế tương đương bảo đảm thông tin nhất quán.

Một lần gửi lại cùng yêu cầu cũng khác một lần nghiệp vụ mới. Thử tính lại kết quả quyết định chưa chắc gây tác động, nhưng gửi lại hành động phân công có thể tạo thêm công việc nếu thiếu kiểm soát. Cần mã nhận diện, quy tắc cùng yêu cầu, cách tra cứu và xử lý cùng mã khác nội dung được xác nhận.

DRD không tự định nghĩa các cơ chế đó. Ghi một cạnh thông tin “mã phiếu” không đủ chứng minh không tạo tác động trùng. Khi kiểm tra, phải lần từ dữ liệu/logic sang hành động thực tế và dấu vết.

## 10. Rà sự khớp nhau giữa phụ thuộc, logic và nguồn

### 10.1. Ba phép đối chiếu cho mỗi Decision

**Đối chiếu thông tin:** với mỗi giá trị được đọc, tìm Input Data hoặc kết quả Decision trực tiếp cung cấp. Kiểm tra kiểu, đơn vị, cấu trúc và phiên bản. Với mỗi cạnh I, chỉ ra trường được dùng; nếu không dùng, làm rõ lý do có cạnh hoặc sửa mô hình.

**Đối chiếu tri thức:** với mỗi cạnh K, tìm lời gọi tương ứng, thành phần được gọi và các giá trị truyền. Kiểm tra điều kiện gọi, kết quả dùng ở đâu và trường hợp ngoài miền. Không để một BKM chỉ có đường trên hình trong khi biểu thức dùng một bản sao logic khác không được quản lý.

**Đối chiếu thẩm quyền:** với mỗi cạnh A, chỉ ra nội dung nguồn liên quan, trạng thái xác nhận và khoảng hiệu lực. Kiểm tra logic đang dùng thật sự phù hợp nguồn; tên tài liệu đúng chưa chứng minh nội dung phiên bản đúng.

Ba phép đối chiếu phục vụ một mô hình cụ thể. Chưa đủ bằng chứng ở một phép thì ghi hạn chế đúng chỗ, không dùng hai phép còn lại để mặc định tất cả đã đạt.

### 10.2. Quản lý thay đổi theo quan hệ có nghĩa

Giả sử phát hiện K1 đang dùng “≤ 20 triệu → trưởng bộ phận”. Trong bài, đây là lỗi so với nguồn S1, không phải thay chính sách ngưỡng. Có thể lần các quan hệ để đặt câu hỏi:

- Những Decision nào gọi phiên bản K1 đó và truyền giá trị nào?
- Có nơi chứa bản sao logic thay vì gọi K1 không?
- Nơi nào nhận kết quả D3 để định tuyến; có giữ cấp thực tế lần đầu không?
- Những hồ sơ nào bị ảnh hưởng theo đầu vào, phiên bản và đường gọi?
- Bộ ca có 19.999.999 và đúng 20.000.000 khi đủ chứng từ không?

Sửa K1 chưa tự kiểm tra mọi nơi gọi hoặc sửa mọi trường hợp cũ. Xử lý hồ sơ bị ảnh hưởng cần đúng quyền và giữ lịch sử. Không ghi đè kết quả lần đầu để mọi báo cáo nhìn như không có sai.

Nếu nguồn chính sách có thay đổi trong tương lai, cần mốc áp dụng và quy tắc chuyển tiếp được xác nhận. Ngày ghi mô hình, ngày xác nhận, ngày hiệu lực và ngày triển khai có thể khác nhau. Cạnh A giúp liên kết tới nguồn; nó không tự chọn phiên bản hợp lệ cho từng phiếu.

### 10.3. Không bỏ căn cứ khi tạo góc nhìn đơn giản

Một DRD cho người dùng nghiệp vụ có thể chỉ hiển thị các quyết định lớn, còn góc nhìn kỹ thuật thể hiện dữ liệu và BKM chi tiết. Cần nói rõ phạm vi hình và nơi xem phụ thuộc không hiển thị. Không suy rằng một hình lược giản không vẽ tiền nghĩa là logic không cần tiền.

Dùng mã phần tử thống nhất để liên kết các góc nhìn. Tránh sao chép cùng BKM thành những bản riêng vô tình có logic khác nhau nhưng cùng tên. Nếu hai phần thật sự khác phạm vi/phiên bản, đặt tên và ghi quan hệ rõ.

## 11. Từ phụ thuộc quyết định tới phép đo chờ và sai cấp

### 11.1. Phép đo cũng có phụ thuộc thông tin

Để đánh giá sai cấp lần đầu, có thể đề xuất một quyết định đối chiếu D4:

```text
Cấp đúng theo đầu vào/quy tắc áp dụng ──I──▶ D4: Đối chiếu sai cấp lần đầu
Cấp thực tế lần đầu và mã lượt        ──I──▶ D4
Tình trạng đủ điều kiện tại lần đó    ──I──▶ D4
```

Nếu dùng kết quả lịch sử D3, phải biết nó đúng mô hình/đầu vào tại lần đang xét; không lấy mô hình hiện tại làm sự thật cho mọi lịch sử. Trong bài quy tắc ngưỡng không thay, nhưng nguồn và phiên bản thực thi vẫn cần để giải thích lỗi.

Cấp hiện tại sau sửa không cung cấp giá trị “cấp thực tế lần đầu”. Nối nó vào D4 rồi đặt nhãn cạnh như thể là lần đầu không giải quyết thiếu dữ liệu. Tương tự, mốc quyết định cuối không thể được đặt tên lại thành bắt đầu xử lý chỉ để đủ mũi tên.

### 11.2. Định nghĩa đo đề xuất và ví dụ

Yêu cầu đo đã được cho trước; công thức dưới đây là **đề xuất cần xác nhận** về phạm vi, mã lượt, thời gian lịch/làm việc, múi giờ, nguồn và kỳ:

```text
Chờ của lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Bốn phiếu đủ điều kiện có một phiếu đúng 20 triệu bị chọn trưởng bộ phận thì tỷ lệ trên tập đó là 25%. Sửa sau không xóa sai đầu. Một phiếu thiếu chứng từ vẫn bị chọn cấp là vi phạm điều kiện đầu vào báo riêng; không đưa vào mẫu số đủ điều kiện để làm tỷ lệ thấp hơn. Mẫu số bằng 0 là chưa đánh giá được, không tự ghi 0%.

Cùng ngày/múi giờ theo thời gian lịch, vào 09:00 và bắt đầu 09:30 thì chờ 30 phút. Vào 09:10 nhưng chưa bắt đầu tại 12:00 thì tuổi chờ 170 phút; chưa có chờ đã kết thúc và không ghi 0. Phải giữ công việc còn mở khi diễn giải số đo.

### 11.3. Logic đo, dữ liệu và căn cứ là ba vai trò

Nếu đóng gói công thức chờ thành BKM, phần gọi cần truyền hai mốc đúng nghĩa: đó là quan hệ K cùng ánh xạ tham số. Các mốc của lượt là dữ liệu: quan hệ I vào Decision gọi. Định nghĩa đo đã được chủ chỉ số xác nhận là nguồn căn cứ: quan hệ A tới logic phù hợp.

Không vì công thức trả ra một số mà kết luận dữ liệu đúng. Nếu các mốc thiếu, đảo thứ tự hoặc khác múi giờ, cần phát hiện và đối chiếu theo quy ước, không tự ép kết quả âm về 0. Thiếu sự kiện là hạn chế đo lường, chưa tự chứng minh nguyên nhân của chờ lâu.

Bài chưa có đường cơ sở vận hành. Không khẳng định dùng đúng ba loại mũi tên sẽ giảm chờ một tỷ lệ cụ thể. Cần dữ liệu và phạm vi tương thích trước/sau; mô hình phụ thuộc giúp biết phải có dữ liệu nào và nơi nào cần kiểm tra.

## 12. Mẫu hồ sơ quan hệ dùng khi làm việc với các bên

```text
Mã quan hệ và phạm vi mô hình:
Phần tử nguồn: mã, loại, phiên bản/ý nghĩa.
Phần tử đích: mã, loại, mục đích.
Loại: I / K / A và lý do chọn.

Nếu I:
  Giá trị/trường/đầu ra được dùng; nguồn và phiên bản;
  thiếu/chưa rõ được biểu diễn ra sao; biểu thức đọc ở đâu.
Nếu K:
  Hàm/dịch vụ được gọi; tham số và ánh xạ giá trị;
  điều kiện gọi; kết quả sử dụng; hành vi ngoài hợp đồng.
Nếu A:
  Căn cứ cụ thể; chủ/nguồn xác nhận; hiệu lực;
  logic nào phải theo nội dung nào; phần chưa rõ về quyền.

Điểm liên kết với quy trình và điều kiện thực hiện:
Bằng chứng/ca để đối chiếu; giới hạn và người xác nhận:
Tác động nếu nguồn hoặc phần tử thay đổi:
```

Không phải một người xác nhận mọi nội dung. Chủ nghiệp vụ xác nhận nghĩa và nguồn quy tắc; chủ dữ liệu xác nhận nguồn/ý nghĩa thông tin; nhóm triển khai xác nhận lời gọi và cấu trúc thực thi; vận hành xác nhận bàn giao/can thiệp. BA giữ các phần khớp nhau và ghi vấn đề chưa rõ, không tự điền quyền còn thiếu.

## 13. Bài tập thực hành

Làm bài trước khi đọc phần tự đối chiếu. Những mã và kết quả trung gian là cách mô hình hóa đề xuất của bài; quy tắc tiền/chứng từ/cấp phải giữ nguyên.

### Bài 1 — Chọn loại và hướng quan hệ

Với mỗi tình huống, nêu phần tử nguồn, đích, loại và cách đọc:

1. Quyết định kiểm tra tiền cần giá trị tiền theo đồng của phiếu.
2. D3 cần trạng thái đủ điều kiện do D2 tạo.
3. D3 gọi hàm K1 với số tiền của phiên bản đang xét.
4. K1 phải phù hợp chính sách phân cấp S1.
5. Một vai trò được xác nhận có trách nhiệm quản lý chính sách S1.
6. Một Decision khác muốn dùng kết quả cấp do D3 đã tính, không gọi lại hàm K1.

Sau đó giải thích vì sao “mọi điều chứa quy tắc đều dùng Knowledge Requirement” là cách chọn sai.

### Bài 2 — Sửa sơ đồ và lời gọi

Một nhóm mô tả:

```text
D3 ──I──▶ Input Data số tiền
Tài liệu phân cấp ──K──▶ D3
Input Data số tiền ──I──▶ BKM K1
D2 ──K──▶ D3
```

D2 chỉ trả một trạng thái, không chứa số tiền. D3 dùng trạng thái D2 và cần số tiền để gọi K1. Logic D3 hiện chép một bảng riêng, chưa gọi K1. Tài liệu phân cấp là văn bản nguồn, không phải hàm.

Yêu cầu:

- Sửa các quan hệ theo phương án D3 thực sự gọi K1.
- Viết ánh xạ một tham số và điều kiện gọi K1.
- Nêu vì sao sửa đường trên hình chưa đủ khi logic D3 vẫn dùng bản sao.
- Nếu chọn cách không dùng BKM, cần thay đổi mô tả nào để mô hình trung thực?

### Bài 3 — Tách DRD khỏi trình tự nghiệp vụ

Có các ca:

| Ca | Tiền | Kết quả chứng từ |
|---|---:|---|
| A | 0 đồng | Chưa xét |
| B | 1.000,5 đồng | Chưa xét |
| C | 12.000.000 đồng | Thiếu |
| D | 19.999.999 đồng | Đủ, đã xác nhận |
| E | 20.000.000 đồng | Đủ, đã xác nhận |
| F | 25.000.000 đồng | Chưa xác định |

Yêu cầu:

1. Nêu ca nào được gọi K1 để chọn cấp và kết quả của chúng.
2. Với những ca còn lại, nêu điều kiện phải xử lý trước; không tự tạo chính sách chấp thuận/từ chối cuối.
3. Vì sao chỉ nối D1 và I2 vào D2 chưa chứng minh việc xác minh chứng từ xảy ra sau tiền hợp lệ?
4. Nếu người gửi sửa tiền nhưng giữ lại cờ chứng từ đủ từ phiên bản cũ, cần làm rõ điều gì?

### Bài 4 — Thẩm quyền nguồn và kiểm tra quyền thực tế

Một DRD có nút “Giám đốc” dạng Knowledge Source nối thẩm quyền vào K1. Nhóm kết luận:

> “Nút này chứng minh mọi tài khoản thuộc vai trò giám đốc đã được phép duyệt mọi phiếu, đồng thời hệ thống đã xin đủ xác nhận để đổi ngưỡng lên 30 triệu.”

Hãy chỉ ra các suy luận không có căn cứ. Nêu tối thiểu ba nội dung phải tách để xác minh đúng. Trong phạm vi dữ kiện bài, có được đổi ngưỡng hoặc bỏ chứng từ vì có đường thẩm quyền này không?

### Bài 5 — Dữ liệu đúng tên chưa chắc đúng nghĩa

Có bốn phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu; một phiếu đúng 20 triệu chọn trưởng bộ phận rồi sửa thành giám đốc. Có thêm một phiếu thiếu chứng từ vẫn bị chọn cấp. Nguồn báo cáo chỉ giữ cấp hiện tại, còn các hồ sơ đối chiếu riêng xác nhận được lần đầu của tập mẫu.

Hai lượt theo thời gian lịch, cùng ngày/múi giờ: Q1 vào 08:00, bắt đầu 08:30; Q2 vào 08:10, chưa bắt đầu ở 11:00.

Yêu cầu:

- Tính sai cấp lần đầu của tập đủ điều kiện và nêu vi phạm khác.
- Tính chờ Q1 và tuổi chờ Q2.
- Nếu D4 chỉ nhận “cấp hiện tại” được đổi tên thành “cấp lần đầu”, sơ đồ có giải quyết khoảng trống dữ liệu không?
- Nêu một cạnh I, một cạnh K nếu dùng BKM tính chờ và một cạnh A tương ứng với việc đo.

## 14. Gợi ý tự đối chiếu

### Bài 1

| Tình huống | Kết nối |
|---|---|
| 1 | Input Data tiền → Decision kiểm tra tiền, I |
| 2 | Decision D2 → Decision D3, I: D3 dùng kết quả D2 |
| 3 | BKM K1 → Decision D3, K: D3 gọi K1 với tham số được mô tả |
| 4 | Knowledge Source S1 → BKM K1, A: logic K1 phải theo căn cứ S1 |
| 5 | Knowledge Source vai trò quản lý → Knowledge Source S1, A, nếu đúng trách nhiệm đã xác nhận |
| 6 | Decision D3 → Decision sử dụng cấp, I: dùng kết quả của trường hợp |

Knowledge Requirement nói về lời gọi một thành phần logic có thể gọi, không phải mọi điều liên quan quy tắc. Văn bản là căn cứ; kết quả của Decision là thông tin; BKM là hàm. Có thể cả ba cùng liên quan một quyết định nhưng cần ba loại quan hệ khác nhau.

### Bài 2

Phương án sửa phù hợp:

```text
Input Data số tiền ──I──▶ D3
D2 ──I──▶ D3
BKM K1 ──K──▷ D3
Tài liệu phân cấp ──A──● K1
```

D3 đọc số tiền rồi truyền tham số `tiềnTheoĐồng = số tiền của phiên bản đang xét` vào K1, chỉ khi D2 kết luận đủ điều kiện cùng phiên bản. Không có cạnh thông tin trực tiếp Input Data → K1; tham số được cung cấp trong lời gọi.

Nếu D3 vẫn tính bằng bảng chép riêng, đường K1 → D3 chưa mô tả đúng thực tế. Cần chuyển logic sang lời gọi phù hợp và kiểm chứng, hoặc bỏ K1/cạnh K khi quyết định chọn giữ bảng trực tiếp trong D3. Với cách thứ hai, tài liệu nguồn nối thẩm quyền tới D3 và logic D3 phải theo nguồn. Không cần giữ một BKM không được dùng.

### Bài 3

D và E đủ điều kiện gọi K1: lần lượt trưởng bộ phận và giám đốc. A không hợp lệ vì 0, B không nguyên; xử lý tiền trước, chưa xét chứng từ/chọn cấp. C có tiền hợp lệ nhưng thiếu, phải trả bổ sung trước chọn cấp. F chưa có kết quả đủ, cần xác minh theo cơ chế được chốt, chưa chọn cấp.

Cạnh thể hiện giá trị cần cho một quyết định, không điều phối việc người/hệ thống tạo I2 hoặc thời điểm thực hiện kiểm tra. Cần mô hình quy trình và điều kiện gọi giữ đúng tiền trước, chứng từ sau, đủ mới phân cấp.

Khi sửa tiền, cần xác nhận cách tái kiểm tra, phạm vi còn hiệu lực của kết quả chứng từ và liên kết phiên bản. Không ghép tự do tiền mới với kết quả cũ; cũng không tự hủy mọi phiếu chỉ vì chưa có chính sách chuyển tiếp.

### Bài 4

Knowledge Source có thể mô tả căn cứ hoặc trách nhiệm định nghĩa/quản lý logic. Đường A chưa chứng minh tài khoản được xác thực, đúng quyền với từng phiếu, đã thực hiện hành động hoặc đã có quyết định thay chính sách.

Cần tách ít nhất: quyền/nguồn quản lý chính sách; dữ liệu và kiểm tra quyền người duyệt theo phiếu/phạm vi/thời điểm; sự kiện phê duyệt hoặc xác nhận thay đổi thực tế. Thêm vào đó cần phiên bản, hiệu lực và bằng chứng logic phù hợp nguồn.

Trong bài, ngưỡng giữ 20 triệu và thiếu chứng từ trả bổ sung trước chọn cấp. Nút “giám đốc” không tạo ngoại lệ, không cho đổi ngưỡng thành 30 triệu và không làm mọi tài khoản cùng tên có quyền.

### Bài 5

Sai cấp lần đầu là `1/4 × 100% = 25%` trên tập bốn phiếu đủ điều kiện. Phiếu thiếu chứng từ bị chọn cấp là vi phạm đầu vào báo riêng, không nằm trong mẫu số đó. Sửa sau không xóa sai lần đầu.

Q1 chờ 30 phút; Q2 còn mở có tuổi chờ 170 phút, chưa có chờ đã kết thúc. Không ghi Q2 bằng 0 hoặc gọi trung bình của một lượt đã xử lý là kết quả của toàn bộ hàng chờ.

Đổi tên trường không tạo dữ liệu lịch sử. Tập mẫu có thể đối chiếu nhờ hồ sơ riêng, nhưng nguồn báo cáo thường xuyên vẫn chưa chứng minh có cấp lần đầu. Cần bổ sung/liên kết nguồn đúng và ghi giới hạn.

Ví dụ: Input Data các mốc hàng chờ/bắt đầu → Decision tính chờ là I. Nếu Decision gọi BKM công thức chờ thì BKM → Decision là K, kèm hai tham số mốc đúng nghĩa. Knowledge Source định nghĩa đo đã được xác nhận → BKM công thức là A. Nếu công thức nằm trực tiếp trong Decision thì không cần BKM; nguồn A có thể tới Decision đó.

## 15. Những lỗi cần nhận ra khi hoàn thiện mô hình

| Lỗi | Dấu hiệu | Cách sửa |
|---|---|---|
| Đảo hướng phụ thuộc | Decision chỉ sang dữ liệu mà nó cần | Nguồn thông tin hướng vào Decision |
| Mọi đường đều có nghĩa “liên quan” | Không giải thích được trường, lời gọi hoặc căn cứ | Chọn I/K/A theo vai trò và ghi nghĩa cụ thể |
| Có K nhưng không gọi hàm | BKM nằm trên hình, logic dùng bản sao | Khớp lời gọi và tham số hoặc bỏ cạnh không có thật |
| Chính sách bị coi là hàm | Tài liệu nối tri thức như chương trình | Tách Knowledge Source và phần logic thực thi |
| Bỏ đầu vào do đã có quyết định trung gian | Nhãn đủ điều kiện bị hiểu như chứa số tiền | Kiểm tra cấu trúc đầu ra và nhu cầu trực tiếp |
| Authority thay kiểm tra quyền | Có nút chức danh nên tự cho phép hành động | Tách nguồn căn cứ, quyền thực tế và sự kiện |
| DRD thay quy trình | Kiểm tra chứng từ/chọn cấp chạy trước điều kiện | Liên kết mô hình với thứ tự và điều kiện gọi |
| Thay tên dữ liệu để đủ sơ đồ | Cấp hiện tại được gọi là lần đầu | Xác minh ý nghĩa, nguồn và phiên bản thật |
| Bỏ nguồn/phiên bản trong góc nhìn lược giản | Không giải thích được quyết định cũ | Giữ liên kết các góc nhìn và dấu vết áp dụng |

Một quan hệ được mô tả tốt luôn đọc thành một câu có thể kiểm tra: quyết định dùng giá trị nào, gọi hàm nào với tham số gì, hoặc phải theo nguồn nào. Khi ba câu ấy khớp với logic và quy trình, DRD trở thành công cụ phân tích có ích thay vì một mạng các ô chỉ nối vì cùng chủ đề.