# Ưu tiên growth experiments theo nút thắt của mô hình tăng trưởng

> **Trọng tâm bài học:** Chọn thí nghiệm tăng trưởng bằng cách nối mục tiêu sản phẩm, mô hình tăng trưởng và bằng chứng về nút thắt, thay vì chọn ý tưởng có điểm số đẹp nhất. **Nguyên tắc cốt lõi:** Chỉ so sánh tác động trên cùng đầu ra, cùng phạm vi và cùng cửa sổ đo; cổng chi phí, chất lượng và quyền riêng tư phải đạt trước khi xếp hạng.

## Mục tiêu học tập

- Mô hình hóa quan hệ giữa acquisition, activation và retention với đơn vị, mẫu số và tuổi cohort nhất quán.
- Chẩn đoán một nút thắt dựa trên dữ liệu hành vi và vấn đề người dùng, phân biệt nó với tỷ lệ thấp nhất trong phễu.
- Tính tác động tăng thêm của các ứng viên, điều chỉnh phạm vi tiếp cận và áp dụng cổng điều kiện trước khi chấm điểm.
- Kiểm tra độ nhạy của thứ hạng khi giả định tác động, công sức hoặc chất lượng dữ liệu thay đổi.
- Lập hồ sơ ưu tiên có giả thuyết, bằng chứng, chỉ số bảo vệ và quyết định tiếp theo có thể kiểm chứng.

Một backlog tăng trưởng có thể chứa hàng chục ý tưởng: đổi màn hình đăng ký, thêm mẫu có sẵn, gửi lời nhắc, mở chương trình giới thiệu, tăng ngân sách quảng cáo. Chấm điểm từng ý tưởng riêng lẻ dễ tạo ra một danh sách trông hợp lý nhưng không giải quyết được lý do sản phẩm tăng trưởng chậm.

Trong quản lý sản phẩm, thứ tự đúng bắt đầu từ vấn đề của người dùng và mô hình tạo ra tăng trưởng: người phù hợp đến từ đâu, họ nhận được giá trị khi nào, vì sao họ quay lại và cơ chế nào giúp giá trị đó mở rộng. Growth experiment là một phép thử có giả thuyết, cách đo và quy tắc ra quyết định, không đơn thuần là một tính năng nhỏ được gắn nhãn thử nghiệm.

Bài học này tập trung vào quyết định **nên kiểm chứng giả thuyết tăng trưởng nào trước**, với nguồn lực hữu hạn và bằng chứng chưa hoàn chỉnh. Mục tiêu là nối được chuỗi lập luận:

> Mục tiêu sản phẩm → mô hình tăng trưởng → nút thắt có bằng chứng → giả thuyết về nguyên nhân → thí nghiệm ưu tiên → quyết định tiếp theo.

## 1. Chọn đầu ra cần cải thiện trước khi tìm nút thắt

“Nâng conversion” chưa phải một mục tiêu đủ rõ. Conversion có thể là từ lượt xem sang đăng ký, từ đăng ký sang nhận giá trị đầu tiên hoặc từ dùng thử sang trả tiền. Mỗi cách hiểu dẫn đến một backlog khác nhau.

Một mục tiêu tăng trưởng cần ít nhất bốn thành phần:

- **Đầu ra:** giá trị hoặc kết quả kinh doanh mà nhóm muốn tăng.
- **Đơn vị:** người dùng, tài khoản, nhóm làm việc, giao dịch hay doanh thu.
- **Khoảng thời gian:** tuần, tháng hoặc một mốc tuổi cohort cụ thể.
- **Ràng buộc:** ngân sách, chất lượng, mức sinh lời, an toàn và trải nghiệm không được đánh đổi quá giới hạn.

Ví dụ: “Tăng số nhóm mới còn thực hiện công việc cốt lõi ở tuần thứ tư, trong giới hạn chi phí thu hút và tải hỗ trợ đã thống nhất” rõ hơn “tăng người dùng hoạt động”.

Đầu ra này không thay thế mọi mục tiêu khác. Một sản phẩm thu phí còn phải quan sát khả năng trả tiền và duy trì doanh thu. Một sản phẩm hai phía có thể bị giới hạn bởi thanh khoản, khả năng đáp ứng hoặc chất lượng bên cung. Chọn đầu ra theo giai đoạn và mô hình kinh doanh, không mặc định mọi sản phẩm đều phải tối ưu đăng ký.

### Phân biệt ba lớp chỉ số

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Chỉ số kết quả | Sản phẩm có tạo ra kết quả mong muốn hơn không? | Số nhóm mới còn nhận giá trị ở W4 |
| Chỉ số dẫn dắt hoặc chẩn đoán | Cơ chế dự kiến có chuyển động không? | Tỷ lệ tạo được chu kỳ công việc tiếp theo |
| Chỉ số bảo vệ | Có gây thiệt hại ở nơi khác không? | Chi phí hỗ trợ trên 100 nhóm, lỗi, hoàn tiền |

Một chỉ số dẫn dắt chỉ đáng dùng làm đại diện khi có bằng chứng phù hợp với quyết định đang đưa ra. Tăng lượt bấm vào nút “Tạo tiếp” chưa đủ để kết luận giữ chân tăng.

## 2. Biến mô hình tăng trưởng thành quan hệ có thể kiểm tra

### 2.1. Mô hình phễu cho một cohort

Với một nhóm làm việc trực tuyến, có thể bắt đầu bằng mô hình đơn giản:

```mermaid
flowchart LR
    Q["Q nhóm mới phù hợp"] --> A{"Kích hoạt trong ngày 0–7?"}
    A -->|"Có: tỷ lệ a"| B["Q × a nhóm đã kích hoạt"]
    A -->|"Không"| C["Chưa kích hoạt trong cửa sổ"]
    B --> D{"Đạt hành vi giá trị ngày 22–28?"}
    D -->|"Có: tỷ lệ r trong nhóm đã kích hoạt"| Y["Y = Q × a × r nhóm đạt W4"]
    D -->|"Không"| E["Chưa đạt kết quả W4"]
```

Công thức của mô hình: `Y = Q × a × r`. Sơ đồ tách cả nhánh không đạt để làm rõ mẫu số ở mỗi bước; không tự động coi mọi nhóm chưa đạt W4 là đã rời bỏ vĩnh viễn.

Trong đó:

- `Q`: số nhóm mới phù hợp trong cohort đăng ký.
- `a`: tỷ lệ nhóm trong cohort đạt mốc kích hoạt trong cửa sổ ngày 0–7 đã định nghĩa.
- `r`: tỷ lệ còn thực hiện hành vi giá trị ở W4, tính trong số nhóm đã kích hoạt.
- `Y`: số nhóm của cohort vừa kích hoạt đúng cửa sổ vừa đạt kết quả W4.

Phải giữ đúng mẫu số. Nếu `r` được tính trên toàn bộ nhóm đăng ký, không được nhân thêm `a` một lần nữa. Nếu số liệu acquisition là lượt truy cập còn activation tính theo tài khoản, cần thêm bước chuyển đổi và quy tắc nối dữ liệu, không nhân trực tiếp hai đại lượng khác đơn vị.

Đây là mô hình của **một cohort**, không phải phương trình hoàn chỉnh cho tổng số nhóm hoạt động của sản phẩm. Để mô tả tổng số nhóm hoạt động qua các tháng, còn phải xét nhóm cũ tiếp tục hoạt động, nhóm rời bỏ và nhóm quay lại.

### 2.2. Mô hình vòng lặp

Một số cơ chế có đầu ra trở thành đầu vào của vòng sau:

```mermaid
flowchart TD
    A["Nhóm nhận giá trị"] --> B["Mời cộng tác viên hoặc chia sẻ kết quả"]
    B --> C["Người phù hợp tiếp xúc với sản phẩm"]
    C --> D["Một phần tạo nhóm mới"]
    D --> E["Nhóm mới nhận được giá trị"]
    E -->|"Có thể tiếp tục mời hoặc chia sẻ"| B
```

Đây là vòng lặp tiềm năng, không phải cam kết mỗi nhóm đều sinh ra một nhóm mới. Cần kiểm chứng cả tỷ lệ qua từng bước lẫn thời gian hoàn thành vòng.

Cần đo từng mắt xích: tỷ lệ chia sẻ, số người tiếp cận có chất lượng, tỷ lệ tạo nhóm mới, tỷ lệ nhóm mới nhận giá trị và thời gian hoàn thành một vòng. Nhiều lượt mời nhưng ít nhóm mới nhận giá trị có thể chỉ tạo thêm thông báo không mong muốn.

Không mặc định cộng số đăng ký do giới thiệu vào acquisition rồi lại tính cùng số đó như một lợi ích độc lập. Khi so sánh thí nghiệm, phải xác định rõ tính một vòng, nhiều vòng hay một khoảng thời gian cố định. Không suy diễn tăng trưởng lũy tiến từ một hệ số giới thiệu chưa được kiểm chứng.

### 2.3. Mô hình là giả thuyết, không phải bản đồ tuyệt đối

Công thức giúp nhìn thấy các quan hệ nhưng thường lược bỏ tương tác:

- Mở rộng quảng cáo có thể làm thay đổi chất lượng người đăng ký và tỷ lệ kích hoạt.
- Giảm ma sát đăng ký có thể đưa vào nhiều người chưa có nhu cầu thực.
- Một thay đổi về giá có thể giảm chuyển đổi nhưng tăng doanh thu thuần và khả năng phục vụ khách hàng.
- Tối ưu phía cầu của marketplace có thể làm thời gian chờ tăng nếu phía cung đã quá tải.

Vì vậy, mỗi đề xuất phải nói rõ biến nào dự kiến thay đổi, biến nào đang tạm giữ nguyên và bằng chứng nào có thể bác bỏ giả định đó.

## 3. Nút thắt không đồng nghĩa với tỷ lệ nhỏ nhất

**Nút thắt tăng trưởng** là giới hạn đang cản trở đầu ra quan trọng trong một phạm vi và giai đoạn cụ thể, có khả năng nới được bằng một can thiệp khả thi. Đây là nhận định cần kiểm chứng, không phải nhãn gắn vĩnh viễn cho một bước trong phễu.

Có ít nhất ba kiểu giới hạn:

1. **Giới hạn về dòng người hoặc nhu cầu:** quá ít người phù hợp đến với sản phẩm.
2. **Giới hạn về khả năng nhận giá trị:** người có nhu cầu đến nhưng không hoàn thành công việc hoặc không có lý do quay lại.
3. **Giới hạn về kinh tế hoặc năng lực phục vụ:** tăng đầu vào làm chi phí, thời gian chờ hoặc chất lượng vượt ngưỡng chấp nhận.

Một tỷ lệ thấp có thể xuất phát từ định nghĩa khắt khe, chu kỳ sử dụng dài hoặc phân khúc vốn không phù hợp. Ngược lại, một bước chuyển đổi đạt 80% vẫn có thể đáng ưu tiên nếu liên quan đến lượng lớn người dùng, có tổn thất giá trị cao và tồn tại một cải tiến nhỏ nhưng chắc chắn.

### Vì sao không chọn máy móc theo tỷ lệ thấp nhất?

Trong mô hình nhân `Y = Q × a × r`, nếu các yếu tố khác giữ nguyên, tăng `a` tương đối 10% hay tăng `r` tương đối 10% đều làm `Y` tăng tương đối 10%. Tỷ lệ nền thấp hơn không tự động có độ nhạy tương đối cao hơn.

Cần xét thêm:

- Có thể cải thiện thực tế bao nhiêu, không chỉ giới hạn lý thuyết.
- Bao nhiêu người hoặc nhóm thực sự chịu tác động.
- Có bằng chứng về một nguyên nhân có thể can thiệp hay chưa.
- Cần bao nhiêu thời gian, tiền và năng lực chuyên môn.
- Có làm xấu bước khác hoặc chất lượng tăng trưởng không.

Phân biệt **điểm rò rỉ lớn**, **nguyên nhân gốc** và **đòn bẩy khả thi**. Chúng có liên quan nhưng không phải cùng một khái niệm.

## 4. Chẩn đoán bằng dữ liệu đúng trước khi xếp hạng ý tưởng

### Bước 1: Kiểm tra khả năng tin vào số liệu

Trước khi dùng một tỷ lệ để chọn ưu tiên, xác minh:

- Sự kiện có biểu thị hành vi thật hay chỉ là việc mở màn hình.
- Đơn vị đếm có nhất quán và đã loại trừ tài khoản nội bộ, bot hoặc bản ghi trùng.
- Cửa sổ đo có đủ cho tất cả cohort; không so cohort đủ bốn tuần với cohort mới hai tuần.
- Múi giờ, phiên bản sản phẩm và thay đổi tracking có tạo ra đứt gãy.
- Có mất dữ liệu do đồng ý theo dõi, thiết bị hoặc kênh acquisition hay không.

Nếu số liệu chưa đáng tin, việc ưu tiên sửa đo lường có thể tạo giá trị hơn một A/B test. Đây là công việc giúp ra quyết định, không được báo cáo như một thí nghiệm đã chứng minh tăng trưởng.

### Bước 2: Phân rã theo nhóm có ý nghĩa

So sánh theo cohort, nguồn đến, nhu cầu sử dụng, quy mô tài khoản hoặc mức độ trưởng thành của khách hàng. Chỉ dùng các lát cắt có lý do sản phẩm, đủ dữ liệu và phù hợp quyền riêng tư.

Ví dụ, giữ chân tổng thể giảm có thể do tỷ trọng kênh mới tăng, trong khi giữ chân của từng kênh không đổi. Khi đó cần xử lý chất lượng acquisition hoặc cách định vị, thay vì mặc định trải nghiệm của mọi người đều xấu đi.

Phân tích lát cắt để tìm giả thuyết không đồng nghĩa đã xác nhận một hiệu ứng. Nếu chọn phân khúc sau khi thấy kết quả đẹp, cần kiểm chứng lại trước khi đưa ra kết luận chắc chắn.

### Bước 3: Kết nối mất mát số lượng với nguyên nhân người dùng

Dữ liệu hành vi cho biết điểm rơi; phỏng vấn, quan sát sử dụng, phản hồi hỗ trợ và phân tích tác vụ giúp hiểu vì sao.

Ví dụ:

- Người dùng bỏ ở bước cấu hình vì chưa hiểu thuật ngữ: vấn đề nhận thức và hướng dẫn.
- Họ hoàn tất cấu hình nhưng không có cộng sự cùng dùng: vấn đề giá trị cấp nhóm.
- Họ dùng tốt lần đầu nhưng mỗi tuần phải thiết lập lại nhiều bước: vấn đề chi phí lặp lại.
- Họ không quay lại vì công việc chỉ phát sinh mỗi quý: có thể đang chọn sai cửa sổ retention.

Một lời giải thích hợp lý vẫn chỉ là giả thuyết cho đến khi có kiểm chứng thích hợp.

### Bước 4: Viết tuyên bố nút thắt

Một tuyên bố hữu ích có cấu trúc:

> Trong [phân khúc và cohort], [đầu ra] bị giới hạn tại [mắt xích], thể hiện bởi [bằng chứng]. Chúng ta nghi ngờ [nguyên nhân người dùng]. Nếu giảm được [rào cản], kỳ vọng [cơ chế tạo giá trị], với điều kiện [giả định và giới hạn].

“Retention thấp” chưa chỉ dẫn được việc gì. “Nhóm đã hoàn tất lần đầu phải dựng lại quy trình cho chu kỳ tuần sau, khiến chi phí tiếp tục cao” đủ cụ thể để tạo nhiều giả thuyết can thiệp và tìm bằng chứng bác bỏ.

## 5. Từ nút thắt đến tập ứng viên thử nghiệm

Không nên đi thẳng từ một chỉ số xấu đến một giải pháp duy nhất. Với cùng rào cản “thiết lập lại quá tốn công”, nhóm có thể xem xét:

- Cho phép tạo chu kỳ tiếp theo từ quy trình đã hoàn tất.
- Cung cấp mẫu phù hợp cho một công việc lặp lại cụ thể.
- Thử dịch vụ hỗ trợ thiết lập thủ công để tìm hiểu nhu cầu trước khi tự động hóa.

Các phương án này có chi phí và câu hỏi học tập khác nhau. Một thử nghiệm hỗ trợ thủ công có thể chứng minh nhu cầu và cơ chế tạo giá trị, nhưng chưa chứng minh giải pháp tự phục vụ sẽ hoạt động ở quy mô lớn.

Mỗi ứng viên cần một giả thuyết có thể bị bác bỏ:

> Vì [bằng chứng về vấn đề], nếu [can thiệp] cho [đối tượng đủ điều kiện], thì [kết quả chính] sẽ cải thiện ít nhất [mức có ý nghĩa] trong [cửa sổ đo], do [cơ chế]. Giả thuyết không được ủng hộ nếu [kết quả hoặc rủi ro đối nghịch].

Giữ tách biệt ba điều:

- **Quan sát:** đã có dữ liệu hoặc bằng chứng ghi nhận.
- **Giải thích:** suy luận về nguyên nhân.
- **Dự báo:** hiệu ứng mong đợi nếu can thiệp có tác dụng.

Không biến phát biểu từ vài cuộc phỏng vấn thành xác suất thành công chính xác. Có thể dùng nó để nâng mức tin cậy tương đối và thiết kế một phép thử rẻ hơn.

## 6. Ưu tiên theo cổng điều kiện trước, điểm số sau

### 6.1. Cổng điều kiện

Trước khi chấm điểm, loại hoặc đưa về bước chuẩn bị những ý tưởng:

- Không liên quan đến mục tiêu và mô hình đã chọn.
- Chưa đo được đầu ra hoặc chưa xác định được nhóm chịu tác động.
- Vi phạm sự đồng ý, quyền riêng tư, an toàn hoặc ràng buộc đã thống nhất.
- Vượt trần chi phí hay năng lực phục vụ mà chưa có phương án xử lý.
- Phụ thuộc vào hạ tầng hoặc dữ liệu chưa sẵn sàng.
- Không thể phân biệt kết quả thử nghiệm với biến động bên ngoài trong thiết kế hiện tại.

Không nên cho “rủi ro nghiêm trọng” một điểm trừ nhỏ rồi để điểm impact cao bù lại. Một số điều kiện là cổng bắt buộc, không phải thành phần có thể đánh đổi.

### 6.2. Ước lượng tác động tăng thêm bằng cùng một đơn vị

Với một thay đổi chỉ tác động vào retention:

```text
ΔY = Q × a × (r_mới − r_hiện_tại)
```

Nếu chỉ một tỷ lệ `s` trong số nhóm đã kích hoạt đủ điều kiện nhận thay đổi:

```text
ΔY = Q × a × s × Δr_trong_nhóm_đủ_điều_kiện
```

Cần ghi rõ `Δr` là số điểm phần trăm hay phần trăm tương đối. Từ 25% lên 30% là tăng **5 điểm phần trăm**, tương đương tăng **20% tương đối**. Nhầm hai cách diễn đạt có thể làm dự báo sai nhiều lần.

Không so trực tiếp “thêm 500 đăng ký” với “thêm 100 nhóm còn dùng ở W4”. Quy đổi về cùng đầu ra trong cùng khoảng thời gian, đồng thời giữ các giả định về chuyển đổi và chất lượng người dùng đi kèm.

### 6.3. Dùng điểm số như công cụ thảo luận

Một cách sàng lọc đơn giản là:

```text
Điểm sàng lọc = (Tác động tăng thêm nếu giả thuyết đúng × Hệ số tin cậy)
               / Công sức thực hiện
```

Có thể mượn cấu trúc từ RICE hoặc ICE, nhưng phải định nghĩa từng thành phần trước khi dùng:

| Thành phần | Cách dùng hữu ích | Lỗi thường gặp |
|---|---|---|
| Tác động | Đầu ra tăng thêm trong một cohort hoặc kỳ đo cố định | Dùng điểm 1–10 không có đơn vị rồi coi là dự báo |
| Phạm vi | Số đối tượng thực sự đủ điều kiện và có thể tiếp xúc | Đếm toàn bộ khách hàng cho một tính năng ít người thấy |
| Tin cậy | Mức hỗ trợ của dữ liệu, nghiên cứu và thử nghiệm trước | Chấm cao vì người đề xuất thuyết phục |
| Công sức | Tổng công sức liên chức năng, có phần đo lường và phân tích | Chỉ tính thời gian viết giao diện |
| Thời gian học | Bao lâu mới có kết quả đủ để ra quyết định | Đồng nhất một tuần xây dựng với một tuần có kết luận |
| Chi phí và rủi ro | Ngân sách, vận hành, khả năng đảo ngược, tác động xấu | Giấu tiền quảng cáo ngoài mẫu số rồi gọi là rẻ |

Nếu tác động đã tính từ số người chịu tác động, không nhân thêm reach một lần nữa. Nếu đã dùng giá trị kỳ vọng có cân nhắc xác suất, không tiếp tục nhân confidence để tránh tính bất định hai lần.

“Hệ số tin cậy” chủ quan là một cách điều chỉnh ưu tiên, không mặc nhiên là xác suất đã được hiệu chuẩn. Không báo cáo tổng điểm này như dự báo cam kết với ban lãnh đạo.

### 6.4. Kiểm tra độ nhạy của thứ hạng

Với mỗi ứng viên quan trọng, ghi một khoảng tác động thấp, cơ sở và cao. Nếu hai ứng viên đổi thứ hạng chỉ vì chỉnh nhẹ một giả định, chúng nên được coi là gần tương đương. Có thể ưu tiên ứng viên:

- Giải đáp được bất định có thể thay đổi nhiều quyết định tiếp theo.
- Có chi phí hủy bỏ thấp hơn.
- Cần ít thời gian chờ hơn để học.
- Khớp nguồn lực đang sẵn có hơn.

Không cần tạo vẻ chính xác bằng nhiều chữ số thập phân khi nền tảng vẫn là một giả định yếu.

## 7. Sản phẩm mẫu: hồ sơ ưu tiên phép thử cho BảngViệc

**Toàn bộ tên gọi, dữ kiện và giới hạn dưới đây là giả định phục vụ học tập**, không phải benchmark thị trường.

### 7.1. Dữ kiện và đơn vị

Sản phẩm BảngViệc phục vụ nhóm có công việc lặp lại hằng tuần. Đơn vị phân tích là **nhóm làm việc**, không phải thành viên riêng lẻ.

Trong một cohort đăng ký đã đủ thời gian quan sát:

| Đại lượng | Định nghĩa | Giá trị |
|---|---|---:|
| Q | Nhóm mới phù hợp, đã loại nội bộ và trùng lặp | 10.000 nhóm |
| a | Hoàn tất quy trình đầu tiên có ít nhất hai thành viên thực hiện, trong ngày 0–7 | 40% |
| r | Có quy trình được hoàn tất trong ngày 22–28, trong số nhóm đã kích hoạt | 25% |
| Y | Nhóm của cohort đạt kết quả W4 | 1.000 nhóm |

Tính toán:

```text
Nhóm kích hoạt = 10.000 × 40% = 4.000
Nhóm đạt W4    = 4.000 × 25%  = 1.000
```

Dữ liệu tác vụ và phản hồi gợi ý việc thiết lập lại quy trình là một rào cản sau lần dùng đầu. Nhóm sản phẩm **tạm xác định** retention sau kích hoạt là nút thắt đáng ưu tiên kiểm chứng. Chưa thể kết luận tính năng sao chép quy trình chắc chắn giải quyết được nó.

### 7.2. Các ứng viên quy về cùng đầu ra

Các mức cải thiện trong bảng là **giả định nếu can thiệp có tác dụng**, không phải kết quả thử nghiệm. Mỗi dòng được tính độc lập với đường cơ sở; chưa tính cộng dồn các thay đổi.

| Mã | Can thiệp và giả định | Tác động tăng thêm trên một cohort tương đương |
|---|---|---:|
| E1 | Checklist giúp a từ 40% lên 44%, r giữ 25% | 10.000 × 4% × 25% = 100 nhóm W4 |
| E2 | Tạo chu kỳ tiếp theo từ quy trình đã hoàn tất, r từ 25% lên 30%, a giữ 40% | 10.000 × 40% × 5% = 200 nhóm W4 |
| E3 | Tăng chi quảng cáo để có thêm 2.000 nhóm phù hợp, a và r giữ nguyên | 2.000 × 40% × 25% = 200 nhóm W4 |
| E4 | Đổi vị trí lời mời cộng tác, tạo thêm 500 nhóm mới phù hợp, a và r giữ nguyên | 500 × 40% × 25% = 50 nhóm W4 |

E4 chỉ tính nhóm mới phát sinh tăng thêm trong phạm vi giả định; không tính người đã có trong cohort hoặc lợi ích của các vòng giới thiệu tiếp theo. Trong thực tế cần đo ảnh hưởng lan truyền giữa các nhóm và kiểm tra chất lượng của các nhóm được giới thiệu.

### 7.3. Cổng chi phí làm thay đổi quyết định

Giả sử nhóm đặt trần chi phí tăng thêm là **150.000 đồng cho một nhóm mới đạt W4** trong phép thử mở rộng quảng cáo. Đây là chỉ số chi phí của tình huống này, không phải CAC chuẩn cho khách trả tiền.

E3 cần thêm 40 triệu đồng ngân sách:

```text
Chi phí tăng thêm / nhóm W4 tăng thêm
= 40.000.000 / 200
= 200.000 đồng / nhóm
```

E3 không qua cổng chi phí ở kịch bản cơ sở. Không đưa E3 lên đầu chỉ vì có thể triển khai nhanh. Nếu chi phí, chất lượng nguồn vào hoặc giả định chuyển đổi thay đổi đáng kể, nhóm có thể đánh giá lại sau.

### 7.4. Sàng lọc các ứng viên còn lại

Công sức dưới đây dùng cùng đơn vị người-tuần của nhóm liên chức năng. Khoản tiền quảng cáo của E3 được xét riêng ở cổng chi phí, không bị xem như miễn phí.

| Mã | ΔY cơ sở | Hệ số tin cậy minh họa | Công sức | Điểm gần đúng | Kết luận ban đầu |
|---|---:|---:|---:|---:|---|
| E1 | 100 | 0,80 | 1 | 80 | Ứng viên tiếp theo |
| E2 | 200 | 0,70 | 1,5 | 93 | Ưu tiên chuẩn bị thử nghiệm |
| E3 | 200 | 0,70 | 1 | 140 | Không qua cổng chi phí |
| E4 | 50 | 0,40 | 0,5 | 40 | Chưa ưu tiên |

E2 được chọn vì nối trực tiếp với rào cản sau lần dùng đầu, có tác động cơ sở đáng kể và chi phí chấp nhận được. Tuy nhiên, E2 không thắng chắc chỉ nhờ điểm 93. Nếu hiệu ứng retention chỉ là 2 điểm phần trăm:

```text
ΔY = 10.000 × 40% × 2% = 80
Điểm E2 ≈ 80 × 0,70 / 1,5 ≈ 37
```

Khi ấy E1 hấp dẫn hơn theo cùng cách chấm. Việc thứ hạng thay đổi cho thấy nhóm cần làm rõ bất định về cơ chế lặp lại và chốt thiết kế đo lường, thay vì tranh luận thêm về vài điểm confidence.

### 7.5. Không cộng tác động một cách máy móc

Nếu E1 và E2 cùng đạt đúng giả định, đồng thời không ảnh hưởng xấu lẫn nhau:

```text
Y_mới = 10.000 × 44% × 30% = 1.320
ΔY    = 1.320 − 1.000 = 320 nhóm
```

Kết quả không phải 100 + 200 = 300 vì có phần tương tác nhân bằng 20 nhóm. Trong thực tế, hai thay đổi còn có thể ảnh hưởng hành vi của nhau, nên không được dùng 320 như kết quả chắc chắn trước khi kiểm chứng. Nếu chạy đồng thời trên cùng đối tượng, cần thiết kế để tách hiệu ứng hoặc chấp nhận chỉ đánh giá được cả gói thay đổi.

### 7.6. Sản phẩm đầu ra: biên bản ưu tiên có thể bàn giao

Đầu ra của tình huống không phải lời hứa triển khai E2 rộng rãi mà là **quyết định cấp nguồn lực để chuẩn bị kiểm chứng E2**. Người chịu trách nhiệm sản phẩm có thể bàn giao nguyên hồ sơ sau cho thiết kế, kỹ thuật và phân tích dữ liệu:

| Trường quyết định | Nội dung đã chốt trong tình huống giả định |
|---|---|
| Kết quả và phạm vi | Tăng số nhóm mới phù hợp đạt W4 trên một cohort tương đương 10.000 nhóm; chỉ đọc cohort đủ ngày 22–28 |
| Đường cơ sở | 4.000 nhóm kích hoạt; 1.000 nhóm đạt W4; r có mẫu số là nhóm đã kích hoạt |
| Bằng chứng và bất định | Dữ liệu tác vụ, phản hồi cho thấy công thiết lập lại; chưa chứng minh đây là nguyên nhân tạo ra chênh lệch retention |
| Quyết định ưu tiên | Chuẩn bị E2 trước, giữ E1 làm ứng viên kế tiếp, E4 chờ; E3 không qua cổng chi phí trong kịch bản cơ sở |
| Lý do chọn E2 | Nối trực tiếp rào cản người dùng, dự báo cơ sở thêm 200 nhóm W4; điểm sàng lọc khoảng 93 không phải cam kết hiệu ứng |
| Việc giao tiếp theo | Thiết kế xác minh luồng tạo chu kỳ; kỹ thuật rà soát nhận diện nhóm và sự kiện; phân tích chốt mẫu số, cỡ mẫu và thời điểm đọc; người phụ trách sản phẩm duyệt kế hoạch trước khi chạy |
| Bằng chứng phải bổ sung | Phạm vi nhóm thực sự có công việc lặp lại; khả năng tăng r 5 điểm phần trăm; mức hiệu ứng đáng triển khai và ngưỡng chỉ số bảo vệ |
| Quy tắc tái ưu tiên | Nếu dự báo hợp lý của E2 chỉ còn tăng r 2 điểm phần trăm, dùng điểm khoảng 37 và xem xét E1 điểm 80 trước |
| Điểm kết thúc của quyết định hiện tại | Hồ sơ chuẩn bị được giao; chưa phân bổ thử nghiệm và chưa mở rộng tính năng khi kế hoạch đo lường chưa được duyệt |

**Ba lựa chọn thiết kế cần bảo vệ:**

1. **Dùng nhóm đạt W4 làm đầu ra chung:** E1, E2 và acquisition được quy đổi về cùng giá trị theo cohort, tránh để số đăng ký lớn lấn át khả năng nhận giá trị thật.
2. **Tách cổng chi phí khỏi điểm số:** E3 bị giữ lại dù điểm 140 cao nhất, vì chi phí 200.000 đồng/nhóm W4 vượt trần 150.000 đồng. Điểm cao không mua được quyền bỏ qua ràng buộc.
3. **Phân biệt ưu tiên với quyền chạy thử:** E2 đứng đầu chỉ mở công việc chuẩn bị; các điều kiện đo lường còn thiếu không bị che bằng confidence 0,70. Nhờ vậy nhóm không chạy một phép thử chưa thể trả lời câu hỏi.

**Nhánh ngoại lệ và điều kiện nghiệm thu hồ sơ:**

| Given — điều kiện đã có | When — phát hiện hoặc kiểm tra | Then — quyết định bắt buộc |
|---|---|---|
| Đường cơ sở đã hợp lệ, các giả định ở bảng 7.4 còn giữ | Hoàn tất sàng lọc và kiểm tra cổng | Ưu tiên chuẩn bị E2; không ghi “E2 đã làm tăng retention” |
| E3 cần 40 triệu đồng để có 200 nhóm W4 tăng thêm | So chi phí đơn vị với trần 150.000 đồng | Giữ E3 ngoài lịch thử hiện tại; chỉ mở lại khi chi phí hoặc giả định có bằng chứng mới |
| Sự kiện hoàn tất quy trình có bản ghi trùng, chưa biết mức ảnh hưởng | Không tái lập được tỷ lệ nền 25% | Tạm khóa thứ hạng phụ thuộc dữ liệu này, sửa và đối soát tracking trước; không tự coi chênh lệch là tăng trưởng |
| Sau nghiên cứu, chỉ 30% nhóm kích hoạt đủ điều kiện dùng E2 | Ước tính lại phạm vi | Dùng 10.000 × 40% × 30% × 5% = 60 nhóm W4, điểm 28; so lại với E1 điểm 80 nếu phạm vi E1 không đổi |

Từ dữ kiện đầu vào đến hồ sơ này đã có chuỗi hoàn chỉnh: xác định kết quả → chẩn đoán rào cản → lập ứng viên → quy đổi tác động → áp dụng cổng → kiểm tra độ nhạy → bàn giao quyết định cùng điều kiện mở lại. Kết quả đo thí nghiệm sau đó sẽ quay về cập nhật mô hình theo mục 11.

## 8. Chuyển ứng viên ưu tiên thành phép thử đủ để quyết định

Điểm ưu tiên chỉ quyết định nên dành sự chú ý cho ý tưởng nào. Trước khi triển khai cần một bản mô tả phép thử, tránh tình trạng xây xong mới tìm chỉ số có lợi.

### Thẻ thí nghiệm E2 minh họa

| Mục | Nội dung dự kiến |
|---|---|
| Vấn đề | Nhóm có công việc lặp lại phải dựng lại quy trình sau lần hoàn tất đầu |
| Giả thuyết | Cho tạo chu kỳ tiếp theo từ quy trình vừa hoàn tất sẽ giảm công thiết lập và tăng khả năng tiếp tục nhận giá trị |
| Đối tượng | Nhóm phù hợp đã kích hoạt trong ngày 0–7, trước khi được phân vào biến thể |
| Can thiệp | Một cách tạo chu kỳ tiếp theo có thể phát hiện tại ngữ cảnh hoàn tất quy trình |
| Đối chứng | Trải nghiệm hiện tại |
| Đơn vị phân bổ | Nhóm làm việc, để các thành viên cùng nhóm dùng cùng một biến thể |
| Chỉ số chính | Tỷ lệ nhóm đạt hành vi giá trị trong ngày 22–28 tính từ đăng ký |
| Chỉ số chẩn đoán | Tỷ lệ tạo chu kỳ tiếp theo, thời gian thiết lập, tỷ lệ hoàn tất chu kỳ đó |
| Chỉ số bảo vệ | Lỗi tạo quy trình, quy trình trùng ngoài ý muốn, yêu cầu hỗ trợ trên 100 nhóm |
| Mức cải thiện cơ sở | 5 điểm phần trăm, là dự báo lập kế hoạch chứ chưa phải kết quả |
| Mức đáng triển khai | Cần thống nhất trước với chi phí và giá trị; có thể khác dự báo cơ sở |
| Trách nhiệm | Một người chịu trách nhiệm quyết định, cùng thiết kế, kỹ thuật và phân tích dữ liệu |

### Những kiểm tra thiết kế quan trọng

**Phân bổ trước khi chịu can thiệp.** Với E2, kích hoạt là điều kiện có trước khi phân bổ nên có thể dùng làm điều kiện vào thử nghiệm. Với E1, checklist có thể làm thay đổi kích hoạt, vì vậy không chỉ so W4 giữa những người đã kích hoạt sau can thiệp rồi coi đó là hiệu ứng chung. Cần phân tích trên quần thể được phân bổ phù hợp để tránh lựa chọn nhóm dựa vào chính kết quả can thiệp.

**Đủ thời gian nhận kết quả.** Một thay đổi mất 1,5 người-tuần xây dựng vẫn có thể cần nhiều tuần tuyển mẫu và chờ W4. Không tuyên bố thắng sau vài ngày dựa vào lượt bấm. Khi tuyển cohort đăng ký liên tục trong bốn tuần, thời điểm đọc đủ W4 của cohort cuối có thể gần tám tuần từ lúc bắt đầu, tùy lịch tuyển và định nghĩa cửa sổ.

**Đủ khả năng phân biệt hiệu ứng.** Kế hoạch cần tỷ lệ nền, mức hiệu ứng nhỏ nhất cần phát hiện, cỡ mẫu, thời gian và cách xử lý nhiều chỉ số. Số liệu 4.000 nhóm kích hoạt trong ví dụ không tự động chứng minh mọi thiết kế đều đủ lực thống kê. Khi cỡ mẫu thiếu, cân nhắc thử nghiệm cơ chế nhỏ hơn hoặc phương pháp khác, đồng thời hạ mức chắc chắn của kết luận.

**Giảm nhiễu và ảnh hưởng chéo.** Không để cùng một nhóm lúc thấy đối chứng, lúc thấy biến thể. Nếu một người tham gia nhiều nhóm hoặc lời mời ảnh hưởng nhóm khác, cần đánh giá mức lan truyền và chọn cách phân bổ phù hợp. Giữ nhận diện biến thể ổn định và ghi nhận thay đổi sản phẩm diễn ra cùng thời gian.

**Thống nhất cách đọc kết quả.** Chốt trước thời điểm phân tích và cách xử lý theo dõi giữa kỳ. Không liên tục dừng ở lần đầu thấy một chỉ số có ý nghĩa thống kê theo phương pháp vốn không hỗ trợ cách đọc đó.

## 9. Dành chỗ cho giá trị học tập nhưng không dùng nó để biện hộ mọi ý tưởng

Một phép thử có tác động trực tiếp nhỏ vẫn đáng làm nếu giải đáp bất định lớn với chi phí thấp.

Ví dụ: nhóm chưa biết người dùng thực sự cần công việc lặp lại hay chỉ dùng một lần. Hỗ trợ thủ công một số nhóm tạo chu kỳ thứ hai có thể giúp quan sát:

- Họ có thực sự phát sinh công việc tiếp theo không.
- Bước nào tốn công và vì sao.
- Việc giảm công thiết lập có dẫn đến hoàn tất công việc hay chỉ tạo thêm bản nháp.

Giá trị học tập cao khi kết quả có khả năng **đổi quyết định**: đầu tư vào khả năng lặp lại, chuyển sang phân khúc khác hoặc dừng hướng này. Một cuộc thử không có quyết định tiếp theo rõ ràng không trở nên đáng ưu tiên chỉ vì “chắc chắn sẽ học được gì đó”.

Có thể đặt câu hỏi thực dụng:

> Nếu kết quả tốt, chúng ta sẽ làm gì khác? Nếu kết quả xấu, chúng ta sẽ ngừng hoặc thay đổi điều gì?

Nếu hai câu trả lời dẫn đến cùng một hành động, phép thử có thể chưa cần thiết hoặc chưa được thiết kế đúng.

## 10. Xếp lịch theo danh mục, không chạy tối đa số lượng

Sau khi chọn ứng viên, cần xét nguồn lực và khả năng đo lường:

- Một thay đổi hạ tầng đo lường có thể phải đi trước phép thử sản phẩm.
- Hai thử nghiệm cùng sửa trải nghiệm khởi đầu có thể cạnh tranh cùng lượng mẫu.
- Hai thí nghiệm trên đối tượng tách biệt có thể chạy song song nếu không gây ảnh hưởng chéo đáng kể.
- Phép thử có thời gian chờ dài có thể khởi động trước, trong lúc nhóm làm nghiên cứu hoặc chuẩn bị ứng viên tiếp theo.

Không có tỷ lệ phân bổ cố định phù hợp cho mọi nhóm. Có thể chia danh mục thành các hướng: xử lý nút thắt hiện tại, giảm bất định quan trọng, và kiểm tra một cơ hội tăng trưởng mới. Tỷ trọng phụ thuộc vào mức trưởng thành của sản phẩm, độ tin cậy mô hình và nguồn lực thực tế.

Với BảngViệc, một kế hoạch hợp lý là hoàn thiện đo lường và thử E2; trong thời gian chờ W4, xác minh giả định của E1 hoặc nghiên cứu chất lượng đầu vào. Không thay đổi cùng trải nghiệm của nhóm thử E2 một cách tùy tiện chỉ để giữ đội ngũ luôn có tính năng mới được phát hành.

Cũng cần phân biệt:

- **Backlog thí nghiệm:** các giả thuyết đang chờ kiểm chứng.
- **Lộ trình sản phẩm:** các vấn đề và kết quả ưu tiên trong một khoảng thời gian.
- **Cam kết ra mắt:** thay đổi đã đủ bằng chứng và đủ điều kiện vận hành để phát hành rộng.

Một ý tưởng đứng đầu backlog thử nghiệm chưa phải lời hứa đưa tính năng vào lộ trình ra mắt chính thức.

## 11. Đọc kết quả để cập nhật mô hình và thứ tự ưu tiên

Sau phép thử, không chỉ ghi “win” hoặc “lose”. Cần cập nhật ba lớp:

1. **Hiệu ứng:** đầu ra tăng bao nhiêu, độ bất định thế nào, có tổn hại chỉ số bảo vệ không.
2. **Cơ chế:** bằng chứng có phù hợp lý do người dùng dự kiến thay đổi hành vi không.
3. **Mô hình:** nút thắt còn ở đó, đã dịch chuyển hay ban đầu nhận định sai.

| Kết quả | Diễn giải cần xem xét | Hành động phù hợp |
|---|---|---|
| Chỉ số chính cải thiện đủ ý nghĩa, bảo vệ ổn | Có bằng chứng ủng hộ can thiệp trong phạm vi đã thử | Cân nhắc mở rộng từng bước, theo dõi tác động thực tế |
| Chỉ số dẫn dắt tăng nhưng W4 không tăng | Hành vi trung gian chưa tạo giá trị bền hoặc giả thuyết cơ chế sai | Xem lại chuỗi nhân quả, không công bố thắng theo lượt bấm |
| Ước lượng tích cực nhưng khoảng bất định rộng | Chưa đủ thông tin để kết luận hiệu ứng đạt mức đáng triển khai | Chọn tiếp tục, thiết kế lại hoặc dừng theo giá trị thông tin và chi phí |
| Kết quả gần bằng không với độ chính xác đủ | Hiệu ứng lớn kỳ vọng không được ủng hộ trong điều kiện đã thử | Hạ ưu tiên giải pháp, cân nhắc nguyên nhân hoặc hướng khác |
| Hiệu ứng chính tốt nhưng tổn hại vượt ngưỡng | Lợi ích đi kèm đánh đổi không chấp nhận được | Không mở rộng theo kế hoạch cũ; sửa thiết kế hoặc dừng |

“Không có ý nghĩa thống kê” không đồng nghĩa đã chứng minh không có tác dụng. Ngược lại, một hiệu ứng có ý nghĩa thống kê rất nhỏ vẫn có thể không đáng chi phí vận hành.

Giả sử E2 thật sự đưa `r` lên 30% sau khi triển khai và đo lại ổn định. Khi đánh giá E1 tiếp theo, đầu ra dự kiến với mức tăng activation 4 điểm phần trăm phải dùng đường cơ sở mới:

```text
ΔY_E1_mới = 10.000 × 4% × 30% = 120 nhóm W4
```

Không giữ nguyên dự báo 100 nhóm từ mô hình cũ. Đồng thời, chất lượng nguồn vào, phản hồi người dùng và chi phí vận hành có thể đã thay đổi. Ưu tiên là quyết định cập nhật theo bằng chứng, không phải một bảng điểm dùng nguyên cả quý.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn retention chỉ vì 25% thấp hơn activation 40% | Nhầm tỷ lệ thấp với đòn bẩy khả thi; có thể đầu tư vào chỗ khó thay đổi mà ít giá trị | So cùng ΔY, phạm vi và công sức. Sai: “25% thấp nhất nên làm trước”. Đúng: “Can thiệp này có cơ chế và bằng chứng để tăng r trong nhóm đủ điều kiện” |
| Nhân thêm a khi r đã đo trên toàn bộ nhóm đăng ký | Trộn mẫu số làm tính thiếu đầu ra và sai thứ hạng | Viết mẫu số cạnh từng tỷ lệ. Nếu tỷ lệ W4 trên toàn bộ Q là 10%, dùng Q × 10%, không dùng Q × 40% × 10% |
| Áp mức tăng 5 điểm phần trăm của 30% nhóm đủ điều kiện cho mọi nhóm kích hoạt | Bỏ qua phạm vi làm dự báo E2 bị thổi từ 60 lên 200 nhóm W4 | Thêm hệ số 30% đúng một lần; xác minh eligibility có trước can thiệp và không chọn theo kết quả |
| Đổi 25% thành 30% rồi ghi tăng 5% tương đối | Nhầm điểm phần trăm với phần trăm tương đối làm đội dữ liệu và sản phẩm dự báo khác nhau | Ghi tăng 5 điểm phần trăm, tương đương tăng 20% tương đối; đưa 0,05 vào công thức chênh lệch tuyệt đối |
| Để E3 điểm 140 thắng cổng chi phí | Coi ràng buộc cứng là điểm trừ có thể bù; tăng đầu vào nhưng vượt năng lực chi trả | Kiểm cổng trước. Với 40 triệu/200 = 200.000 đồng, giữ E3 ngoài lịch khi trần là 150.000 đồng |
| Dùng confidence 0,70 như xác suất thành công chính xác hoặc nhân reach hai lần | Lẫn điểm thảo luận với mô hình xác suất và không kiểm đơn vị; tạo độ chính xác giả | Ghi nguồn bằng chứng cho confidence; nếu ΔY đã gồm số nhóm chịu tác động thì không nhân reach lần nữa; trình bày khoảng thấp/cơ sở/cao |
| Kết luận thắng theo lượt bấm hoặc kết luận thua từ cohort chưa đủ W4 | Đọc chỉ số sớm dễ thấy hơn thay cho giá trị đích; có thể mở rộng thay đổi không giữ chân | Giữ lượt bấm là chẩn đoán, chờ đúng cửa sổ và kế hoạch phân tích. Nếu bất định còn rộng, ghi “chưa đủ kết luận”, không đổi sang chỉ số đẹp hơn |

## Bài thực hành

Các bài dưới đây là tình huống học tập độc lập. Không cộng dồn các can thiệp giữa bài; mọi mức tác động dự kiến đều là giả định, chưa phải kết quả đo.

### Bài 1 — Quy đổi về đầu ra chung

Một cohort có Q = 2.000 nhóm phù hợp, a = 60%, r = 20% trong số nhóm đã kích hoạt. Ứng viên A thêm 200 nhóm phù hợp với a và r giữ nguyên; ứng viên B tăng a từ 60% lên 63%, Q và r giữ nguyên.

**Yêu cầu đầu ra:** Tính Y cơ sở và ΔY của từng ứng viên. Viết hai câu giải thích vì sao chưa thể chọn can thiệp retention chỉ do r thấp nhất, và cần thêm loại bằng chứng nào trước khi ưu tiên A hay B.

### Bài 2 — Xử lý phạm vi tiếp cận

Dùng riêng đường cơ sở BảngViệc trong mục 7, chưa triển khai bất kỳ ứng viên nào. Giả sử E1 chỉ tiếp cận được 50% số nhóm mới; trong nhóm được tiếp cận, activation tăng từ 40% lên 44%. Retention vẫn 25%, không có ảnh hưởng lan truyền. E2 giữ dự báo tăng retention từ 25% lên 30%, nhưng chỉ 30% nhóm đã kích hoạt đủ điều kiện dùng can thiệp. Các nhóm ngoài phạm vi mỗi thay đổi giữ nguyên hành vi.

Confidence và công sức: E1 là 0,80 và 1 người-tuần; E2 là 0,70 và 1,5 người-tuần.

**Yêu cầu đầu ra:**

1. Tính số nhóm W4 tăng thêm của E1 và E2.
2. Tính lại điểm sàng lọc và xếp thứ tự hai ứng viên.
3. Nêu một dữ kiện cần xác minh trước khi quyết định chọn ứng viên đứng đầu.

### Bài 3 — Chặn quyết định khi cohort chưa trưởng thành

Nhóm dữ liệu có cohort A đã đủ 28 ngày: 1.600 nhóm kích hoạt, 400 nhóm đạt giá trị W4. Cohort B mới 14 ngày: 1.200 nhóm kích hoạt, 120 nhóm đã quay lại trong 14 ngày đầu. Một đề xuất gộp hai cohort thành “r W4 = 520/2.800” và chấm điểm cao cho thí nghiệm nhắc quay lại vì tỷ lệ này thấp hơn 25%. Dữ liệu sự kiện đầy đủ, nhưng chưa có kết quả ngày 22–28 của B.

**Yêu cầu đầu ra:** Chỉ ra sai lệch trong mẫu số/cửa sổ đo; tính r W4 có thể sử dụng hiện tại; viết quyết định ưu tiên tạm thời và hai việc cần làm để đánh giá lại. Không tự suy ra W4 của B từ số quay lại 14 ngày.

### Bài 4 — Lập hồ sơ ưu tiên tổng hợp

Sản phẩm học theo nhóm có Q = 8.000 nhóm phù hợp mỗi cohort, a = 50%, r = 30% trong số đã kích hoạt. Ba ứng viên được đánh giá độc lập trên đường cơ sở này:

| Mã | Giả định cơ sở nếu can thiệp hiệu quả | Confidence | Công sức | Thời gian có thể ra quyết định |
|---|---|---:|---:|---|
| A | Mẫu lộ trình bài đầu tăng a thêm 2 điểm phần trăm cho toàn bộ Q | 0,80 | 0,5 người-tuần | 4 tuần |
| B | Nhắc lịch tự chọn tăng r thêm 4 điểm phần trăm trong 80% nhóm đã kích hoạt đủ điều kiện | 0,60 | 1 người-tuần | 8 tuần |
| C | Quảng cáo thêm 1.000 nhóm phù hợp, a và r giữ nguyên; cần 45 triệu đồng | 0,90 | 0,5 người-tuần | 4 tuần |

Trần chi phí tăng thêm cho quảng cáo là 200.000 đồng/nhóm W4. B chỉ được gửi nhắc khi có đồng ý; nếu thử nghiệm sau này làm tỷ lệ tắt nhắc tăng hơn 2 điểm phần trăm so với đối chứng thì không mở rộng theo kế hoạch cũ. Đo lường, quyền riêng tư và nguồn lực của A được xác nhận sẵn sàng. B chưa kiểm chứng được việc nhắc lịch tạo giá trị học thật; kịch bản thấp chỉ tăng r 1 điểm phần trăm. Mọi điều kiện khác ngang nhau.

**Yêu cầu đầu ra:** Lập bảng ΔY, điểm và cổng của ba ứng viên; đề xuất thứ tự chuẩn bị kèm kiểm tra độ nhạy cho B. Viết một giả thuyết có thể bác bỏ cho A và một quy tắc không mở rộng cho B. Kết thúc bằng hồ sơ quyết định 4–6 dòng, phân biệt ưu tiên chuẩn bị với cam kết ra mắt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- Y cơ sở = 2.000 × 60% × 20% = **240 nhóm W4**.
- A: ΔY = 200 × 60% × 20% = **24 nhóm W4**.
- B: ΔY = 2.000 × 3% × 20% = **12 nhóm W4**.
- r thấp không tự chứng minh retention có cải tiến khả thi: trong mô hình nhân, cùng mức tăng tương đối của a hoặc r tạo cùng mức tăng tương đối của Y nếu các yếu tố khác giữ nguyên. Trước khi chọn A hay B phải xác minh chất lượng nguồn đến, bằng chứng nguyên nhân, chi phí, công sức và thời gian học; A có ΔY dự kiến cao hơn nhưng chưa đủ dữ kiện để kết luận ưu tiên cuối cùng.

### Bài 2

- E1: 10.000 × 50% × 4% × 25% = **50 nhóm W4** tăng thêm; điểm = 50 × 0,80 / 1 = **40**.
- E2: 10.000 × 40% × 30% × 5% = **60 nhóm W4** tăng thêm; điểm = 60 × 0,70 / 1,5 = **28**.
- E1 đứng trước E2 theo phép sàng lọc. Có thể cần xác minh 50% tiếp cận thực sự là nhóm có thể hưởng tác động activation 4 điểm phần trăm, hoặc liệu những nhóm đó có r = 25% như giả định. Lý do là phạm vi và chất lượng nhóm chịu tác động quyết định ΔY, không chỉ số người thấy giao diện.
- Không lấy mức tăng 5 điểm phần trăm trong phân khúc đủ điều kiện áp cho toàn bộ nhóm đã kích hoạt. Mỗi hệ số phạm vi chỉ được tính một lần.

### Bài 3

- 520/2.800 ≈ 18,6% trộn hai cửa sổ và hai hành vi: đạt W4 của A với quay lại trong 14 ngày của B. Tỷ lệ này không phải retention W4; chia cùng mẫu số kích hoạt không khắc phục được sai lệch thời gian.
- r W4 có thể dùng hiện tại của A là 400/1.600 = **25%**. Chưa có r W4 của B; không ghi nhận các nhóm B chưa đến cửa sổ W4 thành thất bại.
- **Quyết định tạm thời:** Không dùng mức 18,6% để kết luận retention suy giảm hoặc nâng ưu tiên thí nghiệm nhắc. Giữ nhận định về B là chưa đủ dữ liệu, thay vì kết luận thí nghiệm không đáng làm.
- Việc 1: Tách báo cáo theo cohort và tuổi quan sát, dùng cùng hành vi ngày 22–28 trên nhóm đã kích hoạt ngày 0–7. Việc 2: Chờ B đủ cửa sổ, đối chiếu thêm cơ cấu nguồn đến trước khi tính lại tác động và thứ hạng; khác biệt phân khúc có thể giải thích mức r khác nhau.

### Bài 4

Y cơ sở = 8.000 × 50% × 30% = **1.200 nhóm W4**.

| Mã | ΔY cơ sở | Điểm cơ sở | Kết luận cổng |
|---|---:|---:|---|
| A | 8.000 × 2% × 30% = 48 | 48 × 0,80 / 0,5 = 76,8 | Sẵn sàng chuẩn bị |
| B | 8.000 × 50% × 80% × 4% = 128 | 128 × 0,60 / 1 = 76,8 | Phải bảo đảm đồng ý và kế hoạch bảo vệ trước khi chạy |
| C | 1.000 × 50% × 30% = 150 | 150 × 0,90 / 0,5 = 270 | Không qua cổng: 45 triệu/150 = 300.000 đồng, cao hơn trần 200.000 đồng |

- A và B bằng điểm ở cơ sở, không phải bằng hiệu ứng. Với B chỉ tăng r 1 điểm phần trăm, ΔY = 8.000 × 50% × 80% × 1% = **32**, điểm **19,2**. Thứ hạng không bền; với dữ kiện sẵn sàng và thời gian học 4 tuần thay vì 8 tuần, chọn chuẩn bị A trước là có cơ sở.
- Giả thuyết mẫu cho A: “Với các nhóm mới phù hợp được phân bổ trước can thiệp, mẫu lộ trình giảm chi phí bắt đầu, nên tỷ lệ kích hoạt ngày 0–7 dự kiến từ 50% lên 52%, và tỷ lệ đạt W4 trên toàn bộ nhóm được phân bổ dự kiến từ 15% lên 15,6%, khi chất lượng giữ chân không giảm.” Đây là mục tiêu kiểm chứng, không phải lời hứa; nếu kế hoạch phân tích cho thấy không đạt mức cải thiện đáng triển khai đã chốt hoặc bảo vệ xấu đi thì không mở rộng theo giả thuyết này.
- Quy tắc cho B: chỉ gửi khi có đồng ý; nếu mức tăng tỷ lệ tắt nhắc so với đối chứng vượt **2 điểm phần trăm** thì không mở rộng theo kế hoạch cũ, kể cả chỉ số chính tăng. Guardrail này không thể bị điểm sàng lọc bù lại.

Hồ sơ quyết định mẫu:
1. Tối ưu nhóm đạt W4, đường cơ sở 1.200 nhóm/cohort; tác động mỗi ứng viên được tính độc lập.
2. Chuẩn bị A trước vì sẵn sàng, đồng điểm cơ sở với B và có kết quả sớm hơn; chưa cam kết ra mắt rộng.
3. Giữ B để kiểm chứng cơ chế, phạm vi 80% và điều kiện đồng ý; kịch bản thấp chỉ đạt điểm 19,2.
4. Giữ C ngoài lịch vì vượt trần chi phí; chỉ đánh giá lại khi đầu vào hoặc chi phí có bằng chứng mới.
5. Người phụ trách sản phẩm cùng phân tích chốt mức đáng triển khai, kế hoạch đo và chỉ số bảo vệ trước khi chạy; cập nhật backlog sau kết quả đủ cửa sổ.

</details>

## Câu hỏi tự kiểm tra

1. Một điểm rò rỉ lớn, nguyên nhân gốc và đòn bẩy khả thi khác nhau thế nào?
2. Khi nào mô hình Y = Q × a × r không được dùng để diễn giải tổng số nhóm hoạt động toàn sản phẩm?
3. Vì sao một cổng quyền riêng tư không nên được biểu diễn như một điểm trừ nhỏ trong bảng chấm?
4. Confidence do nhóm tự chấm khác gì xác suất thành công đã được hiệu chuẩn?
5. Vì sao nhấp vào “Tạo chu kỳ tiếp theo” tăng chưa đủ để kết luận mô hình giữ chân đã được cải thiện?
6. Khi khoảng bất định của hiệu ứng còn rộng và bao gồm cả không cải thiện, có thể kết luận “không có tác dụng” không? Cần quyết định dựa vào đâu?
7. Điều gì phải thay đổi trong backlog nếu một thí nghiệm đã cải thiện retention ổn định, còn mục tiêu đầu ra vẫn giữ nguyên?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Điểm rò rỉ** mô tả nơi mất nhiều đối tượng hoặc giá trị; **nguyên nhân gốc** giải thích vì sao mất; **đòn bẩy khả thi** là can thiệp có thể thực hiện để giảm mất mát. Chúng không đồng nhất vì một điểm rò rỉ có thể có nhiều nguyên nhân, trong đó một số nguyên nhân không thể giải bằng thay đổi sản phẩm.
2. Công thức hiện tại theo dõi đầu ra W4 của **một cohort nhóm mới**. Tổng hoạt động còn có nhóm cũ tiếp tục dùng, rời bỏ và quay lại; bỏ các dòng này có thể dẫn đến kết luận tăng trưởng toàn sản phẩm sai dù phép nhân cho cohort vẫn đúng.
3. Quyền riêng tư là ràng buộc cần đạt trước khi thực hiện, không phải lợi ích có thể đổi lấy tác động cao. Nếu chỉ trừ điểm, một ý tưởng đủ impact vẫn có thể đứng đầu dù không được phép triển khai.
4. Confidence tự chấm phản ánh mức bằng chứng tương đối và có tính chủ quan. Xác suất đã hiệu chuẩn phải có căn cứ kiểm chứng khả năng dự báo; không thể mặc định 0,70 nghĩa là 70 trong 100 phép thử tương tự sẽ thành công.
5. Lượt bấm chỉ chứng minh một hành vi trung gian. Người dùng có thể tạo thêm bản nháp rồi không hoàn tất công việc; phải kiểm tra cơ chế dẫn đến giá trị và chỉ số W4 trong đúng quần thể thử nghiệm.
6. Không. Kết quả chưa chính xác khác với bằng chứng một hiệu ứng lớn đã bị loại trừ. Chọn thu thập thêm, thiết kế lại hay dừng dựa trên mức hiệu ứng đáng triển khai, chi phí chờ và khả năng thông tin mới làm đổi quyết định.
7. Cập nhật đường cơ sở, tác động tăng thêm, cổng và thứ hạng của các ứng viên liên quan; kiểm tra xem nút thắt có dịch chuyển không. Nếu r tăng từ 25% lên 30%, cùng cải tiến a sẽ tạo ΔY khác trước, nên không giữ nguyên bảng điểm cũ.

</details>

## Checklist nghiệm thu

Chỉ chuyển một ứng viên sang lịch thực hiện khi hồ sơ đạt các điều kiện sau:

- [ ] Ghi rõ đầu ra, đơn vị phân tích, phân khúc, khoảng thời gian và ràng buộc đang tối ưu.
- [ ] Mỗi tỷ lệ có mẫu số và cửa sổ đo; cohort dùng để chẩn đoán đã đủ tuổi quan sát.
- [ ] Mô hình hoặc sơ đồ nối được can thiệp với đầu ra; chỉ rõ biến nào đang giả định giữ nguyên.
- [ ] Tuyên bố nút thắt có dữ liệu và vấn đề người dùng, kèm ít nhất một cách giải thích cạnh tranh cần kiểm chứng.
- [ ] Tác động các ứng viên dùng cùng đơn vị và kỳ đo; phạm vi đủ điều kiện không bị bỏ qua hoặc nhân hai lần.
- [ ] Mỗi mức tăng ghi rõ điểm phần trăm hay phần trăm tương đối; phép tính tái lập được từ dữ kiện.
- [ ] Cổng chi phí, chất lượng, quyền riêng tư và năng lực phục vụ được ghi đạt/chưa đạt; ứng viên không đạt chưa có trong lịch chạy.
- [ ] Ít nhất hai kịch bản tác động được thử để phát hiện trường hợp thứ hạng đảo chiều.
- [ ] Kế hoạch phân bổ và phân tích không chọn nhóm dựa vào hành vi do chính can thiệp tạo ra; có đánh giá ảnh hưởng chéo.
- [ ] Có người chịu trách nhiệm, chỉ số chính, bảo vệ, mức đáng triển khai, điều kiện dừng và thời điểm đủ dữ liệu để quyết định.
- [ ] Quyết định ghi rõ mở rộng, sửa, chờ thêm hay dừng sẽ dựa vào kết quả nào; không đồng nhất ưu tiên backlog với cam kết ra mắt.
- [ ] Sau kết quả, cập nhật đường cơ sở, nhận định nút thắt và thứ tự ứng viên; ghi rõ phần nào còn là giả định.

## Ghi nhớ

Điểm cốt lõi của ưu tiên growth experiments là tìm phép thử giúp nới đúng giới hạn hoặc loại bỏ đúng bất định đang cản trở quyết định. Bảng điểm chỉ có ích khi mô hình, vấn đề người dùng, phạm vi tác động và cách đo đã đủ rõ. Ưu tiên là một quyết định có điều kiện cần cập nhật theo bằng chứng, không phải một bảng xếp hạng cố định.

## Tài liệu tham khảo

Các liên kết dưới đây dẫn tới cổng chính thức của tổ chức phát hành; tra cứu theo tên tài liệu hoặc chuyên mục được nêu, thay vì coi chúng là benchmark cho số liệu giả định trong bài.

1. [Intercom — RICE: Simple prioritization for product managers](https://www.intercom.com/) — Tra cứu trên blog chính thức về Reach, Impact, Confidence và Effort để chuẩn hóa cách diễn giải thành phần điểm, đặc biệt khi tác động đã chứa phạm vi.
2. [Microsoft Research — Experimentation Platform (ExP)](https://www.microsoft.com/en-us/research/) — Tra cứu nhóm ExP và các công bố về online controlled experiments, chất lượng số liệu, chỉ số và các bẫy diễn giải kết quả.
3. [Amplitude — tài liệu Product Analytics và Experiment](https://amplitude.com/) — Tra cứu tài liệu chính thức về funnel, cohort/retention và thiết kế thử nghiệm để đối chiếu mẫu số, cửa sổ đo và chỉ số bảo vệ.
