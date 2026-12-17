# Vai trò của phân tích nghiệp vụ trong tạo giá trị và hỗ trợ thay đổi

Một tổ chức có thể triển khai phần mềm đúng kế hoạch nhưng vẫn không giải quyết được vấn đề kinh doanh. Màn hình mới không giúp ích nếu nhân viên vẫn phải xin duyệt ngoài hệ thống, quy tắc phân quyền còn mâu thuẫn hoặc số liệu báo cáo không phản ánh công việc thực tế. Phân tích nghiệp vụ giúp nối nhu cầu thay đổi với kết quả cần đạt, làm rõ giải pháp phù hợp và cung cấp căn cứ để đánh giá kết quả sau triển khai.

Trong module **BUSINESS_ANALYSIS**, người học tiếp cận công việc BA từ khảo sát nhu cầu, mô hình hóa quy trình bằng BPMN, phân tích Fit–Gap và diễn đạt quy tắc bằng DMN đến đặc tả, nghiệm thu, đối soát SQL, lựa chọn nhà cung cấp, phân định trách nhiệm giữa các hệ thống và đánh giá giá trị sau thay đổi. Hồ sơ năng lực và định hướng nghề nghiệp được xây dựng từ khả năng phân tích có bằng chứng, không chỉ từ số lượng biểu mẫu đã hoàn thành.

## 1. Sau bài học, bạn cần làm được gì?

- Phân biệt vấn đề, nhu cầu, yêu cầu, giải pháp và giá trị kỳ vọng.
- Giải thích BA đóng góp ở đâu trong quá trình thay đổi một quy trình hoặc hệ thống.
- Liên kết một yêu cầu với người hưởng lợi, quy tắc liên quan và cách kiểm chứng kết quả.
- Phân định trách nhiệm BA với người có quyền quyết định nghiệp vụ và các vai trò thực hiện giải pháp.
- Nhận diện các giả định cần khảo sát trước khi cam kết một chỉ số cải thiện.

## 2. BA giúp tổ chức đưa ra quyết định có căn cứ

Phân tích nghiệp vụ là hoạt động tìm hiểu nhu cầu trong một bối cảnh cụ thể, làm rõ thay đổi cần thiết và đề xuất những phương án có khả năng đem lại giá trị cho các bên liên quan. Người mang chức danh Business Analyst thường thực hiện hoạt động này, nhưng chủ sản phẩm, chuyên viên vận hành, chuyên gia nghiệp vụ hoặc thành viên kỹ thuật cũng có thể tham gia.

BA không chỉ chuyển lời người dùng thành tài liệu. Công việc quan trọng hơn là tìm hiểu vì sao yêu cầu xuất hiện, những ai chịu ảnh hưởng, điều gì đang cản trở kết quả và bằng chứng nào cho thấy phương án được chọn có tác dụng.

Ví dụ, câu nói “hãy thêm nút duyệt nhanh” chưa đủ để bắt đầu phát triển. Có thể người duyệt thiếu thông tin; phiếu bị gửi sai cấp; thời gian chờ phát sinh do quy định ký theo đợt; hoặc người gửi chưa bổ sung chứng từ. Mỗi nguyên nhân dẫn đến một thay đổi khác nhau. Làm nút duyệt nhanh trước khi phân biệt các nguyên nhân có thể tạo thêm tốc độ xử lý cho một quy trình vẫn sai.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong quy trình phiếu chi |
|---|---|---|
| Vấn đề | Điều gì đang gây tổn thất hoặc cản trở mục tiêu? | Phiếu chờ lâu và có phiếu gửi sai cấp duyệt. |
| Nhu cầu | Tổ chức cần có năng lực hoặc kết quả gì? | Xử lý phiếu đúng trách nhiệm và giảm thời gian chờ. |
| Yêu cầu | Điều kiện nào phải được đáp ứng? | Phiếu đủ điều kiện phải được chuyển đúng cấp theo số tiền. |
| Giải pháp | Có thể đáp ứng bằng cách nào? | Sửa quy trình, làm rõ hướng dẫn và tự động định tuyến trên hệ thống. |
| Giá trị | Kết quả đó có lợi gì và được xác nhận ra sao? | Giảm thời gian chờ, giảm chuyển lại giữa các cấp và vẫn kiểm soát được chi phí. |

Một nhu cầu có thể có nhiều giải pháp. Một giải pháp có thể tạo lợi ích cho bộ phận này nhưng tăng chi phí hoặc rủi ro cho bộ phận khác. BA làm rõ các đánh đổi đó để người có thẩm quyền quyết định.

## 3. Chuỗi từ nhu cầu đến giá trị

Có thể theo dõi một thay đổi qua chuỗi sau:

```text
Bối cảnh và vấn đề
        ↓
Nhu cầu và kết quả mong muốn
        ↓
Phương án thay đổi và đánh đổi
        ↓
Yêu cầu, quy trình và quy tắc có thể kiểm chứng
        ↓
Giải pháp được triển khai và được sử dụng
        ↓
Kết quả thực tế và giá trị sau thay đổi
```

Chuỗi này không vận hành một chiều. Khi dữ liệu cho thấy nguyên nhân ban đầu chưa đúng, BA cần quay lại bước phân tích. Khi thử nghiệm cho thấy người dùng khó thực hiện quy trình mới, yêu cầu hoặc giải pháp cần được điều chỉnh.

### 3.1. Phân biệt đầu ra, kết quả và giá trị

**Đầu ra** là thứ nhóm dự án bàn giao: tài liệu, quy trình mới, chức năng định tuyến hoặc báo cáo. **Kết quả** là sự thay đổi trong thực tế: phiếu được gửi đúng người, người dùng bớt thao tác chuyển lại, thời gian chờ giảm. **Giá trị** là lợi ích của kết quả đó trong tương quan với chi phí và rủi ro: giảm công sức vận hành, cải thiện kiểm soát hoặc tăng khả năng phục vụ.

Hoàn thành chức năng định tuyến là bằng chứng về đầu ra. Nó chưa chứng minh giá trị nếu nhân viên vẫn gửi phiếu qua kênh ngoài, dữ liệu đầu vào sai hoặc người duyệt không sử dụng hàng chờ mới.

### 3.2. Liên kết yêu cầu với mục tiêu

Một yêu cầu nên có đường liên kết đủ rõ để trả lời ba câu hỏi:

1. Yêu cầu này phục vụ nhu cầu nào và ai chịu tác động?
2. Bằng chứng nào xác nhận giải pháp đáp ứng yêu cầu?
3. Bằng chứng nào cho thấy kết quả thực tế tạo giá trị?

Ví dụ:

| Mắt xích | Nội dung |
|---|---|
| Nhu cầu | Giảm phiếu bị chuyển lại vì gửi sai cấp. |
| Yêu cầu | Xác định cấp duyệt theo quy tắc đã thống nhất, sau khi kiểm tra số tiền và chứng từ. |
| Nghiệm thu chức năng | Các ca kiểm thử ở hai phía và đúng tại mốc 20 triệu đồng đi đến đúng người duyệt. |
| Đánh giá sau thay đổi | Tỷ lệ sai cấp giảm theo cùng một định nghĩa và cùng phạm vi đo trước–sau. |

Nghiệm thu chức năng và đánh giá giá trị trả lời hai câu hỏi khác nhau. Cần làm cả hai khi kết luận một thay đổi thành công.

## 4. BA tham gia ở những thời điểm nào?

BA có thể tham gia liên tục từ lúc xuất hiện vấn đề đến sau khi đưa giải pháp vào sử dụng. Cách tổ chức công việc tùy bối cảnh, nhưng những câu hỏi cốt lõi vẫn cần được giải quyết.

| Thời điểm | Đóng góp của BA | Bằng chứng hoặc đầu ra hữu ích |
|---|---|---|
| Khởi đầu | Làm rõ vấn đề, bên liên quan, phạm vi và kết quả mong muốn. | Phát biểu vấn đề, sơ đồ bối cảnh, giả định và cách đo hiện trạng. |
| Khảo sát hiện trạng | Tìm hiểu công việc thực tế và nguyên nhân cản trở. | Ghi nhận phỏng vấn, quan sát, luồng hiện tại và dữ liệu đối chiếu. |
| Phân tích phương án | So sánh khả năng đáp ứng, chi phí, rủi ro và giới hạn. | Phân tích Fit–Gap, phương án quy trình và tiêu chí quyết định. |
| Làm rõ yêu cầu | Diễn đạt hành vi, dữ liệu, ngoại lệ và quy tắc. | BPMN, DMN, đặc tả, tiêu chí chấp nhận và liên kết truy vết. |
| Xây dựng và kiểm thử | Giải thích yêu cầu, phân tích tác động thay đổi, xử lý điểm chưa rõ. | Quyết định được ghi nhận, ví dụ kiểm thử và kết quả xác nhận. |
| Triển khai và sử dụng | Hỗ trợ thay đổi cách làm và xác định vướng mắc khi vận hành. | Hướng dẫn, kế hoạch chuyển đổi, phản hồi người dùng. |
| Đánh giá | So sánh kết quả với kỳ vọng và đề xuất điều chỉnh. | Chỉ số trước–sau, phân tích nguyên nhân và đề xuất tiếp theo. |

Không cần tạo mọi loại tài liệu trong mọi dự án. Mỗi đầu ra cần giúp một nhóm người hiểu, thực hiện hoặc quyết định tốt hơn. Một bảng quy tắc ngắn nhưng giải quyết được mâu thuẫn có thể hữu ích hơn một đặc tả dài còn thiếu ngoại lệ.

## 5. Tình huống xuyên suốt: định tuyến phiếu chi

### 5.1. Bối cảnh và dữ kiện đã biết

Doanh nghiệp muốn giảm thời gian chờ của phiếu chi và giảm tỷ lệ gửi sai cấp duyệt. Quy tắc nghiệp vụ được cung cấp như sau:

1. **Trước tiên, kiểm tra số tiền phải là số nguyên dương**, theo đơn vị đồng. Số tiền bằng 0, số âm, số có phần lẻ hoặc dữ liệu không biểu diễn một số nguyên dương đều không hợp lệ; phiếu chưa được chuyển đến bước chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Nếu số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do **trưởng bộ phận** duyệt; từ 20.000.000 đồng do **giám đốc** duyệt.

Đây là quy tắc xác định điều kiện tiếp nhận và cấp duyệt. Nó chưa quy định người duyệt phải đồng ý chi, chưa xác định người thay thế khi vắng mặt và chưa mô tả toàn bộ điều kiện kiểm soát ngân sách. BA cần phân biệt dữ kiện đã được giao với các câu hỏi cần khảo sát thêm.

### 5.2. Vì sao thứ tự kiểm tra tạo ra khác biệt?

Nếu chỉ hỏi “dưới hay từ 20 triệu đồng?”, nhóm có thể vô tình gửi phiếu thiếu chứng từ cho người duyệt. Kết quả là hàng chờ chứa phiếu chưa đủ điều kiện; thời gian bổ sung bị nhầm thành thời gian người duyệt chậm xử lý.

Thứ tự đúng có thể diễn đạt như sau:

```text
Nhận phiếu
   |
   ├─ Số tiền không phải số nguyên dương
   |      → Báo không hợp lệ; chưa chọn cấp duyệt
   |
   └─ Số tiền là số nguyên dương
          |
          ├─ Thiếu chứng từ
          |      → Trả lại bổ sung; chưa chọn cấp duyệt
          |
          └─ Đủ chứng từ
                 ├─ Số tiền < 20.000.000 → Trưởng bộ phận
                 └─ Số tiền ≥ 20.000.000 → Giám đốc
```

BA cần làm rõ khái niệm “đủ chứng từ” với đơn vị nghiệp vụ và xác định ai có quyền xác nhận. Nếu chưa thống nhất được tiêu chí này, việc tự động hóa toàn bộ bước kiểm tra vẫn còn một điều kiện chưa được giải quyết.

### 5.3. Những gì BA cần xác minh

Các hoạt động khảo sát có thể bao gồm:

- Quan sát cách lập phiếu và bổ sung chứng từ để xác định nguồn gây chậm.
- Phỏng vấn người gửi, trưởng bộ phận, giám đốc và nhân viên kiểm soát để phát hiện cách hiểu khác nhau.
- Đối chiếu một mẫu phiếu với nhật ký chuyển cấp và thời điểm xử lý.
- Kiểm tra hệ thống có lưu được số tiền, trạng thái chứng từ, cấp duyệt được chọn và dấu thời gian cần đo hay chưa.
- Xác nhận phạm vi thay đổi, ví dụ chỉ định tuyến hay bao gồm cả nhắc việc và ủy quyền.

Nhận định “phiếu chậm vì giám đốc duyệt chậm” mới là một giả thuyết. Cần tách thời gian bổ sung chứng từ, thời gian chờ đúng người và thời gian xử lý để kiểm tra giả thuyết đó.

## 6. Đo kết quả mà không làm sai ý nghĩa chỉ số

### 6.1. Thời gian chờ

Trong ví dụ này, có thể đề xuất đo **thời gian chờ duyệt** từ thời điểm phiếu hợp lệ, đủ chứng từ và vào hàng chờ duyệt đến thời điểm người duyệt bắt đầu xử lý. Nếu hệ thống chưa ghi nhận sự kiện bắt đầu xử lý, BA phải nêu giới hạn dữ liệu và thống nhất một chỉ số thay thế có tên gọi đúng với ý nghĩa của nó.

```text
Thời gian chờ duyệt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt
```

Thời gian từ khi gửi phiếu lần đầu đến quyết định cuối cùng là **thời gian xử lý toàn trình**. Khoảng này có thể bao gồm bổ sung chứng từ, chờ duyệt và xử lý duyệt. Không dùng hai tên gọi thay thế nhau.

Cần thống nhất thêm: tính theo giờ liên tục hay giờ làm việc; xử lý phiếu gửi lại như thế nào; đo theo lượt vào hàng chờ hay theo phiếu; và báo cáo phiếu đang mở ra sao. Khi báo cáo thời gian chờ của các lượt đã bắt đầu xử lý, cần kèm số lượng và tuổi chờ của các lượt còn tồn để tránh bỏ sót phiếu chờ lâu nhất.

### 6.2. Tỷ lệ sai cấp

Một định nghĩa khởi đầu có thể là:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Định nghĩa này lấy đơn vị đếm là phiếu và chỉ xét lần định tuyến đầu. Nếu muốn đánh giá mọi lượt định tuyến lại, cần dùng chỉ số khác, công bố đơn vị đếm và tránh trộn mẫu số giữa hai cách đo.

Phiếu không hợp lệ hoặc thiếu chứng từ bị chuyển vào hàng chờ là **vi phạm điều kiện tiếp nhận**. Cần ghi nhận riêng; chỉ đo sai cấp trong tập đủ điều kiện sẽ không phát hiện đầy đủ lỗi này.

### 6.3. Đặt mục tiêu sau khi hiểu hiện trạng

Không tự cam kết “giảm 50% thời gian chờ” khi chưa có đường cơ sở, chưa biết lượng phiếu và chưa xác định nguyên nhân. BA cần đề xuất cách thu thập hiện trạng, thống nhất mục tiêu với người chịu trách nhiệm và chọn giai đoạn so sánh phù hợp.

Khi đánh giá trước–sau, cần kiểm tra thay đổi về số lượng phiếu, phân bố số tiền, nhân sự duyệt và chất lượng dữ liệu. Một chỉ số giảm sau triển khai chưa đủ để khẳng định mọi cải thiện đều do chức năng mới tạo ra.

## 7. BA phối hợp với ai và quyết định đến đâu?

| Vai trò | Trách nhiệm trong tình huống phiếu chi | Cách BA phối hợp |
|---|---|---|
| Chủ quy trình hoặc người có thẩm quyền | Quyết định quy tắc và chấp nhận đánh đổi nghiệp vụ. | Làm rõ các lựa chọn, xin xác nhận và lưu căn cứ quyết định. |
| Người lập phiếu và người duyệt | Cung cấp thực tế vận hành, nhu cầu và phản hồi. | Khảo sát tình huống, kiểm tra khả năng thực hiện và xác nhận cách hiểu. |
| Chủ sản phẩm hoặc người quản lý ưu tiên | Sắp xếp phạm vi và ưu tiên theo bối cảnh tổ chức. | Cung cấp giá trị kỳ vọng, phụ thuộc và tác động của từng yêu cầu. |
| Nhóm kỹ thuật | Thiết kế và xây dựng giải pháp đáp ứng yêu cầu. | Làm rõ dữ liệu, ngoại lệ, ranh giới hệ thống và giới hạn triển khai. |
| Nhóm kiểm thử và người nghiệm thu | Kiểm tra hành vi và xác nhận điều kiện chấp nhận. | Xây dựng ví dụ, truy vết yêu cầu và phân tích chênh lệch. |
| Nhóm vận hành và dữ liệu | Vận hành thay đổi và cung cấp bằng chứng sau triển khai. | Thống nhất sự kiện cần ghi, chỉ số và cách xử lý bất thường. |

BA có thể đề xuất một quy tắc hoặc một ngưỡng mới, nhưng không tự thay ngưỡng 20 triệu đồng chỉ vì dễ lập trình hơn. Quyền quyết định cần được xác định theo cơ chế của tổ chức. Một người có thể kiêm nhiều vai trò; khi đó vẫn cần làm rõ họ đang xác nhận với trách nhiệm nào.

## 8. Những kỹ thuật trong module phục vụ vai trò này ra sao?

Mỗi kỹ thuật giúp trả lời một nhóm câu hỏi cụ thể:

- **Khảo sát và phân tích bên liên quan:** Ai gặp vấn đề? Bằng chứng đến từ đâu? Các nhu cầu có mâu thuẫn không?
- **BPMN:** Công việc đi qua những bước nào, ai thực hiện, chờ ở đâu và ngoại lệ đi theo luồng nào?
- **DMN:** Với cùng một bộ dữ kiện, quy tắc quyết định nào phải cho ra kết quả nhất quán? Ví dụ là kiểm tra điều kiện rồi xác định cấp duyệt.
- **Fit–Gap:** Hai phương án CRM đáp ứng nhu cầu đến đâu, phần thiếu cần thay đổi gì và hệ quả ra sao?
- **Đặc tả và nghiệm thu:** Hành vi nào quan sát được chứng minh một yêu cầu đã được đáp ứng?
- **Đối soát SQL và dữ liệu giao dịch:** Dữ liệu thực tế có khớp với quy tắc và kết quả mong đợi không?
- **Lựa chọn nhà cung cấp:** Trong ba hồ sơ độc lập với bài Fit–Gap, hồ sơ nào đã chứng minh đủ điều kiện để được đưa vào chấm điểm? Bên chưa chứng minh đủ điều kiện phải bị loại trước bước chấm điểm, không dùng điểm cao ở tiêu chí khác để bù.
- **Phân định trách nhiệm giữa hệ thống:** Ai sở hữu trạng thái, ai phát sự kiện và ai xử lý khôi phục khi trao đổi thất bại?
- **Đánh giá sau thay đổi:** Giải pháp có được dùng và tạo ra kết quả như dự kiến không?

Ví dụ, với đơn hàng 900.000 đồng, hai lần hoàn tiền 300.000 đồng và 200.000 đồng, trong đó yêu cầu thứ hai gửi trùng, BA phải làm rõ thế nào là cùng một yêu cầu. Nếu hệ thống nhận diện đúng bản gửi lại và hai lần hoàn hợp lệ đã hoàn tất, tổng hoàn là 500.000 đồng, số tiền còn lại là 400.000 đồng. Đếm mỗi lần nhận thông điệp như một lần hoàn mới có thể làm sai kết quả. Đây là bài toán quy tắc nghiệp vụ và đối soát dữ liệu, không chỉ là chi tiết lập trình.

Tương tự, với API giao hàng, sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Mã vận đơn giúp xác định lô hàng; mã sự kiện giúp phân biệt sự kiện và nhận diện bản gửi lại. BA cần làm rõ dữ liệu kỳ vọng, nguồn đối chiếu và trách nhiệm khôi phục. Chỉ nhìn sự kiện nhận cuối cùng hoặc chỉ nhìn mã vận đơn chưa đủ để kết luận trạng thái đúng.

Các ví dụ này minh họa những năng lực khác nhau. Không cộng các giao dịch hoàn tiền với dữ liệu phiếu chi, không lấy kết quả so sánh hai CRM làm kết quả lựa chọn ba nhà cung cấp.

## 9. Bài thực hành: từ quy tắc đến bằng chứng giá trị

### 9.1. Đề bài

Bạn là BA hỗ trợ cải tiến quy trình phiếu chi theo đúng quy tắc ở mục 5. Dữ liệu dưới đây là dữ liệu giả lập để phân tích quyết định định tuyến, chưa có dấu thời gian vận hành.

| Mã phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| P01 | 0 | Đủ |
| P02 | -100.000 | Đủ |
| P03 | 19.999.999 | Đủ |
| P04 | 20.000.000 | Đủ |
| P05 | 25.000.000 | Thiếu |
| P06 | 1.500.000,5 | Đủ |
| P07 | 8.000.000 | Thiếu |

Trong bảng, dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị phần thập phân. P06 có số tiền không nguyên.

Thực hiện các yêu cầu sau trước khi xem phần tự đối chiếu:

1. Viết phát biểu vấn đề trong tối đa ba câu, phân biệt điều đã biết với giả thuyết về nguyên nhân.
2. Xác định kết quả xử lý của từng phiếu. Với phiếu chưa đủ điều kiện, không chọn cấp duyệt.
3. Viết một yêu cầu có thể kiểm chứng và ít nhất ba ca nghiệm thu, bao gồm mốc 20 triệu đồng và trường hợp thiếu chứng từ.
4. Chọn hai chỉ số theo dõi kết quả; nêu mẫu số hoặc mốc thời gian, dữ liệu cần có và một giới hạn của dữ liệu hiện tại.
5. Xác định ai cần xác nhận quy tắc và ai cần xác nhận tính sử dụng được của giải pháp.

### 9.2. Tự đối chiếu

**Phát biểu vấn đề tham khảo:** Doanh nghiệp ghi nhận phiếu chi chờ lâu và có phiếu gửi sai cấp duyệt. Cần làm rõ quy trình tiếp nhận, kiểm tra điều kiện và chọn cấp để giảm chờ và giảm sai cấp. Chưa có dữ liệu đủ để kết luận nguyên nhân chính hoặc lượng hóa mức cải thiện có thể đạt được.

**Kết quả định tuyến:**

| Mã phiếu | Kết quả đúng | Căn cứ |
|---|---|---|
| P01 | Không hợp lệ; chưa chọn cấp duyệt. | Số tiền không dương. |
| P02 | Không hợp lệ; chưa chọn cấp duyệt. | Số tiền âm. |
| P03 | Chuyển trưởng bộ phận. | Số nguyên dương, đủ chứng từ, dưới 20 triệu đồng. |
| P04 | Chuyển giám đốc. | Số nguyên dương, đủ chứng từ, đúng mốc từ 20 triệu đồng. |
| P05 | Trả lại bổ sung; chưa chọn cấp duyệt. | Số tiền hợp lệ nhưng thiếu chứng từ. |
| P06 | Không hợp lệ; chưa chọn cấp duyệt. | Số tiền có phần lẻ. |
| P07 | Trả lại bổ sung; chưa chọn cấp duyệt. | Số tiền hợp lệ nhưng thiếu chứng từ. |

Một yêu cầu tham khảo: “Khi tiếp nhận phiếu, hệ thống phải kiểm tra số tiền là số nguyên dương; chỉ với phiếu có số tiền hợp lệ mới kiểm tra đủ chứng từ; chỉ với phiếu đủ cả hai điều kiện mới chọn trưởng bộ phận nếu số tiền dưới 20.000.000 đồng hoặc giám đốc nếu số tiền từ 20.000.000 đồng.”

Các ca P03, P04 và P05 kiểm tra hai phía mốc định tuyến và thứ tự kiểm tra chứng từ. Cần thêm P01 hoặc P06 để kiểm tra điều kiện số tiền. Với P05, kết quả mong đợi phải bao gồm việc chưa tạo lượt chuyển giám đốc.

Hai chỉ số có thể là thời gian chờ duyệt và tỷ lệ sai cấp lần định tuyến đầu, theo định nghĩa mục 6. Bảng thực hành chỉ có đầu vào và cho phép xác định quyết định mong đợi. Chưa có cấp duyệt thực tế nên chưa tính được tỷ lệ sai cấp; chưa có dấu thời gian nên chưa tính được thời gian chờ. Không suy ra tỷ lệ 0% từ việc mình đã lập được bảng kết quả đúng.

Chủ quy trình hoặc người có thẩm quyền xác nhận quy tắc; người gửi, người kiểm soát chứng từ và người duyệt tham gia xác nhận cách vận hành. Nhóm kỹ thuật và kiểm thử phối hợp kiểm chứng hành vi của giải pháp. BA tập hợp bằng chứng và làm rõ bất đồng, không thay thế tất cả các trách nhiệm xác nhận này.

## 10. Những lỗi dễ gặp khi mới làm BA

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Ghi nguyên lời đề nghị thành yêu cầu mà không hỏi mục đích. | Có thể xây đúng chức năng nhưng chưa giải quyết nguyên nhân. | Truy về vấn đề, người hưởng lợi và bằng chứng. |
| Chỉ mô tả luồng thuận. | Phiếu sai số tiền, thiếu chứng từ hoặc gửi lại bị xử lý tùy tiện. | Phân tích điều kiện đầu vào, ngoại lệ và ranh giới quyết định. |
| Dùng tài liệu đã ký làm bằng chứng duy nhất về thành công. | Không biết người dùng có sử dụng và kết quả có cải thiện không. | Tách nghiệm thu đầu ra với đánh giá kết quả sau triển khai. |
| Cam kết chỉ số khi chưa có đường cơ sở. | Mục tiêu khó kiểm chứng và dễ bị diễn giải tùy ý. | Chốt định nghĩa, nguồn dữ liệu và phạm vi trước khi so sánh. |
| Dùng điểm tổng để bỏ qua điều kiện bắt buộc. | Phương án chưa đủ điều kiện vẫn có thể được chọn. | Tách bước xét đủ điều kiện với bước chấm điểm. |
| Tự quyết thay người có thẩm quyền. | Quy tắc được triển khai nhưng chưa có căn cứ chấp nhận. | Xác định quyền quyết định và lưu xác nhận. |

## 11. Ghi nhận năng lực BA từ một bài nhỏ

Sau bài này, có thể đưa vào hồ sơ học tập một bản phát biểu vấn đề, bảng quyết định định tuyến, các ca nghiệm thu và bản định nghĩa chỉ số. Mỗi phần nên ghi rõ dữ kiện, giả định, câu hỏi còn mở và người cần xác nhận.

Một sản phẩm học tập tốt thể hiện được đường nối: vì sao cần thay đổi, quy tắc nào chi phối, giải pháp được kiểm chứng ra sao và dữ liệu nào cho biết thay đổi có tạo giá trị. Khả năng giữ đường nối này nhất quán là nền tảng để học sâu hơn về khảo sát, BPMN, DMN, Fit–Gap, đặc tả, đối soát và đánh giá sau thay đổi.