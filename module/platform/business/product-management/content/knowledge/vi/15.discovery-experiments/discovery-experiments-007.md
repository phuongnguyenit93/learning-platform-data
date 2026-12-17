# Đánh giá khả thi kỹ thuật bằng spike hoặc proof of concept

> **Trọng tâm bài học:** Chọn spike hoặc PoC để kiểm chứng bất định kỹ thuật có thể thay đổi quyết định sản phẩm, thay vì xây một bản trình diễn cho đẹp. **Nguyên tắc cốt lõi:** Chỉ kết luận khả thi trong dữ liệu, tải, tài nguyên và tiêu chí đã thử; một lỗi tính đúng bắt buộc không thể được bù bằng tốc độ tốt.

## Mục tiêu học tập

- Phân biệt spike, PoC, prototype và MVP theo câu hỏi cần kiểm chứng và đầu ra mong đợi.
- Viết thẻ thử nghiệm có giả thuyết có điều kiện, ngưỡng, điều kiện loại và giới hạn thời gian rõ ràng.
- Thiết kế ma trận thử bao phủ đường đi chính, đầu vào lỗi, gián đoạn và các phụ thuộc còn mô phỏng.
- Tính số lượt tải, số công việc và chi phí theo đúng đơn vị, giả định và phạm vi phép đo.
- Chuyển kết quả kỹ thuật thành quyết định tiếp tục, sửa phương án, dừng hoặc bổ sung bằng chứng mà không cam kết vượt phạm vi.

Một ý tưởng có thể giải quyết đúng vấn đề của người dùng nhưng vẫn chưa đủ cơ sở để đưa vào lộ trình. Nhóm có thể chưa biết hệ thống hiện tại có xử lý được lượng dữ liệu cần thiết, một tích hợp có cung cấp đủ thông tin, hay chi phí vận hành có nằm trong ngân sách. Nếu những điều chưa biết này bị biến thành giả định ngầm, sản phẩm dễ được hứa ngày ra mắt trước khi có một phương án xây dựng đáng tin cậy.

Trong khám phá sản phẩm, **spike** và **proof of concept (PoC, bản chứng minh nguyên lý)** giúp giảm những bất định kỹ thuật quan trọng trước khi đầu tư lớn. Giá trị của chúng nằm ở quyết định tốt hơn sau thử nghiệm, không nằm ở số dòng mã hay độ đẹp của bản trình diễn.

Bài học này trình bày cách người quản lý sản phẩm phối hợp với kỹ sư để đặt câu hỏi khả thi, chọn phép thử vừa đủ, đọc bằng chứng và cập nhật phạm vi, ưu tiên hoặc lộ trình. Các tình huống và số liệu trong bài là giả định phục vụ học tập, không phải kết quả kiểm thử của một hệ thống đang vận hành.

## 1. Khả thi kỹ thuật cần được phát biểu có điều kiện

Câu hỏi “Có làm được không?” thường quá rộng. Với đủ thời gian, tiền và thay đổi kiến trúc, nhiều phương án có thể thực hiện được. Câu hỏi hữu ích hơn là:

> Với dữ liệu, tải, hệ thống phụ thuộc, năng lực nhóm và ngân sách đã nêu, phương án nào có thể đáp ứng kết quả tối thiểu mà sản phẩm cần?

Một phát biểu khả thi nên có ít nhất bốn thành phần:

- **Kết quả cần đạt:** người dùng hoặc hệ thống phải làm được việc gì.
- **Điều kiện:** dữ liệu, tải, môi trường và các phụ thuộc nào được áp dụng.
- **Giới hạn chấp nhận:** thời gian xử lý, độ đúng, tài nguyên, chi phí hoặc thời hạn nào không được vượt.
- **Quyết định liên quan:** bằng chứng sẽ giúp tiếp tục, thu hẹp phạm vi, đổi phương án hay dừng đầu tư.

Ví dụ yếu:

> Có thể nhập tệp hàng hóa lớn.

Ví dụ có thể kiểm tra:

> Với tệp CSV tối đa 100.000 dòng và 50 MiB, phương án nhập nền có thể ghi đúng các dòng hợp lệ, trả danh sách dòng lỗi và hoàn tất trong 120 giây trong điều kiện tải đã định; gửi lại cùng một yêu cầu sau gián đoạn không được tạo thêm bản ghi.

Ở ví dụ sau, “đúng”, “hoàn tất” và “cùng một yêu cầu” vẫn cần được định nghĩa trước khi chạy. Đó chính là công việc thiết kế phép thử, thay vì để mọi người diễn giải khác nhau sau khi xem kết quả.

### Phân biệt các loại bất định

| Loại bất định | Câu hỏi điển hình | Spike hoặc PoC có thể đóng góp gì? |
|---|---|---|
| Giá trị với người dùng | Người dùng có thực sự cần nhập hàng loạt không? | Chỉ hỗ trợ gián tiếp; cần thêm bằng chứng về vấn đề và hành vi |
| Khả năng sử dụng | Người dùng có hiểu cách sửa các dòng bị lỗi không? | Có thể cung cấp luồng để thử, nhưng phải tổ chức kiểm tra sử dụng riêng |
| Khả thi kỹ thuật | Có xử lý đúng, đủ nhanh và phục hồi được không? | Là trọng tâm của phép thử kỹ thuật |
| Hiệu quả kinh doanh | Doanh thu hoặc lợi ích có bù tổng chi phí không? | Cung cấp một phần đầu vào chi phí, chưa xác nhận toàn bộ bài toán |

Đừng dùng kết quả “chạy được” để kết luận người dùng muốn sản phẩm. Ngược lại, nhu cầu cao cũng không làm mất đi một giới hạn kỹ thuật chưa được giải quyết.

## 2. Chọn spike, PoC hay một hình thức khác

### Spike: tìm câu trả lời cho một bất định hẹp

Spike là một hoạt động tìm hiểu có giới hạn thời gian. Nó có thể bao gồm đọc tài liệu kỹ thuật đã được phép sử dụng, thử một thư viện, khảo sát dữ liệu mẫu, đo một thao tác hoặc so sánh vài phương án nhỏ. Spike không bắt buộc tạo ra phần mềm chạy xuyên suốt.

Ví dụ:

- Xác định giao diện tích hợp có cung cấp trường dữ liệu bắt buộc và giới hạn truy cập phù hợp hay không.
- So sánh cách đọc toàn bộ tệp với cách đọc tuần tự để biết rủi ro bộ nhớ nằm ở đâu.
- Kiểm tra khả năng sử dụng một thành phần sẵn có thay vì tự xây mới.

Đầu ra tối thiểu là câu trả lời, bằng chứng đi kèm, giới hạn của câu trả lời và đề xuất bước tiếp theo.

### PoC: chứng minh phần cơ chế khó nhất hoạt động

PoC là một hiện thực tối giản nhằm chứng minh một cơ chế hoặc một chuỗi xử lý quan trọng. Với tính năng nhập dữ liệu, PoC có thể nối được đường đi từ nhận tệp, tạo công việc nền, xử lý dữ liệu đến ghi kết quả và báo hoàn tất.

PoC cần chạy qua chỗ đang bất định. Nếu khó khăn nằm ở ghi dữ liệu và phục hồi khi gián đoạn, một màn hình tải tệp với kết quả giả lập không chứng minh được phần đó.

| Tiêu chí | Spike | PoC |
|---|---|---|
| Câu hỏi chính | Cần hiểu điều gì để chọn hướng? | Cơ chế quan trọng có hoạt động trong điều kiện đã định không? |
| Hình thức | Nghiên cứu, phép đo nhỏ, thử nghiệm cô lập | Bản hiện thực tối thiểu của đường đi quan trọng |
| Đầu ra | Kết luận có bằng chứng, lựa chọn và bất định còn lại | Kết quả chạy, số đo, lỗi quan sát được và điều kiện tái hiện |
| Rủi ro thường gặp | Tìm hiểu lan man, thiếu quyết định | Biến thành sản phẩm thu nhỏ hoặc được đưa thẳng vào vận hành |

Ranh giới giữa hai hình thức không tuyệt đối. Một spike có thể chứa mã thử nghiệm; một PoC có thể cần khảo sát tài liệu. Quan trọng là xác định trước cần học điều gì và khi nào đã có đủ bằng chứng để dừng.

### Không nhầm với prototype và MVP

- **Prototype giao diện** giúp khám phá tương tác, thông tin và cách người dùng hiểu luồng. Nó có thể dùng dữ liệu giả hoặc không có hệ thống phía sau.
- **MVP** là phiên bản tối thiểu cung cấp giá trị cho một nhóm người dùng thực, đồng thời tạo điều kiện học từ việc sử dụng thực tế. Vì có người dùng thật, nó cần các bảo đảm vận hành tương ứng với bối cảnh.
- **PoC** có thể hoàn thành nhiệm vụ dù sau đó toàn bộ mã bị bỏ. Nó không mặc nhiên đáp ứng tiêu chuẩn bảo trì, giám sát, hỗ trợ hay phát hành.

Nếu bất định là nhu cầu, đừng chọn PoC chỉ vì nhóm quen viết mã. Nếu bất định là tính đúng của cơ chế xử lý, đừng dùng một prototype đẹp để thay thế bằng chứng kỹ thuật.

## 3. Chọn rủi ro đáng thử trước

Không cần tổ chức spike cho mọi chi tiết. Hãy ưu tiên những điều vừa chưa biết rõ, vừa có thể làm thay đổi đáng kể quyết định sản phẩm.

Với mỗi bất định, nhóm ghi lại:

1. Hiện đang giả định điều gì?
2. Nếu giả định sai, sản phẩm bị ảnh hưởng ra sao?
3. Đã có bằng chứng nào và bằng chứng đó còn phù hợp không?
4. Có phép thử nhỏ nào đủ phân biệt các hướng hành động?
5. Chi phí và thời gian của phép thử có hợp lý so với hậu quả của quyết định sai không?

Ví dụ cho tính năng nhập dữ liệu:

| Bất định | Hậu quả nếu sai | Hướng xử lý đầu tiên |
|---|---|---|
| Chưa biết giới hạn bộ nhớ khi đọc tệp lớn | Có thể phải đổi cơ chế xử lý | Spike đo bộ nhớ với dữ liệu đại diện |
| Chưa biết gửi lại sau gián đoạn có tạo bản ghi trùng | Có thể làm sai dữ liệu người dùng | PoC kiểm tra đường đi phục hồi và tính đúng |
| Chưa chọn màu thanh tiến độ | Ít ảnh hưởng quyết định khả thi | Không dùng ngân sách spike để xử lý |
| Chưa có quyền dùng một nguồn dữ liệu cần thiết | Có thể chặn toàn bộ phương án | Xác minh điều kiện truy cập trước khi xây tích hợp |

Có thể chấm mức bất định, mức ảnh hưởng và chi phí thử để hỗ trợ thảo luận. Điểm số là công cụ sắp xếp, không phải xác suất khách quan. Không nên cộng vài con số chủ quan rồi coi đó là bằng chứng phương án chắc chắn thành công.

Một phép thử thường đáng làm khi nó có khả năng ngăn nhóm xây sai giải pháp, phát hiện sớm một giới hạn khó đảo ngược, hoặc giúp chọn một phương án đơn giản hơn. Nếu kết quả thế nào nhóm cũng quyết định giống nhau, cần xem lại giá trị của phép thử.

## 4. Viết một thẻ thử nghiệm trước khi bắt đầu

Một thẻ thử nghiệm ngắn giúp tránh thay tiêu chí sau khi đã xem kết quả. Người quản lý sản phẩm giữ rõ mục tiêu và giới hạn kinh doanh; kỹ sư giúp biến chúng thành điều kiện có thể kiểm tra.

```text
Tên thử nghiệm:
Quyết định cần hỗ trợ:
Bất định quan trọng nhất:
Giả thuyết có điều kiện:
Phương án đang thử và phương án thay thế:

Trong phạm vi:
Ngoài phạm vi:
Dữ liệu, tải, môi trường và phụ thuộc:
Cách xác định kết quả đúng:
Chỉ số, cách đo và ngưỡng chấp nhận:
Điều kiện loại ngay:
Giới hạn thời gian và nguồn lực:
Điều kiện dừng sớm:

Người thực hiện:
Người cùng đọc kết quả và ra quyết định:
Bằng chứng cần lưu:
Hành động dự kiến khi đạt / không đạt / chưa kết luận được:
```

### Viết giả thuyết có thể bị bác bỏ

Giả thuyết “công nghệ này phù hợp” rất khó kiểm tra. Hãy viết theo cấu trúc:

> Trong điều kiện C, phương án A đạt kết quả K trong giới hạn L; nếu không đạt, nhóm sẽ xem xét hành động D.

Ví dụ:

> Với hai worker có tài nguyên giới hạn và năm yêu cầu nhập đồng thời từ năm không gian làm việc độc lập, phương án xử lý nền đáp ứng thời gian hoàn tất đã định mà không ghi thừa hoặc thiếu dữ liệu. Nếu không đạt, nhóm sẽ xem lại giới hạn tệp hoặc phương án xử lý trước khi cam kết tính năng.

Một kết quả không đạt không đồng nghĩa mọi phương án đều bất khả thi. Nó bác bỏ hoặc làm yếu đi một phát biểu cụ thể trong điều kiện đã thử.

### Tách chỉ số chính, giới hạn bảo vệ và điều kiện loại

- **Chỉ số chính** phản ánh điều đang cần học, chẳng hạn thời gian hoàn tất công việc.
- **Giới hạn bảo vệ** ngăn cách đạt chỉ số bằng một đánh đổi không chấp nhận được, chẳng hạn dùng bộ nhớ vượt cấu hình dự kiến.
- **Điều kiện loại** là lỗi khiến phương án chưa được chấp nhận dù các chỉ số khác tốt, chẳng hạn ghi sai dữ liệu hoặc tạo bản ghi trùng khi xử lý lại cùng yêu cầu.

Ngưỡng phải có lý do từ nhu cầu sử dụng và ràng buộc kinh doanh. Con số dùng trong PoC có thể chỉ là ngưỡng khám phá tạm thời. Cần ghi rõ điều đó để người đọc không hiểu nhầm thành cam kết chất lượng khi phát hành.

## 5. Thiết kế phép thử đủ đại diện

### Chọn đúng đường đi cần chứng minh

Vẽ luồng đơn giản và đánh dấu phần bất định:

```mermaid
flowchart TD
    A["Nhận yêu cầu"] --> B["Xếp hàng"]
    B --> C["Đọc và kiểm tra"]
    C -->|Dòng không hợp lệ| D["Lưu báo cáo dòng lỗi"]
    C -->|Dòng hợp lệ| E["Ghi dữ liệu"]
    D --> F["Tổng hợp kết quả"]
    E --> F
    E -->|Gián đoạn| G["Khởi động lại hoặc nhận lại yêu cầu"]
    G --> H["Đối chiếu cùng mã yêu cầu"]
    H --> B
    F --> I["Đối chiếu với kết quả chuẩn"]
```

Nhánh gián đoạn là điểm cần chủ động thử, không phải bảo đảm rằng cơ chế chống ghi lặp đã hoạt động. PoC chỉ chứng minh được nhánh đó khi kết quả sau phục hồi cũng được đối chiếu; việc quay lại hàng đợi chưa đủ để kết luận đúng.

Nếu sản phẩm phải phụ thuộc vào một dịch vụ bên ngoài, cần phân biệt phần nào được chạy thật trong môi trường thử và phần nào được mô phỏng. Một mô phỏng phản hồi ngay không thể xác nhận độ trễ, hạn mức hay hành vi lỗi của dịch vụ thật.

Khi chưa có quyền truy cập phụ thuộc bắt buộc, có thể kiểm tra các phần độc lập. Kết luận phải giữ nguyên giới hạn: đường đi tích hợp chưa được chứng minh.

### Dữ liệu phải kiểm tra được tính đúng

Dùng dữ liệu tổng hợp hoặc dữ liệu đã được phép xử lý, với phạm vi truy cập tối thiểu cần thiết. Không cần sao chép dữ liệu cá nhân thật chỉ để tạo một phép thử tải.

Dữ liệu thử nên thể hiện các đặc điểm ảnh hưởng tới cơ chế:

- Kích thước tệp và số lượng bản ghi.
- Độ dài trường, giá trị rỗng, ký tự có dấu và định dạng dữ liệu.
- Tỷ lệ bản ghi không hợp lệ, bản ghi trùng hoặc tham chiếu không tồn tại nếu thuộc phạm vi.
- Phân bố dữ liệu lệch, thay vì mọi bản ghi đều có kích thước và đường đi xử lý như nhau.
- Trạng thái dữ liệu đã tồn tại trước khi nhập, nếu sản phẩm có hỗ trợ cập nhật.

Cần có một **kết quả chuẩn để đối chiếu**: bản ghi nào phải được ghi, bản ghi nào phải bị từ chối, giá trị sau cùng là gì. Chỉ thấy thông báo “thành công” chưa đủ để xác nhận tính đúng.

### Đo cả điều kiện bình thường lẫn giới hạn quan trọng

Tùy rủi ro, ma trận thử có thể gồm:

| Chiều thử | Ví dụ điều kiện | Vì sao cần kiểm tra? |
|---|---|---|
| Quy mô dữ liệu | Nhỏ, mục tiêu, sát giới hạn | Phát hiện giả định chỉ đúng trên dữ liệu nhỏ |
| Tải | Một yêu cầu, nhiều yêu cầu đồng thời | Thấy thời gian chờ và cạnh tranh tài nguyên |
| Chất lượng đầu vào | Hợp lệ, có dòng lỗi theo quy tắc đã định | Thấy chi phí kiểm tra và báo lỗi |
| Gián đoạn | Dừng giữa chừng, nhận lại cùng yêu cầu | Kiểm tra phục hồi và tránh ghi lặp |
| Phụ thuộc | Phản hồi chậm, tạm không sẵn sàng | Thấy hành vi khi đường đi không thuận lợi |

Không cần thử mọi tổ hợp có thể tưởng tượng. Chọn những tổ hợp đủ để trả lời bất định hiện tại, ghi rõ tổ hợp bị bỏ qua và lý do.

### Giữ phép đo có thể diễn giải

Ghi lại cấu hình tài nguyên, phiên bản hiện thực, cấu hình phụ thuộc và điều kiện chạy. Khi so sánh hai phương án, cố gắng giữ các yếu tố còn lại tương đương. Nếu vừa đổi cơ chế, vừa tăng tài nguyên, kết quả tốt hơn chưa cho biết yếu tố nào tạo ra khác biệt.

Đối với thời gian xử lý, xác định điểm bắt đầu và kết thúc. Ví dụ:

> Bắt đầu khi máy chủ xác nhận nhận đủ tệp; kết thúc khi toàn bộ kết quả đã được lưu và trạng thái hoàn tất có thể được đọc. Khoảng đo bao gồm thời gian chờ hàng đợi, nhưng không bao gồm thời gian tải tệp từ thiết bị lên máy chủ.

Định nghĩa này hữu ích cho phép thử kỹ thuật. Nếu trải nghiệm người dùng còn phụ thuộc nhiều vào tải tệp, cần đánh giá riêng khoảng thời gian đó và không quảng bá số đo trên là toàn bộ thời gian người dùng chờ.

Tránh dùng một lần chạy đẹp nhất làm kết luận. Hãy lưu các lần chạy riêng lẻ, số lần thành công, các ngoại lệ và cách chuẩn bị lại dữ liệu. Nếu có lượt làm nóng, ghi rõ lượt nào bị loại khỏi phép tổng hợp và vì sao. Đừng xóa kết quả xấu chỉ vì chưa giải thích được.

## 6. Xem khả thi theo nhiều chiều

Khả thi kỹ thuật không chỉ là tốc độ. Một phương án nhanh nhưng không thể vận hành hoặc có chi phí vượt trần vẫn có thể không phù hợp với sản phẩm.

| Chiều đánh giá | Bằng chứng hữu ích | Điều không nên kết luận quá sớm |
|---|---|---|
| Tính đúng | Đối chiếu dữ liệu đầu ra với kết quả chuẩn | Mã phản hồi thành công chứng minh dữ liệu đúng |
| Hiệu năng | Số đo với dữ liệu, tải và tài nguyên đã nêu | Đạt ở một mức tải nghĩa là mở rộng tuyến tính |
| Khả năng phục hồi | Kết quả khi gián đoạn và xử lý lại | Chạy ổn khi không có lỗi nghĩa là sẵn sàng vận hành |
| Tích hợp | Đường đi thật, quyền truy cập và hạn mức liên quan | Môi trường mô phỏng đại diện đầy đủ dịch vụ thật |
| Khả năng vận hành | Cách thấy trạng thái, phát hiện lỗi và xử lý công việc bị kẹt | Một bản trình diễn cho biết đầy đủ gánh nặng hỗ trợ |
| Chi phí | Mô hình chi phí có đơn vị và giả định tải | Chi phí một lượt thử bằng chi phí sử dụng thực tế |
| Năng lực triển khai | Những hạng mục còn lại và phụ thuộc đã xác định | Thời gian làm PoC bằng thời gian làm sản phẩm |

Đối với một PoC nhỏ, không nhất thiết phải chứng minh tất cả các chiều ở mức sản xuất. Tuy nhiên, những chiều chưa đánh giá phải xuất hiện trong giới hạn kết luận và công việc còn lại.

### Lập mô hình chi phí có thể kiểm tra

Một mô hình đơn giản có thể bắt đầu từ:

```text
Chi phí tháng ước tính
= Số công việc/tháng × Chi phí biến đổi/công việc
  + Chi phí cố định liên quan
  + Phần dự phòng theo giả định đã nêu
```

Chi phí biến đổi có thể gồm tài nguyên xử lý, lưu trữ tạm, hàng đợi, truyền dữ liệu hoặc phí theo lượt gọi. Cần ghi rõ khoản nào đã nằm trong đơn giá để tránh tính hai lần.

Ngoài con số cơ sở, thử một kịch bản tải hoặc tỷ lệ xử lý lại cao hơn. Mô hình chỉ là ước tính cho đến khi được đối chiếu với mức giá, cấu hình và mẫu sử dụng thực tế phù hợp. Chi phí nhân sự vận hành, hỗ trợ và bảo trì có thể cần được tính riêng cho quyết định đầu tư tổng thể.

## 7. Tổ chức thực hiện mà không biến thành dự án thu nhỏ

Một vòng thực hiện gọn có thể đi theo thứ tự sau:

1. **Chốt quyết định và ngưỡng trước khi viết mã.** Người quản lý sản phẩm xác nhận mức chờ đợi, giới hạn dữ liệu và các đánh đổi có thể chấp nhận; kỹ sư xác nhận cách đo và phạm vi hiện thực.
2. **Giải quyết trở ngại đầu vào.** Kiểm tra quyền dùng môi trường thử, dữ liệu, phụ thuộc và ngân sách đã được phép. Trở ngại chưa giải quyết phải được báo sớm.
3. **Xây đúng phần cần học.** Có thể dùng giao diện đơn giản hoặc thao tác dòng lệnh nếu giao diện không phải bất định. Không xây thêm đăng ký, thanh toán hay báo cáo ngoài câu hỏi thử nghiệm.
4. **Chạy ma trận đã chốt.** Lưu số đo cùng dữ liệu đầu vào, cấu hình và các sai lệch khỏi kế hoạch. Ghi nhận cả lỗi và những lượt không chạy được.
5. **Dừng theo giới hạn.** Hết thời gian thì tổng hợp điều đã biết, chưa biết và đề xuất. Chỉ kéo dài khi có một câu hỏi mới rõ ràng và một quyết định đầu tư bổ sung.
6. **Cùng đọc kết quả.** Kỹ sư giải thích bằng chứng và giới hạn; người quản lý sản phẩm kết nối chúng với phạm vi, ưu tiên và lộ trình.

### Phân vai cần thiết

- **Người quản lý sản phẩm:** giữ câu hỏi gắn với vấn đề người dùng, xác định quyết định cần hỗ trợ và các giới hạn kinh doanh.
- **Kỹ sư phụ trách:** đề xuất phép thử, nêu giả định kỹ thuật, thực hiện và lưu bằng chứng có thể kiểm tra lại.
- **Người kiểm thử hoặc người đối chiếu độc lập khi phù hợp:** giúp phát hiện tình huống thiếu và xác minh đầu ra.
- **Người phụ trách vận hành hoặc phụ thuộc liên quan:** góp ý về cấu hình, điều kiện tích hợp, giám sát và chi phí trong phạm vi cần thiết.

Không dùng spike để đẩy trách nhiệm quyết định sản phẩm sang kỹ sư bằng yêu cầu “chứng minh làm được bằng mọi giá”. Cũng không yêu cầu kỹ sư cam kết ngày giao hàng chỉ dựa trên một bản thử nghiệm còn nhiều phần giả lập.

## 8. Sản phẩm mẫu: hồ sơ quyết định nhập danh mục hàng hóa từ CSV

### 8.1. Bối cảnh và quyết định cần đưa ra

Một sản phẩm quản lý tồn kho cho doanh nghiệp nhỏ đang cân nhắc bổ sung nhập danh mục từ tệp. Vấn đề đã được xác định ở mức giả định cho tình huống này: nhập tay mất nhiều thời gian và dễ sai. Bài học tập trung vào khả thi kỹ thuật, không coi giả định nhu cầu này là kết quả nghiên cứu thực tế.

Đề xuất ban đầu cho phép mỗi tệp tối đa 100.000 dòng và 50 MiB. Một người dùng cần nhận được kết quả nhập cùng danh sách dòng lỗi. Nhóm chưa biết cách xử lý hiện tại có phù hợp với kích thước đó và có giữ đúng dữ liệu khi công việc bị gián đoạn hay không.

Quyết định sau thử nghiệm:

> Có đủ bằng chứng để chọn phương án nhập nền cho bước lập kế hoạch triển khai, hay cần sửa phương án, thu hẹp giới hạn hoặc dừng hướng này?

Nhóm dành tối đa một ngày cho spike so sánh cách đọc tệp, sau đó tối đa hai ngày cho PoC đường đi nhập nền. Đây là ngân sách học tập của ví dụ, không phải định mức áp dụng cho mọi nhóm.

### 8.2. Phạm vi được thống nhất

**Trong phạm vi:**

- Tạo mới danh mục vào không gian làm việc trống.
- Kiểm tra mã hàng bắt buộc và các quy tắc định dạng đã nêu trong dữ liệu thử.
- Chỉ ghi dòng hợp lệ; trả số dòng và lý do cho từng dòng không hợp lệ.
- Một mã hàng hợp lệ duy nhất tương ứng một bản ghi trong kết quả chuẩn.
- Xử lý lại cùng mã yêu cầu phải đưa đến cùng kết quả cuối, không tạo thêm bản ghi.

**Ngoài phạm vi:**

- Cập nhật hoặc hợp nhất với danh mục đã tồn tại.
- Tệp vượt 100.000 dòng hoặc 50 MiB.
- Nhiều công việc cùng ghi vào một không gian làm việc.
- Bảo đảm thứ tự xử lý giữa các công việc.
- Giao diện chỉnh sửa từng dòng, trải nghiệm trên thiết bị di động và triển khai cho người dùng thật.

Việc loại trừ nhiều công việc cùng ghi vào một không gian làm việc là giới hạn quan trọng. Nếu sản phẩm bắt buộc hỗ trợ tình huống đó, phép thử này chưa đủ để quyết định toàn bộ tính năng.

### 8.3. Dữ liệu, môi trường và phép đo

Hai bộ dữ liệu tổng hợp, mỗi bộ có 100.000 dòng và kích thước không vượt 50 MiB:

- **D1:** 100.000 dòng hợp lệ, 100.000 mã hàng khác nhau. Kết quả chuẩn có 100.000 bản ghi và không có dòng lỗi.
- **D2:** 95.000 dòng hợp lệ có mã hàng khác nhau và 5.000 dòng không hợp lệ. Vị trí dòng lỗi và lý do được xác định trước. Kết quả chuẩn có 95.000 bản ghi và đúng 5.000 dòng lỗi.

Mỗi lượt thử bắt đầu với dữ liệu đích trống. Lượt đồng thời dùng năm không gian làm việc độc lập để tránh vô tình kiểm tra một tình huống ghi xung đột đang ngoài phạm vi. Tài nguyên thử được cố định: hai worker, mỗi worker 1 vCPU và giới hạn bộ nhớ 512 MiB; cơ sở dữ liệu thử có 2 vCPU và 4 GiB bộ nhớ. Không tăng tài nguyên giữa chừng rồi gộp chung kết quả.

Ma trận đo thời gian gồm 40 lượt tải:

| Bộ dữ liệu | Một công việc mỗi lượt | Năm công việc đồng thời mỗi lượt |
|---|---:|---:|
| D1 | 10 lượt | 10 lượt |
| D2 | 10 lượt | 10 lượt |

Tổng số công việc là:

```text
2 bộ dữ liệu × (10 lượt × 1 công việc + 10 lượt × 5 công việc)
= 120 công việc
```

Một lượt tải đồng thời chỉ đạt ngưỡng thời gian khi **cả năm công việc** đều hoàn tất trong 120 giây tính từ mốc bắt đầu của từng công việc. Thời gian bao gồm chờ hàng đợi, kiểm tra, ghi dữ liệu và lưu báo cáo; không bao gồm tải tệp từ thiết bị lên máy chủ.

Ngoài 40 lượt tải, nhóm chạy sáu kịch bản phục hồi riêng: ba kịch bản dừng worker tại các mốc xử lý đã chọn và ba kịch bản nhận lại cùng mã yêu cầu. Các kịch bản này không được gộp vào mẫu số 40 khi tính kết quả thời gian.

### 8.4. Ngưỡng được ghi trước

| Hạng mục | Ngưỡng khám phá của tình huống |
|---|---|
| Tính đúng ở tải bình thường | Tất cả 120 công việc khớp kết quả chuẩn về số lượng, mã hàng, giá trị và danh sách dòng lỗi |
| Thời gian | Ít nhất 38/40 lượt tải đạt 120 giây; từng ô trong ma trận đạt ít nhất 9/10 lượt |
| Bộ nhớ | Không worker nào vượt giới hạn 512 MiB hoặc bị dừng vì hết bộ nhớ |
| Phục hồi | Cả 6/6 kịch bản kết thúc đúng, không ghi thêm bản ghi khi xử lý lại cùng yêu cầu |
| Chi phí hạ tầng dự kiến | Không vượt 12 triệu đồng/tháng ở giả định 20.000 công việc/tháng, theo mô hình được ghi rõ |
| Điều kiện loại | Bất kỳ sai lệch dữ liệu hoặc ghi lặp sau phục hồi nào cũng khiến phương án hiện tại chưa đạt |

Ngưỡng 38/40 tương đương 95% **lượt tải trong mẫu thử này**, không phải bằng chứng bảo đảm 95% yêu cầu thực tế sẽ đạt. Bốn mươi lượt tải vẫn là mẫu khám phá nhỏ trong một môi trường cụ thể.

### 8.5. Kết quả giả định và cách đọc

Giả sử nhóm ghi được:

| Điều kiện | Lượt đạt ngưỡng thời gian |
|---|---:|
| D1, một công việc | 10/10 |
| D1, năm công việc đồng thời | 10/10 |
| D2, một công việc | 9/10 |
| D2, năm công việc đồng thời | 9/10 |
| Tổng | 38/40 |

Bộ nhớ đỉnh cao nhất quan sát được ở một worker là 438 MiB, không có worker bị dừng vì hết bộ nhớ. Cả 120 công việc trong ma trận tải có kết quả dữ liệu đúng. Tuy nhiên, chỉ 5/6 kịch bản phục hồi đạt: một lần xử lý lại sau gián đoạn tạo thêm bản ghi đã được ghi trước đó.

Từ đó:

- Bằng chứng thời gian đạt ngưỡng đã đặt trong phạm vi thử.
- Bằng chứng bộ nhớ đạt giới hạn cấu hình đã thử.
- Đường đi thông thường đúng với các bộ dữ liệu thử.
- Cơ chế phục hồi hiện tại **không đạt điều kiện bắt buộc**. Thành công của các phép đo khác không bù được lỗi này.

Không được viết “PoC thành công, chỉ còn sửa vài lỗi nhỏ”. Cách diễn đạt đúng hơn là:

> Phương án nhập nền có tín hiệu tích cực về thời gian và bộ nhớ trong phạm vi thử, nhưng chưa đạt khả thi theo tiêu chí đã chốt vì có lỗi ghi lặp khi phục hồi. Chưa dùng kết quả này để cam kết triển khai hoặc ngày phát hành.

### 8.6. Đọc mô hình chi phí mà không che giấu giả định

Giả sử mô hình học tập dùng đơn giá ước tính **300 đồng/công việc**, đã gồm xử lý, lưu trữ tạm và hàng đợi. Chi phí hạ tầng cố định liên quan là **2 triệu đồng/tháng**. Nhóm cộng dự phòng **25% trên tổng hai khoản này**.

```text
Chi phí biến đổi = 20.000 × 300 = 6.000.000 đồng/tháng
Chi phí trước dự phòng = 6.000.000 + 2.000.000 = 8.000.000 đồng/tháng
Chi phí sau dự phòng = 8.000.000 × 1,25 = 10.000.000 đồng/tháng
```

Mô hình cơ sở thấp hơn trần 12 triệu đồng/tháng. Nhưng nếu tăng lên 40.000 công việc/tháng, giữ nguyên các giả định đơn giá và chi phí cố định:

```text
(40.000 × 300 + 2.000.000) × 1,25
= 17.500.000 đồng/tháng
```

Kịch bản này vượt trần. Hơn nữa, giả định chi phí cố định không đổi có thể không còn đúng khi cần tăng tài nguyên. Đơn giá trên chỉ là số liệu giả định của bài học, không phải báo giá nhà cung cấp. Mô hình chưa bao gồm công sức hỗ trợ người dùng, bảo trì và vận hành của đội ngũ.

Vì vậy, kết luận chi phí phải gắn với mức tải 20.000 công việc và các khoản đã tính. Không suy rộng thành “chi phí của tính năng luôn chấp nhận được”.

### 8.7. Quyết định hợp lý sau vòng thử

Nhóm có thể đề xuất một vòng tiếp theo giới hạn một ngày, tập trung duy nhất vào lỗi phục hồi. Việc cấp thời gian mới là quyết định bổ sung, không tự động nối dài PoC cũ.

Vòng tiếp theo cần:

- Làm rõ nguyên nhân và sửa cơ chế gây ghi lặp.
- Chạy lại sáu kịch bản phục hồi và các kiểm tra tính đúng liên quan.
- Chạy lại ma trận tải trên phiên bản đã sửa nếu thay đổi có thể ảnh hưởng đến thời gian hoặc tài nguyên.
- Báo cáo riêng kết quả trước và sau thay đổi, không trộn để tạo tỷ lệ đẹp hơn.

Nếu vẫn không đạt trong giới hạn mới, nhóm xem lại phương án, chẳng hạn giảm phạm vi xử lý hoặc đánh giá một thành phần nhập liệu khác. Giảm kích thước tệp có thể giúp hiệu năng nhưng không tự giải quyết lỗi ghi lặp; biện pháp thay thế phải xử lý đúng nguyên nhân đang chặn quyết định.

### 8.8. Sản phẩm đầu ra: biên bản quyết định hoàn chỉnh

Biên bản dưới đây được điền từ toàn bộ dữ kiện giả định ở trên, không phải báo cáo chạy thật. Nó là đầu ra của khám phá kỹ thuật: người quản lý sản phẩm có thể dùng để giải thích quyết định mà không cần biến mã PoC thành sản phẩm.

| Trường quyết định | Nội dung chốt của tình huống |
|---|---|
| Câu hỏi | Phương án nhập nền có đủ cơ sở để chuyển sang lập kế hoạch triển khai trong phạm vi đã thử không? |
| Phạm vi bằng chứng | Tối đa 100.000 dòng, 50 MiB; một hoặc năm công việc trên các không gian làm việc độc lập; tài nguyên cố định ở mục 8.3 |
| Tiêu chí đánh giá | Dữ liệu đúng ở 120/120 công việc; thời gian ít nhất 38/40 lượt và mỗi ô ít nhất 9/10; bộ nhớ không quá 512 MiB mỗi worker; phục hồi 6/6; chi phí không quá 12 triệu đồng/tháng ở 20.000 công việc |
| Kết quả quan sát giả định | Dữ liệu tải thường đúng 120/120; thời gian 38/40 và các ô đều đạt; bộ nhớ đỉnh 438 MiB; phục hồi chỉ 5/6 do ghi lặp; chi phí mô hình cơ sở 10 triệu đồng/tháng |
| Kết luận | **Phương án hiện tại chưa đạt**, vì vi phạm điều kiện loại về ghi lặp khi phục hồi; không tuyên bố PoC thành công toàn bộ |
| Hành động đề xuất | Xin xét một vòng thử mới tối đa một ngày chỉ cho lỗi phục hồi; chưa tự cấp ngân sách hoặc tự nối dài vòng cũ |
| Người phụ trách theo vai trò | Kỹ sư đề xuất sửa và bằng chứng kiểm tra lại; người đối chiếu xác minh dữ liệu; PM cùng người có thẩm quyền ngân sách xét vòng thử mới và cập nhật lộ trình |
| Điều kiện xem lại | Có kết quả mới của 6/6 tình huống phục hồi và kiểm tra tính đúng liên quan; đo lại tải nếu sửa đổi ảnh hưởng tài nguyên hoặc thời gian; lưu riêng phiên bản trước và sau sửa |
| Không được suy rộng | Chưa xác nhận ghi đồng thời cùng danh mục, 300.000 dòng, tải mới, chi phí ở mọi quy mô hoặc ngày phát hành; chưa đánh giá đầy đủ các hạng mục vận hành sản xuất |

**Bộ quy tắc đọc kết quả** dùng theo thứ tự từ trên xuống, không lấy trung bình các điều kiện bắt buộc:

| Ưu tiên | Điều kiện | Quyết định tương ứng | Áp dụng cho kết quả hiện tại |
|---|---|---|---|
| 1 | Có sai dữ liệu hoặc ghi lặp đã xác nhận trong phép thử hợp lệ | Phương án hiện tại không đạt; xử lý điều kiện loại trước khi cam kết | Có: lỗi phục hồi chặn quyết định |
| 2 | Chưa có lỗi loại đã xác nhận nhưng còn thiếu dữ liệu, quyền truy cập hoặc phép thử bắt buộc | Chưa đủ bằng chứng; nêu chính xác phần chưa kiểm chứng | Không dùng nhánh này để che lỗi đã quan sát |
| 3 | Đã kiểm tra đủ, tính đúng và phục hồi đạt nhưng thời gian, bộ nhớ hoặc chi phí không đạt | Sửa phương án hoặc thu hẹp giới hạn với tiêu chí mới ghi riêng | Chưa cần xét để thay thế kết luận ở ưu tiên 1 |
| 4 | Tất cả tiêu chí đều đạt trong phạm vi xác định | Có cơ sở lập kế hoạch triển khai phần đã chứng minh, chưa phải cho phép phát hành | Chưa đủ điều kiện |

**Ba lựa chọn thiết kế đáng giữ:**

1. **Tách lượt tải khỏi công việc:** 40 lượt có 120 công việc, nên đo thời gian theo lượt và kiểm tra tính đúng theo công việc. Một công việc chậm làm lượt năm công việc không đạt, tránh che thời gian chờ bằng trung bình.
2. **Tách dữ liệu sai khỏi hiệu năng:** điều kiện loại được xét trước để tốc độ 38/40 không che lỗi ghi lặp. Nhánh ngoại lệ phục hồi làm kết luận chuyển sang chưa đạt dù đường đi bình thường đúng.
3. **Giữ năm không gian làm việc độc lập:** phép thử cô lập cạnh tranh tài nguyên khỏi xung đột dữ liệu. Vì thế hồ sơ công khai loại trừ ghi cùng danh mục; nếu nhu cầu bắt buộc đổi, phải có một câu hỏi và ma trận mới.

## 9. Tổng hợp bằng chứng thành một quyết định sản phẩm

Báo cáo thử nghiệm nên ngắn đủ để đọc được nhưng đủ thông tin để người khác hiểu kết luận được hình thành thế nào.

Một cấu trúc hữu ích:

```text
Quyết định cần hỗ trợ:
Phương án và phiên bản đã thử:
Phạm vi, môi trường, dữ liệu và tải:
Giả thuyết cùng ngưỡng được ghi trước:

Kết quả đo và kết quả đối chiếu tính đúng:
Những lần không đạt hoặc không chạy được:
Các phần mô phỏng, chưa đo hoặc khác với kế hoạch:
Bằng chứng có thể kiểm tra lại:

Kết luận trong phạm vi nào:
Bất định còn lại:
Đề xuất quyết định và lý do:
Người chịu trách nhiệm bước tiếp theo:
Điều kiện cần xem lại kết luận:
```

Trong báo cáo thực tế, bằng chứng có thể là dữ liệu tổng hợp đã được phép lưu, cấu hình, kết quả từng lần chạy, báo cáo đối chiếu và mã thử nghiệm ở vị trí nhóm có quyền truy cập. Không cần đưa thông tin nhạy cảm vào báo cáo chỉ để tăng vẻ chi tiết.

### Bốn kết quả hợp lệ

| Kết quả | Khi nào phù hợp? | Hành động sản phẩm |
|---|---|---|
| Tiếp tục có điều kiện | Đạt tiêu chí trong phạm vi rõ ràng | Lập kế hoạch triển khai phần đã được hỗ trợ bằng bằng chứng |
| Sửa phương án hoặc thu hẹp phạm vi | Có rào cản nhưng có hướng thay đổi đáng thử | Chốt lại giới hạn hoặc cấp một phép thử mới có câu hỏi cụ thể |
| Dừng hướng hiện tại | Rào cản vượt giá trị kỳ vọng hoặc không phù hợp giới hạn bắt buộc | Bỏ phương án, lưu lý do và xem lại cơ hội khác |
| Chưa đủ bằng chứng | Dữ liệu, môi trường, phép đo hoặc phụ thuộc chưa đủ đại diện | Nêu chính xác thiếu gì; chưa diễn giải thành đạt hoặc không thể làm |

“Chưa đủ bằng chứng” khác với “không đạt”. Nếu không chạy được vì thiếu môi trường tích hợp, nhóm chưa kiểm tra giả thuyết kỹ thuật. Nếu đã chạy và tạo dữ liệu sai, đó là bằng chứng không đạt tiêu chí hiện tại.

### Liên kết với ưu tiên và lộ trình

Sau thử nghiệm, cập nhật những gì thực sự thay đổi:

- **Phạm vi:** giới hạn dữ liệu, tải hoặc tình huống được hỗ trợ.
- **Mức tự tin:** phần nào đã có bằng chứng và phần nào vẫn chỉ là giả định.
- **Lựa chọn giải pháp:** tự xây, dùng thành phần sẵn có, thay quy trình hoặc hoãn.
- **Chi phí và công việc còn lại:** hiện thực sản phẩm, kiểm thử, quan sát vận hành, tài liệu và hỗ trợ.
- **Phụ thuộc và điều kiện ra mắt:** những việc bắt buộc phải xong trước khi cho người dùng thật sử dụng.

PoC đạt giúp cải thiện đầu vào cho ước lượng; nó không tự tạo ra một ngày giao hàng đáng tin cậy. Trước khi cam kết, nhóm vẫn cần phân rã phần việc triển khai, xem năng lực thực tế và xử lý các phụ thuộc còn lại.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Thử điều dễ thay vì phần có thể làm phương án thất bại | Giao diện mượt che việc xử lý nền chưa chạy; bản trình diễn không phát hiện được rủi ro quan trọng nhất | Sai: quay video tải tệp với kết quả giả. Đúng: cho dữ liệu đi qua phần ghi và phục hồi thật trong môi trường thử; hỏi nếu phần khó thất bại thì phép thử có phát hiện không |
| Chỉ dùng dữ liệu sạch và tải thấp | Tệp nhỏ không có dòng lỗi chỉ xác nhận đường thuận lợi; bộ nhớ, kiểm tra và báo lỗi ở tải mục tiêu vẫn chưa biết | Sai: một tệp nhỏ chạy qua là đủ. Đúng: chọn dữ liệu theo bất định, bổ sung bộ có dòng lỗi và tải sát giới hạn, ghi kết quả chuẩn cho từng bộ thay vì gọi mẫu là đại diện theo cảm giác |
| Đổi ngưỡng sau khi xem kết quả | Hạ tiêu chí khiến một kết quả trượt trông như đã đạt, làm người đọc mất dấu điều sản phẩm cần | Sai: đổi 120 thành 150 giây để báo đạt ban đầu. Đúng: giữ ngưỡng cũ và kết quả trượt, ghi lý do nhu cầu thay đổi rồi lập tiêu chí mới như một quyết định mới |
| Nhầm chưa đo với không có rủi ro | Không thấy lỗi trong mẫu không chứng minh không có lỗi; không đo chi phí hỗ trợ không có nghĩa khoản đó bằng không | Sai: để ô trống rồi báo mọi chiều đều ổn. Đúng: ghi rõ chưa đánh giá, ảnh hưởng tới kết luận và bằng chứng cần bổ sung; tách chi phí hỗ trợ khỏi mô hình hạ tầng hiện có |
| Suy rộng từ một cấu hình sang mọi quy mô | Tăng dòng, tải hay cho nhiều công việc cùng sửa danh mục có thể làm thay đổi cơ chế; suy tuyến tính tạo cam kết không có cơ sở | Sai: đạt 100.000 dòng nên 300.000 dòng chỉ cần gấp ba thời gian. Đúng: nêu giới hạn đã thử; xem thay đổi nào cần câu hỏi khả thi mới và ma trận riêng |
| Đưa mã PoC thẳng vào sản phẩm vì đã tốn công viết | Chi phí đã bỏ ra không chứng minh mã đủ bảo trì, kiểm thử và vận hành; giữ mã bằng mọi giá có thể bỏ qua bảo đảm trước phát hành | Sai: chạy được trong PoC nên phát hành nguyên trạng. Đúng: đánh giá từng phần có thể tái sử dụng, lập danh sách việc chất lượng còn thiếu và bỏ hiện thực thử khi không phù hợp |
| Kéo dài vô hạn vì gần xong | Không có giới hạn học tập dẫn tới tiếp tục vì đã đầu tư nhiều, dù chưa rõ bằng chứng mới sẽ đổi quyết định nào | Sai: tự gia hạn thêm một tuần. Đúng: dừng khi hết thời gian, báo điều đã biết và trở ngại, chỉ xin vòng mới khi có câu hỏi, ngân sách và quyết định tiếp theo rõ ràng |

## Bài thực hành

Các bài độc lập dưới đây dùng dữ kiện giả định và tăng dần từ đặt câu hỏi hẹp đến tổng hợp quyết định. Chỉ thiết kế trên giấy, không cần truy cập dịch vụ, sử dụng dữ liệu thật hay chạy thử ngoài môi trường được phép.

### Bài 1. Thu hẹp một spike

**Đầu vào:** Sản phẩm muốn nhập CSV tối đa 60 MiB nhưng nhóm mới chỉ thử tệp 1 MiB. Bất định cần giải quyết trước là liệu cách đọc tệp có làm vượt giới hạn bộ nhớ 256 MiB của một worker. Ngân sách học tập là bốn giờ; có hai cách đọc là nạp toàn bộ và đọc tuần tự; chỉ được dùng dữ liệu tổng hợp. Chưa cần kiểm chứng ghi cơ sở dữ liệu hoặc phục hồi.

**Đầu ra:** Chọn spike hay PoC và giải thích; viết một thẻ tối đa tám dòng gồm quyết định, giả thuyết, hai phương án, dữ liệu, phép đo, ngưỡng, ngoài phạm vi và điều kiện dừng. Nêu rõ nếu cách đọc tuần tự đạt thì được và chưa được kết luận điều gì.

### Bài 2. Kiểm tra độ nhạy chi phí

**Đầu vào:** Một PoC khác đã đạt các điều kiện kỹ thuật trong phạm vi thử. Mô hình giả định có 15.000 công việc/tháng, 400 đồng/công việc đã gồm xử lý và hàng đợi, chi phí cố định 1.500.000 đồng/tháng; cộng dự phòng 20% trên tổng hai khoản. Trần hạ tầng là 10.000.000 đồng/tháng. Kịch bản tăng trưởng là 25.000 công việc/tháng, tạm giữ nguyên đơn giá và chi phí cố định; chi phí hỗ trợ chưa tính.

**Đầu ra:** Tính chi phí hai kịch bản cùng phần còn dư hoặc vượt trần; viết hai câu kết luận phạm vi chi phí. Nêu ít nhất hai giả định cần kiểm tra trước khi dùng mô hình để quyết định đầu tư.

### Bài 3. Phụ thuộc bị chặn và bằng chứng mô phỏng

**Đầu vào:** PoC đồng bộ danh mục của một sản phẩm khác qua API nhà cung cấp có 20/20 lượt chạy đúng với bộ giả lập phản hồi tức thì. Nhóm chưa được cấp quyền sandbox của nhà cung cấp. Yêu cầu cần kiểm chứng là giữ đúng mã hàng và giá trị, trả trạng thái lỗi chờ quá hạn cho bên gọi trong tối đa ba giây khi phụ thuộc không phản hồi, và nhận lại cùng mã yêu cầu không tạo thêm bản ghi. Có mười mã hàng tổng hợp, ngân sách vòng thử mới tối đa một ngày; không được dùng tài khoản hoặc dữ liệu sản xuất.

**Đầu ra:** Lập bảng bằng chứng đã có và ba điều chưa được chứng minh về tích hợp thật. Đề xuất một thẻ vòng thử mới có điều kiện bắt đầu, ba tình huống cùng kết quả chuẩn, cách đo, giới hạn nguồn lực và hành động khi vẫn chưa có quyền truy cập. Không coi thêm lượt chạy mô phỏng là bằng chứng tự động đạt tích hợp thật.

### Bài 4. Xử lý một yêu cầu mở rộng sau PoC

**Đầu vào:**

Dùng tình huống nhập CSV trong bài. Sau khi nghe kết quả thời gian 38/40 lượt tải đạt, một bên liên quan đề nghị đưa lên lộ trình bản hỗ trợ **300.000 dòng, 90 MiB và mười công việc đồng thời**. Họ muốn dùng kết quả hiện có để chốt ngày ra mắt. Lỗi ghi lặp trong một kịch bản phục hồi vẫn chưa được khắc phục.

**Đầu ra:** Viết một phản hồi quyết định ngắn, trả lời:

1. Có thể kết luận gì từ bằng chứng hiện tại?
2. Vì sao chưa thể cam kết phạm vi mới?
3. Bất định nào phải xử lý trước, bất định nào cần phép thử bổ sung?
4. Cần yêu cầu gì trước khi dành thêm thời gian cho thử nghiệm?
5. Nếu chỉ có thể mở rộng một trong ba giới hạn, nhóm nên chọn bằng cách nào?

Tự trả lời cả bốn bài trước khi mở đáp án.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Đáp án Bài 1

Chọn **spike**, vì câu hỏi chỉ là bộ nhớ của hai cách đọc, chưa cần một chuỗi xử lý đầu-cuối. Một thẻ phù hợp:

```text
Quyết định: chọn cách đọc có cơ sở để tiếp tục thiết kế luồng nhập.
Giả thuyết: cách đọc tuần tự xử lý tệp 60 MiB mà không vượt 256 MiB.
Phương án: nạp toàn bộ so với đọc tuần tự, giữ nguyên tài nguyên và dữ liệu.
Dữ liệu: tệp tổng hợp 1, 30, 60 MiB, có trường dài và ký tự có dấu.
Đo: bộ nhớ đỉnh toàn bộ tiến trình, tình trạng hoàn tất và nội dung đọc được.
Ngưỡng: không vượt 256 MiB, không bị dừng do bộ nhớ, đọc đúng dữ liệu chuẩn.
Ngoài phạm vi: ghi cơ sở dữ liệu, phục hồi, tải đồng thời và trải nghiệm tải lên.
Dừng: hết bốn giờ hoặc có trở ngại quyền sử dụng; lưu cả kết quả không đạt.
```

Nếu tuần tự đạt, chỉ có bằng chứng về cách đọc ở dữ liệu và tài nguyên này; chưa đủ kết luận tính năng nhập khả thi toàn bộ. Việc kiểm tra nội dung đọc được ngăn phương án giảm bộ nhớ bằng cách bỏ sót dữ liệu mà vẫn bị báo đạt.

### Đáp án Bài 2

- Cơ sở: `(15.000 × 400 + 1.500.000) × 1,20 = 9.000.000` đồng/tháng, còn dư 1.000.000 đồng so với trần.
- Tăng trưởng: `(25.000 × 400 + 1.500.000) × 1,20 = 13.800.000` đồng/tháng, vượt trần 3.800.000 đồng.

Mô hình hạ tầng đạt trần ở 15.000 công việc nhưng không đạt ở 25.000 công việc với các giả định giữ nguyên. Nó chưa chứng minh tổng chi phí sở hữu chấp nhận được vì chưa tính hỗ trợ và bảo trì.

Cần kiểm tra đơn giá có đổi theo tải hoặc tỷ lệ thử lại không, chi phí cố định có tăng khi mở rộng tài nguyên không, và khoản nào đã nằm trong 400 đồng để tránh tính lặp. Hai kết quả được tính riêng, không lấy trung bình hai mức tải để che kịch bản vượt trần.

### Đáp án Bài 3

| Bằng chứng hiện có | Điều chưa chứng minh |
|---|---|
| 20/20 lượt đúng theo quy tắc của bộ giả lập | API thật có trả đủ trường, đúng ý nghĩa và định dạng mã hàng, giá trị không |
| Bộ giả lập phản hồi tức thì | Độ trễ, lỗi và hạn mức thật có cho phép luồng trả trạng thái quá hạn trong ba giây không |
| Kết quả đúng ở các lượt đã chọn | Hành vi nhận lại yêu cầu và phục hồi qua phụ thuộc thật có gây ghi lặp không |

Thẻ vòng mới có thể ghi: chỉ bắt đầu đo tích hợp khi có quyền sandbox và quy tắc sử dụng rõ ràng; dùng mười mã tổng hợp với kết quả chuẩn cố định, lưu cấu hình và phiên bản. Tình huống 1: đồng bộ bình thường phải giữ đủ mười mã và đúng giá trị. Tình huống 2: mô phỏng lỗi tại ranh giới gọi phụ thuộc được phép, bên gọi phải đọc được trạng thái quá hạn trong ba giây tính từ khi gửi yêu cầu; ghi rõ đây là thử lỗi kiểm soát, không đại diện toàn bộ lỗi của nhà cung cấp. Tình huống 3: gửi lại cùng mã yêu cầu sau kết quả không rõ phải không tăng số bản ghi và vẫn khớp kết quả chuẩn.

Giới hạn một ngày, một người thực hiện và một người đối chiếu theo nguồn lực giả định của thẻ, không tự cấp thêm tài nguyên. Lưu thời điểm bắt đầu/kết thúc, nội dung đối chiếu và lỗi từng lượt; không gộp kết quả mô phỏng vào kết quả sandbox. Nếu chưa có quyền thì dừng phần tích hợp, có thể hoàn thiện kiểm tra độc lập trong quyền sẵn có nhưng kết luận vẫn là **chưa đủ bằng chứng về tích hợp thật**, vì 20 lượt trước chưa đi qua phụ thuộc đó.

### Đáp án Bài 4

Một phản hồi tốt cần giữ rõ những điểm sau:

- Kết quả thời gian chỉ đạt trong phạm vi dữ liệu, tải, môi trường và cách đo đã nêu. Lỗi phục hồi khiến phương án hiện tại chưa đạt điều kiện bắt buộc.
- Phạm vi mới thay đổi đồng thời số dòng, kích thước tệp và tải. Không thể suy rộng bằng phép nhân tỷ lệ thời gian từ kết quả cũ.
- Cần ưu tiên giải quyết tính đúng và kiểm tra lại phục hồi. Sau đó mới có cơ sở đánh giá hướng mở rộng, hoặc phải làm rõ vì sao một nhánh đo độc lập có thể tiến hành song song mà không tạo kết luận sai.
- Vòng thử mới cần một câu hỏi cụ thể, ngưỡng, dữ liệu, tài nguyên, giới hạn thời gian và quyết định sau thử. Không mặc định có quyền tăng ngân sách hoặc dùng môi trường thật.
- Chọn giới hạn mở rộng dựa trên tình huống nào mang giá trị người dùng lớn nhất, mức độ cần thiết và chi phí kiểm chứng. Không chọn chỉ vì giới hạn đó dễ tăng nhất về kỹ thuật.

Ví dụ phản hồi:

> Bằng chứng hiện tại hỗ trợ khả năng xử lý trong phạm vi 100.000 dòng, tối đa 50 MiB và năm công việc đồng thời ở môi trường thử. Phương án vẫn chưa đạt vì lỗi ghi lặp khi phục hồi. Chưa có cơ sở chốt phạm vi 300.000 dòng, 90 MiB và mười công việc đồng thời hay ngày ra mắt. Đề nghị chốt nhu cầu mở rộng quan trọng nhất, xử lý điều kiện tính đúng đang chặn, rồi xét một vòng kiểm chứng mới có giới hạn và tiêu chí riêng trước khi cập nhật lộ trình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một spike có thể hoàn thành mà không tạo ra mã có thể phát hành?
2. Khi nào cần PoC thay vì chỉ dùng prototype giao diện để trả lời câu hỏi khả thi?
3. Chỉ số chính, giới hạn bảo vệ và điều kiện loại khác nhau ở điểm nào?
4. Vì sao 38/40 lượt tải đạt không tự tạo ra một cam kết dịch vụ cho người dùng thật?
5. Nếu hết giới hạn thời gian mà chưa kiểm chứng được giả thuyết, đầu ra tối thiểu cần có là gì?
6. Vì sao một PoC đạt vẫn chưa phải là MVP hoặc cơ sở đủ để chốt ngày ra mắt?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Spike nhằm trả lời một câu hỏi có giới hạn.** So sánh tài liệu, phép đo nhỏ và kết luận có bằng chứng có thể đủ để chọn hướng; mã phát hành không phải thước đo kết quả học tập.
2. **Cần PoC khi bất định nằm ở cơ chế kỹ thuật quan trọng.** Chẳng hạn ghi dữ liệu và phục hồi phải được chạy và đối chiếu thật trong phạm vi thử; giao diện dùng kết quả giả chỉ cho thấy luồng tương tác, không chứng minh cơ chế đó.
3. **Chỉ số chính đo kết quả muốn cải thiện; giới hạn bảo vệ chặn đánh đổi; điều kiện loại phủ quyết chấp nhận.** Trong ví dụ, thời gian tốt không bù được bộ nhớ vượt giới hạn hoặc lỗi ghi lặp, nên không cộng thành một điểm thành công trung bình.
4. **Đó là tỷ lệ mô tả mẫu khám phá nhỏ ở một cấu hình.** Đơn vị là lượt tải, không phải mọi yêu cầu tương lai; dữ liệu, tải và phụ thuộc sản xuất có thể khác nên cần đánh giá vận hành riêng trước cam kết dịch vụ.
5. **Báo điều đã đo, chưa đo, trở ngại và quyết định đề xuất.** Nếu chưa chạy được phép thử cần thiết thì kết luận chưa đủ bằng chứng, không phải tự động không khả thi; một vòng mới phải có câu hỏi và đầu tư được xét riêng.
6. **PoC giảm một bất định, còn MVP cung cấp giá trị cho người dùng thật.** Triển khai, bảo trì, kiểm thử, giám sát, hỗ trợ và phụ thuộc vẫn có thể còn thiếu; phải đánh giá phần việc đó trước khi ước lượng ngày giao hàng.

</details>

## Checklist nghiệm thu

- [ ] Ghi được quyết định sản phẩm mà kết quả sẽ thay đổi và bất định kỹ thuật đang chặn quyết định đó.
- [ ] Chọn spike hoặc PoC theo câu hỏi; ghi rõ phần khó phải chạy thật, phần mô phỏng và phần ngoài phạm vi.
- [ ] Chốt trước giả thuyết, chỉ số chính, giới hạn bảo vệ, điều kiện loại và hành động tương ứng khi đạt hoặc không đạt.
- [ ] Xác nhận quyền dùng dữ liệu, môi trường và phụ thuộc; dùng dữ liệu tổng hợp hoặc dữ liệu được phép thay vì tự sao chép dữ liệu nhạy cảm.
- [ ] Lưu phiên bản hiện thực, cấu hình tài nguyên, dữ liệu và kết quả chuẩn để người khác đối chiếu được.
- [ ] Ma trận có tải mục tiêu, dữ liệu lỗi và nhánh gián đoạn hoặc xử lý lại phù hợp với rủi ro đã chọn.
- [ ] Định nghĩa mốc đo thời gian và đơn vị tổng hợp; tách lượt tải, công việc, kiểm tra phục hồi và các lượt bị loại có lý do.
- [ ] Giữ cả lượt thất bại và kết quả sau sửa; xác minh dữ liệu sau phục hồi, không dùng tỷ lệ thời gian để che lỗi tính đúng.
- [ ] Mô hình chi phí có đơn vị, khoản đã gồm, khoản chưa gồm, mức tải cơ sở và kịch bản tăng tải; đối chiếu riêng từng kịch bản với trần.
- [ ] Kết luận nêu phạm vi, bất định còn lại, người phụ trách và điều kiện xem lại; dừng đúng giới hạn, không tự chuyển PoC thành cam kết phát hành.

## 10. Kết luận

Spike và PoC có ích khi chúng biến một giả định kỹ thuật quan trọng thành bằng chứng đủ rõ để hành động. Đặt câu hỏi hẹp, công khai điều kiện thử, kiểm tra tính đúng cùng các giới hạn vận hành và dừng theo ngân sách học tập đã chốt.

Kết luận tốt không chỉ nói “làm được” hay “không làm được”. Nó nói **phương án nào, trong điều kiện nào, đã được chứng minh tới đâu, còn thiếu gì và điều đó thay đổi quyết định sản phẩm ra sao**. Đó là cách đánh giá khả thi phục vụ việc ưu tiên và phát triển sản phẩm, thay vì trở thành một vòng xây dựng không có điểm dừng.

## Tài liệu tham khảo

1. [Scrum.org — Product Backlog Refinement explained (2/3), mục Spikes](https://www.scrum.org/resources/blog/product-backlog-refinement-explained-23)
   Tra cứu mục tiêu, đầu ra và giới hạn thời gian của spike; đây là bài thực hành của tác giả trên Scrum.org, không phải quy định bắt buộc của Scrum Guide.
2. [AWS Prescriptive Guidance — Stage 2: Proof of concept](https://docs.aws.amazon.com/prescriptive-guidance/latest/opensearch-service-migration/stage-2-poc.html)
   Tra cứu tiêu chí bắt đầu/kết thúc, kiểm chứng chức năng, tải và lỗi phục hồi trong một PoC; ví dụ gốc thuộc bối cảnh chuyển đổi sang OpenSearch.
3. [Microsoft Learn — Launch an application modernization proof of concept](https://learn.microsoft.com/en-us/azure/app-modernization-guidance/launch/build-a-proof-of-concept)
   Tra cứu vai trò của PoC trong kiểm chứng khả thi, phát hiện rủi ro sớm và điều chỉnh kế hoạch; không suy rằng kết quả PoC tự cho phép phát hành.
