# Thiết lập tiêu chí ưu tiên gắn với chiến lược và kết quả cần đạt

> **Trọng tâm bài học:** Thiết lập tiêu chí ưu tiên từ phân khúc, lựa chọn chiến lược và kết quả cần thay đổi trước khi chấm điểm các ý tưởng. **Nguyên tắc cốt lõi:** Tách điều kiện bắt buộc khỏi các yếu tố có thể đánh đổi; dùng điểm số cùng bằng chứng, chi phí và bất định để giải thích quyết định, không dùng tổng điểm thay cho phán đoán.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Chuyển một định hướng chiến lược thành các câu hỏi đánh giá cụ thể.
- Viết kết quả cần đạt có đối tượng, chỉ số, mốc ban đầu và thời hạn.
- Phân biệt điều kiện bắt buộc, tiêu chí tạo giá trị, mức chắc chắn và chi phí thực hiện.
- Xây thang đánh giá có mô tả đủ rõ để nhiều người cùng sử dụng.
- Dùng bằng chứng để giải thích điểm, ghi nhận điều chưa biết và tránh biến điểm số thành quyết định tự động.
- Xác định khi nào cần thay đổi bộ tiêu chí thay vì chỉ thay thứ tự trong danh sách công việc.

Một danh sách yêu cầu thường chứa nhiều việc đều có vẻ hợp lý: sửa luồng bắt đầu sử dụng, bổ sung tích hợp, làm tính năng cho khách hàng lớn, giảm lỗi vận hành hoặc thử một hướng sản phẩm mới. Khi nguồn lực có hạn, câu hỏi quan trọng là: việc nào đáng được dành năng lực trước, xét theo hướng đi đã chọn và kết quả cần thay đổi?

Trong quản trị sản phẩm, tiêu chí ưu tiên là những căn cứ dùng chung để so sánh cơ hội và phương án. Chúng cần nối được vấn đề của người dùng với lựa chọn chiến lược, tác động mong đợi, bằng chứng và các đánh đổi về nguồn lực. Một bảng điểm chỉ có ích khi người tham gia hiểu giống nhau về những căn cứ đó.

Bài học tập trung vào cách thiết lập bộ tiêu chí trước khi xếp hạng. Các con số và tổ chức trong ví dụ đều là dữ liệu giả định phục vụ học tập, không phải chuẩn ngành hay cam kết về hiệu quả.

## 1. Làm rõ mối nối giữa chiến lược và ưu tiên

### 1.1. Chiến lược phải thể hiện sự lựa chọn

Các câu như “tăng trưởng”, “lấy khách hàng làm trung tâm” hoặc “tạo trải nghiệm tốt nhất” chưa đủ để phân xử hai đề xuất cạnh tranh. Hầu như đề xuất nào cũng có thể được gắn vào những câu đó.

Một định hướng dùng được cho ưu tiên cần trả lời:

1. **Phục vụ ai trước?** Phân khúc nào, nhu cầu nào và bối cảnh sử dụng nào?
2. **Giải quyết vấn đề gì trước?** Trở ngại nào đang cản người dùng nhận giá trị?
3. **Sản phẩm muốn thắng bằng điều gì?** Đơn giản, chuyên sâu, đáng tin cậy, kết nối tốt hay một lợi thế cụ thể khác?
4. **Chủ động chưa làm gì?** Những nhóm khách hàng, nhu cầu hoặc hướng mở rộng nào nằm ngoài trọng tâm kỳ này?
5. **Tại sao đây là lựa chọn phù hợp lúc này?** Có quan sát, dữ liệu hay giới hạn nào đứng sau quyết định?

Ví dụ về định hướng đủ cụ thể:

> Trong quý tới, sản phẩm lập hóa đơn tập trung vào doanh nghiệp dịch vụ có 1–5 người, chưa có nhân sự kế toán riêng. Hướng cạnh tranh là giúp họ gửi hóa đơn đầu tiên nhanh và ít cần trợ giúp. Chưa mở rộng sang bộ báo cáo tùy biến cho doanh nghiệp lớn.

Định hướng này không khẳng định báo cáo tùy biến là ý tưởng xấu. Nó xác định báo cáo đó không phải nơi nhận nguồn lực ưu tiên trong phạm vi quyết định hiện tại.

### 1.2. Đi từ vấn đề đến kết quả, rồi mới đến giải pháp

Có thể mô tả chuỗi lập luận như sau:

```mermaid
flowchart TD
    A["Lựa chọn chiến lược và phân khúc ưu tiên"] --> B["Vấn đề có bằng chứng"]
    B --> C["Kết quả, cách đo và chỉ số bảo vệ"]
    C --> D["Cơ hội và giả thuyết giải pháp"]
    D --> E{"Cổng kiểm tra triển khai"}
    E -->|"Đạt"| F["So sánh tiêu chí, chi phí và bất định"]
    E -->|"Chưa biết"| G["Kiểm chứng nhỏ, an toàn"]
    E -->|"Chưa đạt"| H["Khắc phục hoặc chờ"]
    G --> E
    H --> E
    F --> I["Ghi quyết định có điều kiện"]
    I --> J["Đo kết quả và xem xét lại"]
    J --> B
```

Ví dụ:

- **Vấn đề:** chủ doanh nghiệp nhỏ bỏ dở vì phải nhập quá nhiều thông tin trước khi thấy bản hóa đơn sử dụng được.
- **Kết quả mong muốn:** tăng tỷ lệ tổ chức mới gửi hóa đơn đầu tiên cho khách hàng thật trong bảy ngày.
- **Giả thuyết giải pháp:** cho phép bắt đầu bằng thông tin tối thiểu và dùng mẫu phù hợp với dịch vụ.
- **Đầu ra:** một luồng tạo hóa đơn được rút gọn.

“Phát hành luồng rút gọn” là đầu ra, chưa chứng minh kết quả. Người dùng có thể vẫn không gửi hóa đơn vì không tin dữ liệu đã đúng, không hiểu bước tiếp theo hoặc chưa có nhu cầu thực tế. Tiêu chí ưu tiên phải đánh giá khả năng giải quyết trở ngại, không chỉ mức hấp dẫn của tính năng.

## 2. Viết kết quả cần đạt sao cho đánh giá được

### 2.1. Một phát biểu kết quả cần những thành phần nào?

Một cấu trúc thực hành:

> Với **[đối tượng]**, thay đổi **[hành vi hoặc kết quả]**, đo bằng **[chỉ số và cách tính]**, từ **[mốc ban đầu]** đến **[mức mong muốn]**, trong **[khoảng thời gian]**, đồng thời không làm xấu **[chỉ số bảo vệ]** vượt giới hạn.

Không phải quyết định nào cũng có số liệu hoàn hảo. Nếu chưa biết mốc ban đầu, hãy ghi rõ “chưa có mốc đáng tin cậy” và đặt việc đo lường vào kế hoạch kiểm chứng. Không tự biến một ước đoán thành dữ liệu thực tế.

### 2.2. Định nghĩa chỉ số trước khi chấm điểm tác động

Với ví dụ lập hóa đơn, giả sử đội sản phẩm thống nhất:

| Thành phần | Quy ước trong tình huống |
|---|---|
| Đối tượng | Tổ chức mới thuộc doanh nghiệp dịch vụ 1–5 người, tự đăng ký và có nhu cầu lập hóa đơn trong tuần đầu |
| Hành vi thành công | Tổ chức gửi ít nhất một hóa đơn qua sản phẩm đến một khách hàng thật trong bảy ngày sau đăng ký |
| Tử số | Số tổ chức đủ điều kiện hoàn thành hành vi trên |
| Mẫu số | Toàn bộ tổ chức mới đủ điều kiện trong cùng nhóm đăng ký, kể cả tổ chức không quay lại |
| Loại trừ | Tài khoản nội bộ, tài khoản kiểm thử và bản ghi trùng được nhận diện theo quy tắc đã thống nhất |
| Mốc ban đầu | 90/300 tổ chức, tương đương 30%, trong bốn tuần trước; mọi tổ chức đã đủ bảy ngày quan sát |
| Mức mong muốn | 42% ở nhóm đăng ký trong hai tuần cuối của giai đoạn triển khai 12 tuần |
| Thời điểm kết luận | Sau khi toàn bộ nhóm mục tiêu đủ bảy ngày quan sát, nên kết luận cuối cùng muộn hơn thời điểm kết thúc tuần 12 |

Tăng từ 30% lên 42% là tăng **12 điểm phần trăm**, tương đương tăng **40% so với mốc ban đầu**. Hai cách diễn đạt này không được dùng thay cho nhau.

Cần mô tả cách xác định “khách hàng thật” trong triển khai đo lường, chẳng hạn loại địa chỉ thử nghiệm đã biết và xác nhận qua kiểm tra mẫu. Chỉ một sự kiện bấm nút gửi chưa chắc phản ánh đầy đủ giá trị mà người dùng nhận được.

### 2.3. Phân biệt chỉ số kết quả, chỉ số dẫn dắt và chỉ số bảo vệ

- **Chỉ số kết quả:** điều muốn thay đổi, chẳng hạn tỷ lệ gửi hóa đơn đầu tiên trong bảy ngày.
- **Chỉ số dẫn dắt:** tín hiệu xuất hiện sớm hơn, chẳng hạn tỷ lệ hoàn thành bản nháp trong lần sử dụng đầu. Nó hỗ trợ học nhanh nhưng cần kiểm chứng mối liên hệ với kết quả cuối.
- **Chỉ số bảo vệ:** điều không được đánh đổi quá mức, chẳng hạn tỷ lệ lỗi tạo/gửi hóa đơn hoặc số yêu cầu hỗ trợ.

Trong tình huống này, giả sử đội đã chọn hai giới hạn theo dữ liệu vận hành và khả năng phục vụ hiện có:

- Tỷ lệ thao tác tạo/gửi thất bại do hệ thống không vượt 1% trên tổng lượt thử hợp lệ, theo dõi hằng tuần cùng số lượng lượt thử.
- Số yêu cầu hỗ trợ về thiết lập không vượt 15 trên 100 tổ chức mới đủ điều kiện, so với mốc ban đầu là 12 trên 100.

Đây là giới hạn giả định của sản phẩm trong ví dụ, không phải mức phù hợp cho mọi sản phẩm. Với sự cố nghiêm trọng liên quan đến dữ liệu hoặc quyền riêng tư, đội cần cơ chế xử lý và ngừng triển khai riêng; không đợi tỷ lệ trung bình vượt ngưỡng mới hành động.

Một phương án chỉ làm tăng số người hoàn thành bản nháp, nhưng không giúp gửi hóa đơn thật, chưa đủ để kết luận đạt mục tiêu. Một phương án tăng tỷ lệ gửi bằng cách che bớt thông tin quan trọng hoặc làm tăng lỗi cũng không được coi là thành công.

## 3. Tách điều kiện bắt buộc khỏi tiêu chí so sánh

Không nên nhét mọi yếu tố vào một tổng điểm. Nếu mọi yếu tố đều có thể bù trừ, một ý tưởng rất hấp dẫn có thể nhận điểm cao dù không đáp ứng yêu cầu tối thiểu.

### 3.1. Điều kiện bắt buộc là cổng kiểm tra

Điều kiện bắt buộc xác định một phương án có đủ điều kiện được xem xét triển khai trong phạm vi hiện tại hay chưa. Ví dụ:

- Có cơ chế bảo vệ dữ liệu và quyền truy cập phù hợp với loại thông tin xử lý.
- Không phá vỡ tính đúng đắn của hóa đơn đã phát hành.
- Có cách quan sát chỉ số kết quả và các rủi ro trọng yếu trước khi mở rộng.
- Phụ thuộc quan trọng có thể sẵn sàng trong cửa sổ quyết định.
- Nằm trong giới hạn nguồn lực đã được giao hoặc đã có quyết định điều chỉnh nguồn lực.

Kết quả của cổng kiểm tra nên là **đạt**, **chưa đạt** hoặc **chưa biết**, kèm lý do. “Chưa biết” không mặc nhiên là đạt và cũng không có nghĩa là loại vĩnh viễn. Nó có thể dẫn đến một công việc kiểm chứng nhỏ trước khi xét triển khai.

### 3.2. Những việc bắt buộc cần một luồng xử lý riêng

Sự cố gây gián đoạn, nghĩa vụ đã được xác nhận hoặc công việc khắc phục rủi ro nghiêm trọng không nhất thiết phải tranh điểm với ý tưởng tăng trưởng. Đội cần làm rõ mức tối thiểu phải thực hiện, hạn chót thật, người chịu trách nhiệm và phần năng lực dành cho chúng. Phần năng lực còn lại mới được dùng để so sánh các cơ hội có thể lựa chọn.

Đừng chấp nhận nhãn “bắt buộc” chỉ vì người đề xuất có quyền quyết định cao. Hãy yêu cầu căn cứ, phạm vi và hậu quả nếu không thực hiện. Các yêu cầu pháp lý cụ thể cần được xác nhận với đầu mối chuyên môn phù hợp; bảng ưu tiên không thay thế việc xác định nghĩa vụ.

### 3.3. Chi phí và phụ thuộc phải nhìn thấy được

Ngay cả khi chi phí không nằm trong tổng điểm, nó vẫn phải xuất hiện trong quyết định:

- Công sức nghiên cứu, thiết kế, kỹ thuật, kiểm thử và đưa vào sử dụng.
- Chi phí hỗ trợ, vận hành và bảo trì sau phát hành.
- Phụ thuộc vào đội khác, nhà cung cấp hoặc dữ liệu chưa sẵn sàng.
- Việc nào phải trì hoãn nếu chọn phương án này.

So sánh các phương án ở cùng mức phạm vi. Không so một bản thử nghiệm hai ngày với toàn bộ sản phẩm của một ý tưởng khác rồi kết luận ý tưởng thứ nhất hiệu quả hơn. Khi chênh lệch kích thước quá lớn, hãy tách thành phần nhỏ đủ tạo giá trị hoặc so sánh các bước kiểm chứng tương đương.

## 4. Thiết kế bộ tiêu chí ngắn, rõ và ít chồng lặp

### 4.1. Bắt đầu bằng câu hỏi quyết định

Một tiêu chí tốt cần có tên, câu hỏi đánh giá, cách nhận biết mức độ tốt và nguồn bằng chứng. Thử viết dưới dạng câu hỏi trước khi chọn thang điểm.

| Tiêu chí có thể dùng | Câu hỏi thực chất | Bằng chứng phù hợp |
|---|---|---|
| Đóng góp cho kết quả | Phương án có thể thay đổi kết quả mục tiêu đến mức nào trên toàn bộ nhóm đủ điều kiện? | Dữ liệu luồng sử dụng, nghiên cứu nguyên nhân, thử nghiệm, ước lượng phạm vi ảnh hưởng |
| Phù hợp chiến lược | Phương án có phục vụ phân khúc ưu tiên và củng cố cách sản phẩm muốn tạo khác biệt không? | Lựa chọn chiến lược đã thống nhất, nhu cầu của phân khúc, cơ chế tạo giá trị |
| Tốc độ kiểm chứng | Bao lâu có thể nhận được bằng chứng đủ hữu ích để giữ, đổi hoặc bỏ giả thuyết? | Thiết kế thử nghiệm, thời gian tuyển người dùng, phụ thuộc dữ liệu và thời gian chờ kết quả |
| Khả năng giảm gánh nặng vận hành | Phương án có thể giảm công việc lặp lại hoặc chi phí duy trì nào? | Dữ liệu hỗ trợ, thời gian xử lý, chi phí vận hành |

Đây là danh sách tham khảo để chọn, không phải bộ tiêu chí bắt buộc. Trong ví dụ của bài, đội chỉ đưa **ba tiêu chí đầu** vào tổng điểm. Gánh nặng vận hành được xem ở phần chi phí và chỉ số bảo vệ để tránh tính trùng.

### 4.2. Tránh dùng một lợi ích dưới nhiều tên

Một đề xuất có thể được cộng điểm ba lần cho cùng một lập luận: “nhiều người dùng bị ảnh hưởng”, “tiềm năng tăng trưởng” và “tác động lớn”. Nếu tác động đã được ước lượng trên toàn bộ nhóm mục tiêu, không cộng thêm độ phủ như một lợi ích độc lập mà không giải thích sự khác biệt.

Tương tự:

- Không cho điểm “phù hợp chiến lược” chỉ vì tác động mục tiêu được chấm cao. Tiêu chí chiến lược cần xét thêm phân khúc và lợi thế muốn củng cố.
- Không vừa chấm cao “dễ triển khai”, vừa chia tổng điểm cho công sức, nếu cả hai đang thưởng cùng một yếu tố mà đội không chủ động muốn tăng trọng số của nó.
- Không đồng thời thưởng điểm bằng chứng và nhân điểm với độ tin cậy nếu chưa hiểu cách đó làm yếu tố chắc chắn ảnh hưởng hai lần.

Có thể giữ các yếu tố liên quan nếu chúng trả lời những câu hỏi khác nhau, nhưng cần ghi rõ ranh giới và kiểm tra xem có đang ưu ái quá mức cho một loại công việc hay không.

### 4.3. Quy định thang điểm bằng mô tả hành vi hoặc bằng chứng

Các nhãn “thấp, trung bình, cao” dễ được hiểu khác nhau. Thang điểm nên có các mốc neo cụ thể và ví dụ phân biệt.

Đối với đóng góp cho kết quả, giả sử đội dùng thang 1–5 với tác động dự kiến tính bằng điểm phần trăm trên toàn bộ nhóm đủ điều kiện:

| Điểm | Đóng góp cho tỷ lệ gửi hóa đơn đầu tiên trong bảy ngày |
|---|---|
| 1 | Chưa có cơ chế tác động rõ hoặc chỉ kỳ vọng tăng dưới 1 điểm phần trăm |
| 2 | Kỳ vọng tăng từ 1 đến dưới 3 điểm phần trăm |
| 3 | Kỳ vọng tăng từ 3 đến dưới 6 điểm phần trăm |
| 4 | Kỳ vọng tăng từ 6 đến dưới 10 điểm phần trăm |
| 5 | Kỳ vọng tăng từ 10 điểm phần trăm trở lên |

Các ngưỡng này phục vụ mục tiêu 12 điểm phần trăm trong tình huống, không phải công thức dùng lại nguyên trạng cho mọi sản phẩm. Nếu chưa có cơ sở ước lượng, ghi **chưa đủ bằng chứng** thay vì ép vào điểm 1. “Chưa biết tác động” khác với “biết tác động thấp”. Tác động âm cần được ghi riêng để xử lý, không bị che trong điểm thấp nhất.

Thang phù hợp chiến lược có thể dùng các mốc neo:

- **1:** chủ yếu phục vụ phân khúc hoặc nhu cầu đang nằm ngoài trọng tâm.
- **3:** phục vụ phân khúc ưu tiên nhưng chỉ hỗ trợ gián tiếp cho cách tạo khác biệt đã chọn.
- **5:** trực tiếp tháo gỡ trở ngại của phân khúc ưu tiên và củng cố trải nghiệm nhanh, tự phục vụ.

Điểm 2 và 4 là trường hợp nằm giữa hai mốc liền kề, cần có giải thích vì sao không thuộc mốc thấp hoặc cao hơn. Không suy ra điểm chiến lược từ chức danh của người đề xuất.

Thang tốc độ kiểm chứng trong ví dụ:

| Điểm | Thời gian đến bằng chứng hữu ích đầu tiên |
|---|---|
| 1 | Trên 6 tuần |
| 2 | Trên 4 đến 6 tuần |
| 3 | Trên 2 đến 4 tuần |
| 4 | Trên 1 đến 2 tuần |
| 5 | Không quá 1 tuần |

Thời gian được tính từ khi bắt đầu công việc, gồm chuẩn bị, thực hiện và chờ quan sát. “Bằng chứng hữu ích” phải được xác định trước: đủ để quyết định điều gì, bằng phương pháp nào, trên đối tượng nào. Một buổi phỏng vấn nhanh không được xem là bằng chứng chứng minh tác động đến tỷ lệ gửi hóa đơn, nhưng có thể giúp bác bỏ giả định về cách người dùng hiểu một bước trong luồng.

### 4.4. Trọng số thể hiện đánh đổi, không thể hiện sự thật khách quan

Giả sử đội chọn:

| Tiêu chí | Trọng số | Lý do trong kỳ quyết định |
|---|---:|---|
| Đóng góp cho kết quả | 50% | Giải quyết nút thắt gửi hóa đơn đầu tiên là mục tiêu chính |
| Phù hợp chiến lược | 30% | Không dùng một cơ hội ngắn hạn để kéo sản phẩm sang phân khúc khác |
| Tốc độ kiểm chứng | 20% | Cần học đủ sớm để còn thay đổi trong giai đoạn 12 tuần |
| Tổng | 100% | Trọng số được chốt trước khi xem điểm của từng đề xuất |

Điểm tổng trong ví dụ:

```text
Điểm tổng = 0,50 × Điểm đóng góp kết quả
          + 0,30 × Điểm phù hợp chiến lược
          + 0,20 × Điểm tốc độ kiểm chứng
```

Đây là một quy ước hỗ trợ thảo luận. Thang 1–5 là thang đánh giá thứ bậc được đội sử dụng như một phép xấp xỉ khi cộng có trọng số. Điểm 4 không có nghĩa giá trị kinh doanh gấp đôi điểm 2. Điểm tổng cũng không phải tỷ lệ thành công, doanh thu dự báo hay cam kết kết quả.

## 5. Ghi mức chắc chắn riêng để không che khuất điều chưa biết

Hai phương án cùng điểm tác động 4 có thể dựa trên bằng chứng rất khác nhau. Một phương án đã có thử nghiệm thực tế; phương án kia chỉ có ý kiến của đội sản phẩm.

Hồ sơ đánh giá nên ghi:

- **Nguồn:** dữ liệu hành vi, phỏng vấn, yêu cầu hỗ trợ, thử nghiệm hay giả định nội bộ.
- **Đối tượng:** có thuộc phân khúc đang ưu tiên không?
- **Thời điểm:** dữ liệu có còn phản ánh sản phẩm và hoàn cảnh hiện tại không?
- **Giới hạn:** cỡ mẫu, thiên lệch tuyển chọn, thay đổi đồng thời hoặc thiếu quan sát nào?
- **Kết luận được phép rút ra:** dữ liệu cho thấy vấn đề tồn tại, cho thấy người dùng hiểu giải pháp hay đã cho thấy tác động thực tế?
- **Điều cần kiểm chứng tiếp:** giả định nào có thể làm quyết định đổi hướng?

Đội có thể dùng mức chắc chắn thấp, vừa, cao, miễn là có định nghĩa đi kèm. Chẳng hạn, “cao” trong một quyết định cụ thể có thể đòi hỏi bằng chứng trực tiếp từ phân khúc mục tiêu và nhiều nguồn nhất quán; nó không đồng nghĩa chắc chắn thành công.

Trong phương pháp minh họa của bài, mức chắc chắn **không được nhân thêm vào tổng điểm**. Nó là một đầu vào riêng để quyết định nên đầu tư triển khai, kiểm chứng thêm hay dừng. Nhờ vậy, cơ hội mới chưa có nhiều dữ liệu không bị loại một cách máy móc, nhưng cũng không được triển khai lớn chỉ vì có điểm tác động lạc quan.

Cần phân biệt:

- **Ưu tiên học:** đầu tư nhỏ để giảm một bất định quan trọng.
- **Ưu tiên triển khai:** đầu tư để đưa một phương án đủ cơ sở vào sử dụng.

Một cơ hội có thể đứng đầu danh sách cần kiểm chứng nhưng chưa đứng đầu danh sách cần xây dựng.

## 6. Ví dụ hoàn chỉnh: so sánh mà không giao quyết định cho bảng điểm

### 6.1. Bốn phương án trong cùng bối cảnh

Vẫn dùng mục tiêu tăng tỷ lệ gửi hóa đơn đầu tiên từ 30% lên 42%. Đội đưa ra bốn phương án:

| Mã | Phương án và phạm vi đang so sánh | Bằng chứng giả định hiện có |
|---|---|---|
| A | Tạo bản hóa đơn dùng được với thông tin tối thiểu và mẫu dịch vụ | Dữ liệu cho thấy bỏ dở tập trung ở bước nhập thông tin; nghiên cứu người dùng cho thấy nhiều trường chưa cần ở lần đầu |
| B | Hướng dẫn bước tiếp theo trong luồng thiết lập hiện tại | Yêu cầu hỗ trợ cho thấy một nhóm người dùng không biết làm gì sau khi tạo bản nháp |
| C | Bộ báo cáo tùy chỉnh cho doanh nghiệp trên 100 người | Có yêu cầu từ một số doanh nghiệp lớn nhưng chưa có bằng chứng liên hệ với mục tiêu gửi hóa đơn đầu tiên của nhóm 1–5 người |
| D | Nhập thông tin khách hàng từ nguồn liên hệ sẵn có | Đội giả định việc nhập tay là trở ngại lớn; chưa biết người dùng có sẵn sàng cấp quyền và dữ liệu nhập có đủ sạch hay không |

Giả sử ước lượng triển khai A là 3–4 tuần công sức của một nhóm tương đương, B là 1–2 tuần, C là 5–7 tuần, D là 4–6 tuần. Các khoảng này gồm thiết kế, kỹ thuật, kiểm thử và chuẩn bị đưa vào sử dụng, không phải thời gian lịch được bảo đảm. Các phương án vẫn cần xem xét cùng năng lực thực tế và chi phí vận hành.

Tách riêng ước lượng tác động lên nhóm mục tiêu:

- A: khoảng làm việc ban đầu 6–9 điểm phần trăm, tương ứng điểm 4; bằng chứng mức vừa, chưa phải kết quả thử nghiệm nhân quả.
- B: 3–5 điểm phần trăm, tương ứng điểm 3; bằng chứng mức vừa.
- C: dưới 1 điểm phần trăm trong nhóm đang xét, tương ứng điểm 1; không suy ra giá trị với doanh nghiệp lớn là thấp.
- D: 3–12 điểm phần trăm tùy việc cấp quyền và chất lượng dữ liệu, tương ứng khoảng điểm 3–5; mức chắc chắn thấp.

Không cộng các mức tác động trên để dự báo tổng kết quả. Các phương án có thể tác động cùng một nhóm người hoặc cùng một trở ngại, nên lợi ích có thể trùng nhau.

### 6.2. Áp dụng thang điểm đã thống nhất

Giả sử thời gian đến bằng chứng hữu ích đầu tiên của A là 10 ngày, B là 5 ngày, C là 5 tuần và D là 5 tuần. Các điểm chiến lược được đội thống nhất sau khi đối chiếu phân khúc và cách tạo khác biệt.

| Mã | Đóng góp kết quả, 50% | Phù hợp chiến lược, 30% | Tốc độ kiểm chứng, 20% | Điểm tổng | Lưu ý quyết định |
|---|---:|---:|---:|---:|---|
| A | 4 | 5 | 4 | 4,3 | Có thể tiến tới triển khai giới hạn nếu các cổng kiểm tra đều đạt |
| B | 3 | 4 | 5 | 3,7 | Công sức nhỏ hơn A; là lựa chọn đáng cân nhắc nếu năng lực hoặc lịch phụ thuộc hạn chế |
| C | 1 | 1 | 2 | 1,2 | Lưu lại ngoài trọng tâm kỳ này, không tự động đưa vào lộ trình |
| D | 3–5 | 4 | 2 | 3,1–4,1 | Ước lượng rộng; cổng kiểm tra quyền truy cập và chất lượng dữ liệu còn chưa biết |

Tính cho A: `0,50 × 4 + 0,30 × 5 + 0,20 × 4 = 4,3`.

Khoảng điểm của D thể hiện bất định ở đầu vào, không phải khoảng tin cậy thống kê. Điểm cao nhất 4,1 chỉ xảy ra khi giả định tác động được chấm 5. Đội không nên dùng riêng con số đó như thể đã được kiểm chứng.

### 6.3. Rút ra quyết định có điều kiện

Một quyết định phù hợp với các dữ kiện giả định có thể là:

1. Tiếp tục A bằng một phạm vi triển khai giới hạn, sau khi xác nhận các yêu cầu về tính đúng đắn và đo lường. Lý do là A trực tiếp xử lý nút thắt của phân khúc ưu tiên và hiện có cơ sở tốt hơn D.
2. Giữ B như một phương án nhỏ hơn. Nếu A bị chặn bởi phụ thuộc quan trọng hoặc đội chỉ còn ít năng lực, B có thể được chọn trước, với lý do được ghi rõ.
3. Chưa cam kết triển khai đầy đủ D. Thiết kế một kiểm chứng nhỏ về mức sẵn sàng cấp quyền và chất lượng dữ liệu, với phạm vi không truy cập dữ liệu thật khi chưa có cơ sở quyền truy cập phù hợp. Công việc kiểm chứng này cần được ước lượng và đánh giá riêng, không kế thừa toàn bộ điểm của D.
4. Đưa C vào danh sách ngoài trọng tâm, kèm điều kiện xem xét lại nếu chiến lược hoặc đối tượng ưu tiên thay đổi.

Đây chưa phải lịch phát hành. Khi chuyển sang lộ trình, đội còn phải xét năng lực, thứ tự phụ thuộc, cơ hội phối hợp và thời gian quan sát tác động. Chọn A cũng không bảo đảm đạt mức tăng 12 điểm phần trăm.

### 6.4. Kiểm tra độ nhạy trước khi cam kết lớn

Hãy hỏi: nếu một giả định hợp lý thay đổi, quyết định có đổi theo không?

Ví dụ, nếu A chỉ đạt mức tác động 3 thay vì 4, điểm tổng giảm từ 4,3 xuống **3,8**. Nếu D đạt mức tác động 5 và vượt qua các cổng kiểm tra, điểm D là **4,1**. Khi đó thứ tự theo điểm sẽ đảo. Đội cần biết phần bất định này có đáng đầu tư thêm để kiểm chứng trước khi cam kết hay không.

Không cần thử mọi tổ hợp. Hãy tập trung vào các đầu vào vừa chưa chắc chắn vừa có khả năng làm thay đổi lựa chọn. Nếu chỉ một thay đổi điểm rất nhỏ đã đảo thứ tự, hãy trình bày hai phương án là gần nhau và nêu đánh đổi thực tế, thay vì khẳng định một phương án thắng chắc.

### 6.5. Sản phẩm đầu ra: hồ sơ quyết định và bảng xử lý ngoại lệ

Hồ sơ dưới đây hoàn tất chuỗi từ chiến lược đến hành động của cùng ví dụ, không phải kết quả phát hành đã xảy ra. Để làm rõ ràng buộc nguồn lực, giả sử kỳ quyết định đầu tiên còn **4 tuần công sức của cùng một nhóm**, bao gồm cả kiểm tra và đo lường; không coi đó là bốn tuần lịch chắc chắn. Nếu phạm vi không thể nằm trong giới hạn này thì phải ước lượng lại trước khi cam kết.

| Trường hồ sơ | Nội dung đã điền cho tình huống giả định |
|---|---|
| Phiên bản và thời điểm hiệu lực | TC-01, hiệu lực từ đầu tuần 1 của giai đoạn 12 tuần; mọi phương án A–D dùng cùng phiên bản |
| Chiến lược và ngoài phạm vi | Doanh nghiệp dịch vụ 1–5 người, ưu tiên tự gửi hóa đơn đầu tiên; chưa đầu tư báo cáo tùy biến cho doanh nghiệp lớn |
| Kết quả và cách đo | Từ 90/300 = 30% lên 42% ở nhóm đăng ký hai tuần cuối; tử số là tổ chức gửi hóa đơn thật trong 7 ngày, mẫu số là toàn bộ tổ chức đủ điều kiện cùng nhóm |
| Phương án được ưu tiên có điều kiện | A: bản hóa đơn dùng được với thông tin tối thiểu và mẫu dịch vụ; không mở rộng sang nhập liên hệ hoặc báo cáo tùy biến |
| Căn cứ so sánh | A = 4,3; B = 3,7; C = 1,2; D = 3,1–4,1 theo trọng số 50%–30%–20%; bằng chứng A ở mức vừa, D còn yếu |
| Cổng trước triển khai thật | Kỹ thuật xác nhận không thay đổi sai hóa đơn đã phát hành và cách ly dữ liệu tổ chức; dữ liệu xác nhận đếm đúng nhóm và sự kiện gửi thật; người phụ trách triển khai xác nhận công sức không vượt ngân sách |
| Trạng thái của cổng | Hồ sơ hiện chưa có biên bản xác nhận nên ghi **chưa biết**; chỉ cho phép chuẩn bị và kiểm chứng bằng dữ liệu giả lập, chưa cho phép triển khai thật |
| Đánh đổi nguồn lực | Dành tối đa 4 tuần công sức cho phạm vi A đã gồm các cổng và đo lường; B không được cộng thêm mặc định, D chỉ được kiểm chứng nếu có dự toán riêng và phần năng lực còn lại được xác nhận; C chờ |
| Người quyết định và đầu mối | Trưởng nhóm sản phẩm chịu trách nhiệm chọn phương án; kỹ thuật, dữ liệu và hỗ trợ cung cấp xác nhận trong chuyên môn, không tự lấy điểm tổng thay cho xác nhận |
| Đo lường và xem xét lại | Theo dõi lỗi tạo/gửi hàng tuần, không vượt 1% lượt thử hợp lệ; hỗ trợ không vượt 15 yêu cầu/100 tổ chức mới đủ điều kiện; xem lại khi có bằng chứng hữu ích đầu tiên của A, dự kiến ngày 10, và sau khi nhóm cuối đủ 7 ngày quan sát |

Bảng quyết định bên dưới là phần thi hành của hồ sơ. Áp dụng hàng chặn an toàn trước, rồi mới xét điều kiện chọn phương án; điểm số không có quyền vượt qua hàng chặn.

| Điều kiện quan sát | Quyết định cụ thể | Bằng chứng cần lưu để mở lại |
|---|---|---|
| Có lỗi nghiêm trọng làm sai hóa đơn hoặc lộ dữ liệu | Dừng phần triển khai liên quan và xử lý sự cố, kể cả tỷ lệ lỗi trung bình còn dưới 1% | Kết quả khắc phục, kiểm tra lại và xác nhận của đầu mối chuyên môn |
| Một cổng của A chưa biết hoặc chưa đạt | Chưa triển khai thật A; kiểm tra bằng dữ liệu giả lập hoặc khắc phục phần chưa đạt | Xác nhận từng cổng, phạm vi và công sức đã cập nhật |
| Mọi cổng A đạt, phạm vi nằm trong 4 tuần công sức và chưa có bằng chứng đảo lựa chọn | Chọn triển khai giới hạn A; ghi lại phạm vi, nhóm quan sát và kế hoạch thu hồi trước khi đưa vào sử dụng | Hồ sơ cổng, cách tính chỉ số, người theo dõi và mốc xem lại |
| A bị chặn hoặc vượt ngân sách; B tự vượt qua các cổng và vừa năng lực còn lại | Xem xét B trước với quyết định mới có lý do; không triển khai B chỉ vì A bị chặn | Ước lượng B, xác nhận cổng riêng và công việc phải hoãn |
| D chưa rõ quyền truy cập hoặc chất lượng dữ liệu | Chưa xây đầy đủ D; chỉ xem xét một kiểm chứng an toàn được ước lượng riêng | Bằng chứng về nhu cầu, quyền truy cập phù hợp và dữ liệu đủ chất lượng |
| Chiến lược chính thức đổi phân khúc hoặc bất định làm đảo thứ hạng | Mở lại quyết định, sửa phiên bản tiêu chí nếu cần và chấm lại toàn bộ phương án trong phạm vi | Chiến lược mới hoặc dữ kiện làm thay đổi ước lượng, không sửa trọng số chỉ cho một phương án |

Ba điểm phân tích thiết kế cần giữ khi dùng lại hồ sơ:

1. **Cổng có trạng thái riêng:** ghi “chưa biết” giúp ngăn suy luận điểm 4,3 đồng nghĩa được phép triển khai, đồng thời không loại vĩnh viễn A hay D khi còn thiếu xác nhận.
2. **Tiêu chí và ngân sách tách biệt:** mức điểm của A không thể tạo thêm năng lực; B là phương án thay thế cần được đánh giá riêng chứ không phải việc nhỏ được tự động cộng vào kế hoạch.
3. **Đo và xem lại theo vòng quan sát:** ngày 10 là mốc học đầu tiên, không phải lúc tuyên bố đạt 42%; kết luận kết quả vẫn phải chờ đủ bảy ngày quan sát của nhóm cuối và kiểm tra các chỉ số bảo vệ.

## 7. Cách thống nhất tiêu chí trong đội sản phẩm

### Bước 1: Chốt phạm vi của quyết định

Ghi rõ đang chọn cơ hội cho giai đoạn nào, dùng năng lực nào và phục vụ mục tiêu nào. Một bộ tiêu chí cho thử nghiệm trong hai tuần có thể khác bộ tiêu chí cho đầu tư nền tảng trong một năm.

### Bước 2: Viết một trang bối cảnh chung

Trang này cần chứa phân khúc, vấn đề, lựa chọn chiến lược, kết quả, chỉ số bảo vệ, giới hạn nguồn lực và những điều chưa biết. Nếu đội còn bất đồng ở đây, hãy giải quyết trước khi tranh luận điểm của từng ý tưởng.

### Bước 3: Tách cổng kiểm tra, tiêu chí và thông tin bổ trợ

Đánh dấu yếu tố nào có quyền chặn triển khai, yếu tố nào dùng để so sánh và yếu tố nào cần ghi riêng. Chỉ định người xác nhận từng cổng kiểm tra, tránh để một người tự kết luận về lĩnh vực mình không có đủ chuyên môn.

### Bước 4: Thử chấm trên một nhóm phương án nhỏ

Chọn một phương án khá rõ, một phương án ranh giới và một phương án có nhiều bất định. Các thành viên chấm độc lập trước khi thảo luận để giảm việc đi theo người phát biểu đầu tiên.

Khi lệch điểm, không vội lấy trung bình. Hỏi xem người chấm đang dùng khác dữ liệu, khác giả định hay khác cách hiểu tiêu chí. Nếu hai người cùng dữ liệu vẫn không dùng được thang điểm giống nhau, cần sửa mô tả thang điểm.

### Bước 5: Chốt trọng số và người có quyền quyết định

Trọng số nên được thống nhất trước khi xem thứ hạng cuối. Đại diện sản phẩm, thiết kế, kỹ thuật, dữ liệu và vận hành có thể đóng góp bằng chứng theo phạm vi liên quan. Người chịu trách nhiệm quyết định cuối cùng cần được xác định rõ.

Đồng thuận không có nghĩa mọi ý kiến có quyền phủ quyết. Ngoại lệ cũng không được giấu đi: nếu người có thẩm quyền chọn một phương án không đứng đầu điểm, cần ghi lý do, đánh đổi và điều kiện xem xét lại.

### Bước 6: Lưu quyết định và lịch đánh giá lại

Bộ tiêu chí cần có phiên bản, ngày hiệu lực và phạm vi áp dụng. Xem xét lại khi:

- Chiến lược, phân khúc hoặc mục tiêu thay đổi.
- Xuất hiện bằng chứng mới làm sai một giả định quan trọng.
- Nguồn lực hoặc phụ thuộc thay đổi đáng kể.
- Chỉ số bảo vệ xấu đi hoặc có sự cố nghiêm trọng.
- Đến mốc đánh giá đã hẹn.

Không đổi trọng số sau mỗi cuộc họp chỉ để một ý tưởng quen thuộc được xếp cao hơn. Khi thay đổi, ghi rõ lý do và đánh giá lại tất cả phương án còn trong phạm vi bằng cùng một phiên bản tiêu chí.

## 8. Mẫu hồ sơ tiêu chí và quyết định có thể dùng ngay

### 8.1. Phiếu định nghĩa một tiêu chí

```text
Tên tiêu chí:
Câu hỏi cần trả lời:
Liên hệ với lựa chọn chiến lược hoặc kết quả nào:
Đối tượng và khoảng thời gian áp dụng:
Đơn vị đo hoặc căn cứ quan sát:
Thang đánh giá và mô tả từng mốc:
Nguồn bằng chứng được dùng:
Cách ghi khi chưa có dữ liệu:
Yếu tố gần giống cần tránh tính trùng:
Trọng số, nếu có:
Người phụ trách làm rõ:
Phiên bản và ngày hiệu lực:
```

### 8.2. Phiếu đánh giá một phương án

```text
Tên phương án và phạm vi tối thiểu đang đánh giá:
Vấn đề người dùng và phân khúc liên quan:
Giả thuyết: Nếu [thay đổi giải pháp], thì [kết quả] sẽ thay đổi, vì [cơ chế dự kiến].
Kết quả và chỉ số được kỳ vọng tác động:
Cổng kiểm tra: đạt / chưa đạt / chưa biết, kèm người xác nhận:
Điểm từng tiêu chí và lý do:
Bằng chứng, thời điểm, giới hạn:
Giả định quan trọng và khoảng ước lượng:
Công sức, chi phí duy trì, phụ thuộc:
Phương án phải trì hoãn nếu chọn việc này:
Quyết định: triển khai giới hạn / kiểm chứng / chờ / không làm:
Người quyết định và lý do, kể cả ngoại lệ so với điểm:
Cách đo sau khi đưa vào sử dụng:
Mốc hoặc sự kiện xem xét lại:
```

Hồ sơ không cần dài. Giá trị của nó nằm ở khả năng giải thích: lúc quyết định, đội biết gì, chưa biết gì và chấp nhận đánh đổi điều gì. Nó cũng giúp so sánh dự kiến với kết quả sau phát hành để cải thiện cách đánh giá, thay vì chỉ truy tìm ai đã chấm sai.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao làm lệch ưu tiên | Cách sửa |
|---|---|---|
| “Khách hàng yêu cầu” được xem là lý do đủ | Không làm rõ người yêu cầu có thuộc phân khúc ưu tiên hay nhu cầu phổ biến đến đâu | Ghi phân khúc, vấn đề bên dưới yêu cầu và bằng chứng về phạm vi ảnh hưởng |
| Chọn chỉ số dễ tăng thay cho giá trị thật | Có thể tăng số lượt thao tác nhưng không giúp người dùng hoàn thành công việc | Nối chỉ số dẫn dắt với kết quả và kiểm tra chỉ số bảo vệ |
| Ép mọi việc vào một bảng điểm | Công việc bắt buộc hoặc rủi ro nghiêm trọng có thể bị bù trừ | Tạo cổng kiểm tra và luồng xử lý riêng cho phần việc bắt buộc |
| Thiếu dữ liệu thì chấm thấp | Cơ hội mới bị loại trước khi có cơ hội học | Ghi chưa biết và cân nhắc một bước kiểm chứng nhỏ |
| Chỉ chấm tác động, không nhìn công sức | Phương án giá trị cao nhưng quá lớn có thể chiếm hết năng lực | Ghi nguồn lực, phụ thuộc và cơ hội bị bỏ lỡ bên cạnh điểm |
| Dùng quá nhiều tiêu chí gần giống | Một lập luận được thưởng lặp lại, khó thấy đánh đổi | Gộp hoặc định nghĩa lại ranh giới giữa các tiêu chí |
| Dùng kết quả điểm để bảo đảm thành công | Ước lượng có thể sai, thang điểm không phải dự báo nhân quả | Thử nghiệm phù hợp, đo kết quả thật và cập nhật giả định |
| Thay trọng số để hợp thức hóa ý tưởng đã chọn | Mất tính nhất quán và niềm tin trong đội | Chốt nguyên tắc trước, ghi phiên bản và công khai ngoại lệ |

## Bài thực hành

Bốn bài dưới đây độc lập; mọi dữ kiện là giả định và không cộng dồn với ca lập hóa đơn. Thực hiện theo thứ tự từ đo kết quả, tính điểm, xử lý ngoại lệ đến thiết kế hồ sơ tổng hợp.

### Bài 1. Viết chỉ số có thể kiểm chứng

**Đầu vào:** Một ứng dụng đặt lịch tự phục vụ cho hộ kinh doanh ghi nhận 250 tổ chức mới đủ điều kiện trong bốn tuần trước, đã loại tài khoản nội bộ và trùng. Tất cả đã đủ bảy ngày quan sát; 100 tổ chức nhận ít nhất một lịch hẹn thật trong bảy ngày từ đăng ký. Mục tiêu là 50% ở nhóm đăng ký hai tuần cuối của giai đoạn sáu tuần. Chỉ số bảo vệ là số lịch bị hủy do lỗi hệ thống không vượt 2 trên 100 lịch thật được tạo, theo dõi hàng tuần.

**Đầu ra:** Viết một phát biểu kết quả gồm phân khúc, tử số, mẫu số, khoảng quan sát, thời điểm kết luận và chỉ số bảo vệ; tính mốc ban đầu, mức tăng theo điểm phần trăm và mức tăng tương đối. Nêu vì sao không chỉ lấy tổ chức đã mở trang đặt lịch làm mẫu số.

### Bài 2. Tính điểm và kiểm tra độ nhạy

**Đầu vào:** Một ứng dụng học ngoại ngữ cho người đi làm ưu tiên hoàn thành buổi học đầu tiên tự phục vụ. Ba tiêu chí đã thống nhất là tác động kết quả 50%, phù hợp chiến lược 30%, tốc độ kiểm chứng 20%. Phương án X có điểm lần lượt 4–5–2, công sức 3 tuần; phương án Y có điểm 3–4–5, công sức 1 tuần của cùng một nhóm. Các cổng triển khai của cả hai đã được xác nhận đạt; ngân sách chỉ đủ 3 tuần công sức. Điểm tác động của X còn có thể giảm từ 4 xuống 3 khi kiểm tra lại giả định, các điểm khác không đổi.

**Đầu ra:** Tính điểm X và Y ở hai kịch bản; chỉ ra có đảo thứ hạng không; ghi một đề xuất có điều kiện và cơ hội bị bỏ lỡ. Không tự chia điểm cho công sức hoặc giả định được làm cả hai nguyên trạng.

### Bài 3. Xử lý cổng chưa biết dù điểm cao

**Đầu vào:** Một sản phẩm cộng tác cho nhóm nhỏ có M là chức năng xuất tài liệu vào thư mục dùng chung, tổng điểm 4,6, cần 2 tuần công sức; quyền truy cập giữa các nhóm **chưa được kiểm tra**. N là sửa hướng dẫn trong sản phẩm, điểm 3,8, cần 1 tuần công sức; mọi cổng đã đạt. Cả hai phục vụ cùng mục tiêu và được xem là đáng đầu tư nếu đủ điều kiện. Đội còn 2 tuần công sức, có thể kiểm chứng quyền của M bằng dữ liệu giả lập trong 1 ngày công của chính nhóm này; 1 tuần công sức bằng 5 ngày công. Không có nghĩa vụ bắt buộc khác.

**Đầu ra:** Lập bảng xử lý ba trạng thái của cổng M: đạt, chưa đạt, chưa biết; chọn bước tiếp theo cho tình trạng hiện tại, chỉ rõ ngân sách còn lại và điều kiện để M được cân nhắc lại. Giải thích vì sao điểm 4,6 không cho phép bỏ qua cổng và vì sao kiểm chứng xong không tạo thêm năng lực triển khai.

### Bài 4. Thiết kế bộ tiêu chí và hồ sơ tổng hợp

Một sản phẩm quản lý công việc cho nhóm dịch vụ 3–10 người đang có định hướng: giúp nhóm tự bắt đầu dự án đầu tiên mà không cần buổi hướng dẫn trực tiếp. Chưa ưu tiên mở rộng sang khách hàng doanh nghiệp lớn.

Trong bốn tuần vừa qua, có 400 không gian làm việc mới đủ điều kiện. Tất cả đã đủ bảy ngày quan sát; 140 không gian đã tạo dự án và có ít nhất hai thành viên hoàn thành một công việc trong bảy ngày sau đăng ký. Tài khoản nội bộ, tài khoản thử nghiệm và bản ghi trùng đã được loại theo một quy tắc thống nhất.

Mục tiêu của giai đoạn tám tuần tới là tăng tỷ lệ này lên 45% ở nhóm đăng ký hai tuần cuối. Đội sẽ chờ nhóm cuối cùng đủ bảy ngày quan sát trước khi kết luận. Chỉ số bảo vệ là tỷ lệ không gian mới gửi yêu cầu hỗ trợ về khởi tạo không vượt 20%; mốc hiện tại là 15%. Giả sử phép đếm yêu cầu hỗ trợ đã được chuyển thành số không gian có ít nhất một yêu cầu, để tránh tính nhiều lần một không gian.

Ba đề xuất đang được cân nhắc:

- **P:** mẫu dự án theo loại dịch vụ. Dữ liệu cho thấy 120 không gian trong nhóm 400 bỏ dở ở bước tạo cấu trúc dự án; chưa biết bao nhiêu trường hợp do không biết cấu trúc phù hợp. Dự kiến cần hai tuần triển khai.
- **Q:** bộ phê duyệt nhiều cấp cho doanh nghiệp trên 200 người. Có hai yêu cầu từ khách hàng lớn, chưa có bằng chứng về nhu cầu của nhóm 3–10 người. Dự kiến sáu tuần triển khai.
- **R:** hướng dẫn khởi tạo có nhân viên gọi riêng cho từng nhóm. Có thể thử ngay nhưng năng lực hỗ trợ hiện tại chỉ đủ phục vụ 10% số không gian mới.

Giả sử đội còn bốn tuần công sức triển khai trong giai đoạn này. Không có yêu cầu bắt buộc nào khác được cung cấp. Các ca trong bài tập này độc lập với ví dụ lập hóa đơn phía trên.

**Đầu ra cần nộp:** hoàn thành đủ sáu phần sau trong một hồ sơ quyết định.

1. Viết phát biểu kết quả, gồm tử số, mẫu số, mốc ban đầu, mức mong muốn và chỉ số bảo vệ.
2. Đề xuất ba tiêu chí so sánh, mỗi tiêu chí có câu hỏi đánh giá, ít nhất ba mốc thang điểm và nguồn bằng chứng.
3. Nêu hai cổng kiểm tra không được bù trừ bằng tổng điểm.
4. Chọn trọng số, giải thích đánh đổi và chỉ ra yếu tố không đưa vào tổng điểm để tránh tính trùng.
5. Nêu phương án nên kiểm chứng trước, điều chưa biết cần làm rõ và lý do chưa thể chỉ dựa vào dữ liệu hiện có để chấm điểm tác động chính xác.
6. Nêu một sự kiện đủ làm đội xem xét lại bộ tiêu chí.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

Với các tổ chức mới thuộc hộ kinh doanh tự đăng ký, tăng tỷ lệ nhận ít nhất một lịch hẹn thật trong bảy ngày từ đăng ký từ **100/250 = 40%** lên **50%** ở nhóm đăng ký hai tuần cuối của giai đoạn sáu tuần. Tử số là số tổ chức đủ điều kiện có hành vi thành công; mẫu số là toàn bộ tổ chức mới đủ điều kiện cùng nhóm đăng ký, kể cả không quay lại. Kết luận sau khi tổ chức đăng ký cuối cùng đủ bảy ngày quan sát; theo dõi hàng tuần tỷ lệ lịch bị hủy do lỗi hệ thống trên tổng lịch thật được tạo, không vượt 2%.

Mức tăng là **10 điểm phần trăm**, tương đương **25% so với mốc ban đầu**, vì 10/40 = 0,25. Chỉ lấy tổ chức đã mở trang đặt lịch sẽ bỏ nhóm thất bại sớm ra khỏi mẫu số và có thể làm tỷ lệ trông tốt hơn mà không tạo thêm giá trị.

### Đáp án Bài 2

- Ban đầu: X = 0,5 × 4 + 0,3 × 5 + 0,2 × 2 = **3,9**; Y = 0,5 × 3 + 0,3 × 4 + 0,2 × 5 = **3,7**. X đứng trước theo điểm, nhưng chiếm cả 3 tuần công sức và làm Y phải chờ.
- Khi điểm tác động X còn 3: X = 1,5 + 1,5 + 0,4 = **3,4**, thấp hơn Y = 3,7. Thứ hạng đảo nên cần làm rõ giả định tác động của X trước cam kết lớn; nếu cần nghiên cứu thêm phải tính chi phí đó trong 3 tuần.
- Một đề xuất hợp lệ: giữ Y là phương án triển khai nhanh nếu bất định X chưa được giải quyết với chi phí chấp nhận được; chỉ chọn X khi có cơ sở giữ mức tác động và phạm vi vừa ngân sách. Chọn Y dùng 1 tuần, còn 2 tuần không đủ X nguyên trạng; chọn X dùng hết năng lực. Không có căn cứ coi chênh lệch 0,2 điểm ban đầu là một bảo đảm X tốt hơn.

### Đáp án Bài 3

| Trạng thái cổng M | Xử lý | Điều kiện để thay đổi |
|---|---|---|
| Đạt | Chỉ được cân nhắc triển khai, còn phải kiểm tra ngân sách và đánh đổi với N | Ước lượng cập nhật vừa phần năng lực còn lại; nếu không, chia nhỏ có ước lượng lại hoặc chuyển kỳ |
| Chưa đạt | Không triển khai thật phần M có rủi ro; xác định phạm vi khắc phục | Kiểm tra lại đạt sau sửa lỗi, có xác nhận và dự toán mới |
| Chưa biết | Kiểm chứng quyền bằng dữ liệu giả lập; chưa cho M dùng dữ liệu thật | Kết quả kiểm tra quyền phân biệt đúng nhóm, có người chuyên môn xác nhận |

Hiện tại có thể chọn **N 5 ngày + kiểm chứng M 1 ngày = 6/10 ngày công**, còn **4 ngày công**. N tạo tiến triển đủ điều kiện, kiểm chứng M giảm bất định mà không bỏ qua an toàn. M nguyên trạng cần 10 ngày nên không thể chen vào phần 4 ngày còn lại; ngay cả chỉ kiểm chứng M trước cũng còn 9 ngày, vẫn không đủ 10 ngày triển khai theo ước lượng ban đầu. Điểm 4,6 không bù được quyền truy cập sai hoặc chưa xác minh; M chỉ mở lại khi cổng đạt và có phạm vi, ước lượng, nguồn lực phù hợp.

### Đáp án Bài 4

1. **Kết quả:** mốc ban đầu là **140/400 = 35%**; mục tiêu 45% tăng **10 điểm phần trăm**, tương đương khoảng **28,6%** so với mốc ban đầu. Tử số gồm không gian tạo dự án và có ít nhất hai thành viên hoàn thành một công việc trong bảy ngày; mẫu số gồm toàn bộ không gian mới đủ điều kiện cùng nhóm đăng ký, không chỉ nhóm đã tạo dự án. Đánh giá nhóm đăng ký hai tuần cuối sau khi tất cả đủ bảy ngày quan sát. Tỷ lệ không gian có ít nhất một yêu cầu hỗ trợ khởi tạo không vượt 20%, so với mốc 15%; không dùng số yêu cầu thô thay cho số không gian.
2. **Ba tiêu chí:** có thể dùng bảng dưới đây; đây là một bộ neo giả định cho chính bài tập này, không sao chép ngưỡng như chuẩn ngành.

| Tiêu chí và câu hỏi | Mốc điểm 1 / 3 / 5 | Bằng chứng cần dùng |
|---|---|---|
| Đóng góp kết quả: thay đổi tỷ lệ khởi đầu thành công trên toàn nhóm bao nhiêu? | Dưới 1 / từ 3 đến dưới 6 / từ 10 điểm phần trăm trở lên; điểm 2 cho 1 đến dưới 3, điểm 4 cho 6 đến dưới 10 | Dữ liệu bỏ dở, nghiên cứu nguyên nhân và thử nghiệm phù hợp; chưa đủ dữ liệu thì ghi chưa biết, không ép vào điểm 1 |
| Phù hợp chiến lược: có củng cố tự phục vụ của nhóm 3–10 người không? | Ngoài phân khúc / hỗ trợ gián tiếp / trực tiếp gỡ trở ngại tự khởi tạo; điểm 2 và 4 cần lập luận giữa hai neo | Định hướng đã thống nhất, bằng chứng nhu cầu đúng phân khúc |
| Tốc độ kiểm chứng: khi nào có bằng chứng đủ giúp quyết định bước tiếp? | Trên 6 / trên 2 đến 4 / không quá 1 tuần; điểm 2 cho trên 4 đến 6, điểm 4 cho trên 1 đến 2 tuần | Kế hoạch kiểm chứng gồm chuẩn bị, tuyển đúng đối tượng và chờ quan sát |

3. **Cổng kiểm tra:** không làm lộ dữ liệu giữa các không gian và có đo lường đủ kiểm tra kết quả, chỉ số bảo vệ. Mỗi cổng cần đầu mối xác nhận cùng trạng thái đạt/chưa đạt/chưa biết. Giới hạn bốn tuần công sức cũng phải được kiểm tra: Q cần sáu tuần nên không thể cam kết nguyên trạng khi chưa đổi nguồn lực hoặc chia nhỏ có ước lượng lại.
4. **Trọng số:** 50% kết quả, 30% chiến lược, 20% tốc độ học là một phương án có lý do: ưu tiên thay đổi tỷ lệ khởi đầu, giữ hướng nhóm nhỏ, vẫn cần học trong tám tuần. Độ phủ không cộng thêm nếu đã nằm trong tác động trên toàn nhóm; mức chắc chắn ghi riêng, không thưởng điểm rồi nhân thêm lần nữa. Chi phí, phụ thuộc và công việc bị hoãn vẫn phải hiện cạnh điểm.
5. **Kiểm chứng trước:** P đáng kiểm chứng vì liên quan nút bỏ dở và hướng tự phục vụ, nhưng 120 trường hợp bỏ dở không có nghĩa 120 trường hợp sẽ thành công nhờ mẫu. Làm rõ nguyên nhân, thử khả năng chọn/dùng mẫu, rồi quan sát hành vi thật bằng phương pháp phù hợp. R có thể hỗ trợ nghiên cứu một số ca, nhưng năng lực chỉ phủ 10% và gọi riêng chưa phải giải pháp tự phục vụ mở rộng; phải tách chi phí nghiên cứu khỏi dịch vụ phải vận hành. Q có tín hiệu ở phân khúc khác, chưa đủ để ưu tiên cho kết quả hiện tại. Chưa có dữ liệu tác động đáng tin cậy để ép P, Q, R vào tổng điểm chính xác.
6. **Sự kiện xem lại:** nếu chiến lược chính thức chuyển sang doanh nghiệp lớn, cần viết lại đối tượng, kết quả và căn cứ đánh giá, không chỉ nâng điểm Q. Bằng chứng mới bác bỏ nguyên nhân bỏ dở, biến động nguồn lực hoặc chỉ số bảo vệ xấu đi cũng là căn cứ mở lại quyết định có ghi phiên bản.

</details>

## Câu hỏi tự kiểm tra

1. “Phát hành luồng mới” khác “tăng tỷ lệ hoàn thành công việc của người dùng” như thế nào khi thiết lập ưu tiên?
2. Vì sao điểm 4 trên thang đánh giá 1–5 không có nghĩa tạo giá trị gấp đôi điểm 2?
3. “Chưa biết tác động” và “đã có bằng chứng tác động thấp” nên dẫn đến cách xử lý khác nhau ra sao?
4. Điều gì sai nếu vừa thưởng điểm cho bằng chứng mạnh, vừa nhân tổng điểm với mức chắc chắn mà không chủ động xác định đánh đổi đó?
5. Vì sao phỏng vấn trong một ngày không tự động có điểm tốc độ kiểm chứng cao khi câu hỏi cần trả lời là tác động thực tế lên hành vi sau bảy ngày?
6. Khi có bằng chứng mới làm đổi điểm một ý tưởng nhưng chiến lược không đổi, có cần sửa ngay trọng số cho tất cả không? Khi nào mới nên sửa bộ tiêu chí?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. Phát hành là **đầu ra** do đội tạo; tăng tỷ lệ hoàn thành là **kết quả** cần quan sát ở người dùng. Ưu tiên dựa vào cơ chế và bằng chứng tác động, vì phát hành đúng lịch vẫn có thể không tháo được trở ngại.
2. Thang 1–5 mô tả mức xếp hạng bằng các mốc neo, không bảo đảm khoảng cách giá trị giữa các mức bằng nhau. Cộng trọng số là quy ước hỗ trợ thảo luận, không biến điểm thành doanh thu hoặc tỷ lệ thành công.
3. Chưa biết thì ghi bất định và xem có đáng kiểm chứng nhỏ không; biết thấp thì dùng bằng chứng đó để cân nhắc giảm ưu tiên trong phạm vi mục tiêu. Ép cả hai vào điểm 1 có thể loại cơ hội mới trước khi học được điều quan trọng.
4. Cùng một yếu tố được tác động hai lần, khiến phương án quen thuộc được ưu ái nhiều hơn dự định. Bài học ghi mức chắc chắn riêng để thảo luận nên học hay nên xây; nếu dùng phương pháp khác, đội phải định nghĩa lại tác động của nó thay vì ghép công thức tùy tiện.
5. Tốc độ được tính đến **bằng chứng hữu ích cho đúng câu hỏi**, gồm thời gian chờ quan sát. Phỏng vấn có thể làm rõ cách hiểu hoặc nhu cầu, nhưng một ngày không đủ quan sát trọn hành vi sau bảy ngày và không tự chứng minh quan hệ nhân quả.
6. Trước hết cập nhật bằng chứng, ước lượng và quyết định dưới cùng tiêu chí đang có; không chỉnh trọng số chỉ để giữ thứ hạng cũ. Chỉ sửa bộ tiêu chí có phiên bản khi mục tiêu, chiến lược, phạm vi hay cách đánh giá không còn phù hợp, rồi áp dụng nhất quán cho mọi phương án còn trong phạm vi.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ phân khúc ưu tiên, cách tạo khác biệt và ít nhất một hướng chủ động chưa làm.
- [ ] Định nghĩa tử số, mẫu số, loại trừ, khoảng quan sát và thời điểm đủ dữ liệu của chỉ số kết quả.
- [ ] Ghi mốc ban đầu, mức mong muốn, thời hạn; phân biệt điểm phần trăm với phần trăm tăng tương đối.
- [ ] Tách cổng bắt buộc khỏi tổng điểm, chỉ định người xác nhận và không coi “chưa biết” là “đạt”.
- [ ] Mỗi tiêu chí có câu hỏi, mốc neo, nguồn bằng chứng và cách ghi khi thiếu dữ liệu.
- [ ] Tổng trọng số bằng 100%; kiểm tra không tính trùng tác động, độ phủ, chi phí hoặc mức chắc chắn.
- [ ] So sánh phương án cùng mức phạm vi; ghi công sức, phụ thuộc, vận hành và công việc phải hoãn trong đúng ngân sách.
- [ ] Ghi giới hạn bằng chứng và thử thay đổi ít nhất một giả định có khả năng đảo lựa chọn trước cam kết lớn.
- [ ] Ghi quyết định, người chịu trách nhiệm, nhánh bị chặn và điều kiện mở lại; không tự đổi thứ hạng thành lịch phát hành.
- [ ] Có ngưỡng chỉ số bảo vệ, cơ chế dừng khi sự cố nghiêm trọng, mốc xem lại và phiên bản tiêu chí dùng cho toàn bộ phương án.

## 9. Tóm tắt

Thiết lập tiêu chí ưu tiên bắt đầu từ lựa chọn chiến lược và kết quả muốn tạo ra, không bắt đầu từ công thức chấm điểm. Bộ tiêu chí hữu ích cần ít yếu tố nhưng phân biệt được phương án, có thang đánh giá rõ và có bằng chứng đi kèm.

Tách điều kiện bắt buộc khỏi yếu tố có thể đánh đổi; để mức chắc chắn, chi phí và phụ thuộc nhìn thấy được; ghi điều chưa biết thay vì tạo độ chính xác giả. Điểm số giúp đội đặt câu hỏi nhất quán, còn quyết định cuối phải giải thích được vì sao nên đầu tư, cần kiểm chứng gì và khi nào sẽ xem xét lại.

## Tài liệu tham khảo

1. [Schwaber & Sutherland, The Scrum Guide 2020](https://scrumguides.org/scrum-guide.html). Tra các mục Product Owner, Product Backlog và Product Goal để đối chiếu trách nhiệm tối đa hóa giá trị, sắp xếp công việc và mục tiêu sản phẩm; Scrum Guide không quy định bộ trọng số 50%–30%–20% của ví dụ.
2. [Atlassian, Prioritizing ideas for effective product development](https://www.atlassian.com/software/jira/product-discovery/resources/handbook/prioritization). Tra cách nối ưu tiên với kết quả, kết hợp dữ liệu định tính/định lượng và tổ chức thảo luận có tiêu chí chung; dùng để kiểm tra phần chiến lược, bằng chứng và rà soát ưu tiên.
3. [Intercom, RICE: Simple prioritization for product managers](https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers). Tra định nghĩa reach, impact, confidence, effort và lưu ý không dùng điểm như quy tắc cứng. Đây là phương pháp khác để đối chiếu cách chọn yếu tố, không phải công thức đang dùng trong bài; không ghép thêm RICE vào bảng điểm minh họa.
