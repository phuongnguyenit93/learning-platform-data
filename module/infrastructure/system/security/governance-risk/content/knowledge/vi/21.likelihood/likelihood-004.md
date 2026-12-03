# Năng lực tác nhân

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích năng lực tác nhân (threat actor capability) và vai trò của yếu tố này khi ước lượng khả năng xảy ra rủi ro.
- Phân biệt năng lực với động cơ, ý định, cơ hội, mức độ phơi lộ và điểm yếu của hệ thống.
- Xác định các khía cạnh năng lực có liên quan đến một kịch bản an toàn thông tin cụ thể.
- Thu thập và đánh giá bằng chứng về kỹ năng, công cụ, nguồn lực, quyền truy cập và khả năng duy trì hoạt động của tác nhân.
- Xếp hạng năng lực theo tiêu chí định tính, nêu rõ giả định và mức độ tin cậy.
- Kết hợp đánh giá năng lực với các yếu tố khác để đưa ra nhận định hợp lý về khả năng xảy ra.

## 1. Năng lực tác nhân là gì?

Trong đánh giá rủi ro an toàn thông tin, **năng lực tác nhân (threat actor capability)** là khả năng của một tác nhân thực hiện hành động hoặc tạo ra sự kiện đe dọa trong một bối cảnh cụ thể. Năng lực có thể đến từ kiến thức, kỹ năng, kinh nghiệm, công cụ, hạ tầng, ngân sách, quyền truy cập, nhân lực và khả năng phối hợp.

Tác nhân có thể là cá nhân, nhóm, tổ chức hoặc một người bên trong tổ chức. Tùy kịch bản, tác nhân có thể cố ý gây hại, tìm kiếm lợi ích, thử nghiệm, phá hoại hoặc thực hiện hành động sai sót. Khi phân tích năng lực của tác nhân có chủ đích, cần xem xét họ có đủ phương tiện và kỹ năng để thực hiện phương thức liên quan hay không. Với tác nhân vô ý, năng lực có thể liên quan đến kỹ năng chuyên môn, khả năng tuân thủ quy trình và điều kiện làm việc.

Ví dụ:

- Người gửi thư rác hàng loạt có thể sử dụng bộ công cụ có sẵn nhưng không đủ kỹ năng để xâm nhập một hệ thống được bảo vệ tốt.
- Nhóm tội phạm mạng có thể có kỹ năng triển khai mã độc tống tiền, hạ tầng điều khiển và khả năng thương lượng tiền chuộc.
- Nhân viên có quyền quản trị hợp lệ có thể không có kỹ năng khai thác lỗ hổng, nhưng quyền truy cập sẵn có cho phép họ tải xuống lượng lớn dữ liệu.
- Nhà thầu vận hành có chuyên môn cao và quyền truy cập môi trường sản xuất có thể vô tình tạo ra thay đổi cấu hình gây gián đoạn.

Năng lực luôn cần được xem xét **trong mối quan hệ với kịch bản và mục tiêu cụ thể**. Một tác nhân có năng lực cao trong việc lừa đảo qua email chưa chắc có năng lực khai thác một lỗ hổng phức tạp trong hệ thống công nghiệp. Không nên gắn một nhãn năng lực chung cho mọi hoạt động của một cá nhân hoặc nhóm.

## 2. Năng lực khác gì động cơ, ý định và cơ hội?

Các yếu tố này liên quan với nhau nhưng trả lời những câu hỏi khác nhau:

| Yếu tố | Câu hỏi | Ví dụ |
|---|---|---|
| Năng lực (capability) | Tác nhân có thể làm được gì và có phương tiện nào? | Có kỹ năng khai thác ứng dụng, công cụ phù hợp và khả năng duy trì truy cập. |
| Động cơ (motive) | Tác nhân có lý do hoặc lợi ích gì khi hành động? | Lợi ích tài chính, cạnh tranh, trả thù hoặc mục tiêu chính trị. |
| Ý định (intent) | Tác nhân có dự định thực hiện hành động trong bối cảnh này không? | Đã chọn tổ chức làm mục tiêu và chuẩn bị chiến dịch. |
| Cơ hội (opportunity) | Tác nhân có điều kiện tiếp cận hoặc thời điểm thuận lợi không? | Dịch vụ công khai trên Internet, tài khoản bị lộ hoặc kiểm soát giám sát yếu. |
| Điểm yếu (vulnerability) | Điều kiện nào có thể bị khai thác hoặc làm hậu quả nặng hơn? | Phần mềm chưa vá, xác thực yếu hoặc phân quyền quá rộng. |

Một tác nhân có thể có năng lực cao nhưng không có động cơ hoặc ý định nhắm vào tổ chức. Ngược lại, một người có động cơ mạnh nhưng thiếu kỹ năng và quyền truy cập có thể khó thực hiện kịch bản phức tạp. Cơ hội và điểm yếu của hệ thống cũng ảnh hưởng đến khả năng một nỗ lực thành công.

Vì vậy, **không thể dùng năng lực tác nhân như một đại diện duy nhất cho khả năng xảy ra**. Khả năng xảy ra là nhận định về việc toàn bộ kịch bản có thể xảy ra trong phạm vi và khoảng thời gian đánh giá. Năng lực là một yếu tố đầu vào, đặc biệt hữu ích khi kịch bản phụ thuộc vào hành động của một tác nhân.

## 3. Những thành phần tạo nên năng lực tác nhân

Tùy loại kịch bản, nhóm đánh giá có thể xem xét một hoặc nhiều thành phần sau.

### Kiến thức và kỹ năng

Đây là hiểu biết và khả năng thực hiện các bước cần thiết để tạo ra sự kiện. Có thể xem xét:

- Kiến thức về hệ điều hành, mạng, ứng dụng, giao thức hoặc môi trường nghiệp vụ.
- Kỹ năng phát triển, sửa đổi hoặc triển khai mã độc và công cụ khai thác.
- Khả năng tìm kiếm, phân tích và sử dụng thông tin về mục tiêu.
- Kỹ năng lừa đảo, thao túng tâm lý hoặc khai thác quy trình con người.
- Khả năng duy trì hoạt động, khắc phục trở ngại và thay đổi phương thức khi bị phát hiện.

Không nên suy luận kỹ năng chỉ từ tên gọi như “tin tặc chuyên nghiệp”. Hãy tìm bằng chứng về hành vi, kỹ thuật hoặc kết quả hoạt động liên quan đến kịch bản.

### Công cụ và hạ tầng

Năng lực có thể được tăng cường bởi phần mềm, thiết bị và hạ tầng mà tác nhân sử dụng, ví dụ công cụ quét, bộ khai thác, mã độc, máy chủ điều khiển, dịch vụ ẩn danh, tài khoản bị đánh cắp hoặc nền tảng tự động hóa.

Một số công cụ phổ biến có thể được sử dụng bởi cả người có kỹ năng thấp và nhóm có kỹ năng cao. Việc thấy một công cụ quen thuộc không đủ để kết luận tác nhân có năng lực cao. Cần xem xét cách công cụ được cấu hình, tùy biến, kết hợp và vận hành.

### Nguồn lực và khả năng phối hợp

Nguồn lực gồm thời gian, kinh phí, nhân lực, thiết bị, quyền tiếp cận và khả năng thuê dịch vụ. Nhóm có nhiều thành viên có thể phân công trinh sát, phát triển công cụ, xâm nhập, duy trì truy cập và xử lý dữ liệu. Tuy nhiên, quy mô lớn không tự động chứng minh năng lực cao trong một kỹ thuật cụ thể.

### Quyền truy cập và vị trí ban đầu

Quyền truy cập hợp lệ có thể làm giảm đáng kể yêu cầu kỹ thuật của một kịch bản. Nhân viên có quyền đọc dữ liệu có thể sao chép dữ liệu bằng chức năng sẵn có; nhà thầu có quyền thay đổi cấu hình có thể gây gián đoạn mà không cần khai thác lỗ hổng.

Khi đánh giá, cần phân biệt năng lực chung của tác nhân với lợi thế do vị trí, tài khoản hoặc quyền truy cập mà họ đang có. Quyền truy cập là điều kiện của kịch bản; không nên gộp mọi điều kiện vào một nhận định mơ hồ về năng lực.

### Khả năng thích nghi và duy trì hoạt động

Một tác nhân có thể thay đổi công cụ, hạ tầng hoặc cách tiếp cận khi biện pháp phòng vệ thay đổi. Khả năng duy trì hoạt động, tránh bị phát hiện, phục hồi sau khi mất quyền truy cập và phối hợp nhiều giai đoạn có thể làm tăng khả năng thành công của kịch bản.

Những đặc điểm này thường cần bằng chứng từ nhiều hoạt động theo thời gian. Một lần thử thất bại không đủ để kết luận tác nhân không có khả năng thích nghi; một lần vượt qua kiểm soát cũng chưa đủ để khẳng định họ có năng lực cao trên diện rộng.

## 4. Nhóm tác nhân và cách nhìn về năng lực

Các nhóm dưới đây là ví dụ để hỗ trợ phân tích, không phải thang phân loại cố định. Năng lực thực tế có thể khác nhau đáng kể giữa các cá nhân trong cùng một nhóm.

| Nhóm tác nhân | Đặc điểm có thể gặp | Điều cần xác minh |
|---|---|---|
| Người cơ hội hoặc ít kỹ năng | Dùng công cụ có sẵn, mật khẩu rò rỉ hoặc hướng dẫn công khai. | Kịch bản có thể thực hiện bằng công cụ đơn giản không; hệ thống có phơi lộ trực tiếp không? |
| Tội phạm mạng có tổ chức | Có thể có chuyên môn, hạ tầng, phân công vai trò và mục tiêu lợi ích tài chính. | Kỹ thuật đã quan sát, mức độ chuẩn bị, nguồn lực và khả năng duy trì chiến dịch. |
| Người bên trong | Có kiến thức về quy trình và quyền truy cập hợp lệ; có thể hành động cố ý hoặc vô ý. | Phạm vi quyền, hiểu biết nghiệp vụ, cơ chế giám sát và khả năng tiếp cận dữ liệu. |
| Đối thủ cạnh tranh hoặc bên có mục tiêu cụ thể | Có thể tập trung thu thập thông tin hoặc gây ảnh hưởng đến một mục tiêu xác định. | Mức độ hiểu biết về tổ chức, khả năng tiếp cận, nguồn lực và bằng chứng về hoạt động nhắm mục tiêu. |
| Nhóm có nguồn lực lớn | Có thể đầu tư dài hạn, sử dụng kỹ thuật chuyên biệt và phối hợp nhiều nguồn lực. | Bằng chứng về kỹ thuật, thời gian hoạt động, hạ tầng và mức độ liên quan đến tổ chức đang đánh giá. |

Không nên mặc định một nhóm tác nhân có nguồn lực lớn sẽ nhắm đến mọi tổ chức. Việc đánh giá cần xét mục tiêu, bối cảnh, ngành, tài sản và bằng chứng về mức độ quan tâm của tác nhân đối với phạm vi đang xem xét.

## 5. Đánh giá năng lực theo kịch bản

Năng lực cần được đánh giá đối với một kịch bản cụ thể, không phải đánh giá danh tiếng chung của tác nhân. Có thể thực hiện theo quy trình sau:

### Bước 1: Mô tả kịch bản và hành động cần thực hiện

Viết rõ tác nhân cần làm gì, nhắm đến tài sản nào, bắt đầu từ vị trí nào và cần đạt kết quả gì. Ví dụ: “Tác nhân sử dụng thông tin đăng nhập bị đánh cắp để truy cập cổng quản trị, tải xuống dữ liệu khách hàng và duy trì quyền truy cập sau lần đăng nhập đầu tiên”.

Kịch bản cụ thể giúp xác định năng lực cần xem xét. Nếu chỉ ghi “tấn công mạng”, nhóm không thể biết cần đánh giá kỹ năng lừa đảo, khai thác ứng dụng, truy cập vật lý hay quyền của người bên trong.

### Bước 2: Xác định yêu cầu về năng lực

Liệt kê những kiến thức, kỹ năng, công cụ, nguồn lực và quyền truy cập cần thiết để thực hiện từng giai đoạn. Một kịch bản có thể cần nhiều năng lực khác nhau: lấy thông tin đăng nhập, vượt qua xác thực, di chuyển trong mạng, tìm dữ liệu và đưa dữ liệu ra ngoài.

### Bước 3: Thu thập bằng chứng liên quan

Ưu tiên bằng chứng có liên quan trực tiếp đến kịch bản và phạm vi đánh giá, chẳng hạn:

- Nhật ký và cảnh báo về hành vi đã quan sát trong môi trường của tổ chức.
- Báo cáo điều tra sự cố hoặc kết quả phân tích kỹ thuật.
- Thông tin tình báo về kỹ thuật, chiến thuật và quy trình (TTP) của tác nhân.
- Bằng chứng về công cụ, mã độc, hạ tầng hoặc phương thức đã được sử dụng.
- Kết quả kiểm thử, diễn tập hoặc đánh giá khả năng phòng vệ.
- Thông tin về quyền truy cập, tài khoản, vai trò và sự phụ thuộc liên quan.

Thông tin từ nguồn bên ngoài cần được xem xét về độ tin cậy, thời điểm, phạm vi và khả năng áp dụng cho tổ chức. Báo cáo về một nhóm ở quốc gia hoặc ngành khác có thể hữu ích để tham khảo, nhưng không tự chứng minh nhóm đó đang nhắm vào tổ chức.

### Bước 4: So sánh bằng chứng với tiêu chí

Đối chiếu bằng chứng với yêu cầu năng lực đã xác định. Nếu tác nhân cần kỹ năng khai thác chuyên sâu nhưng chỉ có bằng chứng về việc dùng công cụ tự động, chưa đủ cơ sở xếp năng lực ở mức cao cho kịch bản đó. Nếu người bên trong có quyền truy cập sẵn và có thể hoàn thành hành động bằng chức năng hợp lệ, không nên đánh giá thấp năng lực chỉ vì hành động không đòi hỏi kỹ thuật phức tạp.

### Bước 5: Ghi nhận mức và độ tin cậy

Ghi mức năng lực, bằng chứng, giả định, khoảng trống thông tin và mức độ tin cậy. Nếu có nhiều loại tác nhân hoặc nhiều con đường thực hiện, hãy đánh giá từng kịch bản hoặc con đường riêng trước khi tổng hợp.

## 6. Thang định tính tham khảo cho năng lực tác nhân

Tổ chức có thể sử dụng thang năm mức sau để chuẩn hóa trao đổi. Đây là thang minh họa; cần điều chỉnh theo loại tài sản, ngành và kịch bản.

| Mức | Nhãn | Mô tả năng lực trong kịch bản |
|---:|---|---|
| 1 | Rất hạn chế | Chỉ có thể thực hiện hành động đơn giản bằng phương tiện phổ biến; thiếu kỹ năng hoặc quyền truy cập cần thiết cho phần lớn các bước của kịch bản. |
| 2 | Hạn chế | Có thể sử dụng công cụ hoặc hướng dẫn có sẵn; cần điều kiện thuận lợi và khó xử lý khi gặp kiểm soát hoặc trở ngại. |
| 3 | Trung bình | Có kỹ năng và công cụ phù hợp cho các bước chính; có thể điều chỉnh một số thao tác nhưng còn hạn chế khi đối mặt với phòng vệ hoặc môi trường phức tạp. |
| 4 | Cao | Có chuyên môn, nguồn lực hoặc quyền truy cập đáng kể; có khả năng phối hợp nhiều bước, điều chỉnh phương thức và vượt qua một số biện pháp phòng vệ. |
| 5 | Rất cao | Có chuyên môn sâu, nguồn lực dồi dào hoặc lợi thế truy cập đặc biệt; có khả năng thực hiện chiến dịch phức tạp, duy trì hoạt động và thích nghi trước nhiều lớp phòng vệ. |

Khi sử dụng thang này, cần lưu ý:

- Mức 5 không có nghĩa tác nhân có thể vượt qua mọi biện pháp bảo vệ.
- Mức 1 không có nghĩa kịch bản không thể xảy ra; hành động đơn giản vẫn có thể thành công nếu cơ hội thuận lợi hoặc hệ thống phơi lộ.
- Quyền truy cập hợp lệ có thể tạo ra năng lực thực hiện hành động mà không cần kỹ thuật cao.
- Mức năng lực cần gắn với hành động và tài sản cụ thể, không gắn cố định với tên nhóm tác nhân.
- Nếu thiếu thông tin, ghi “chưa đủ dữ liệu” hoặc mức ước lượng kèm độ tin cậy thấp; không tự động gán mức trung bình.

## 7. Năng lực tác nhân ảnh hưởng đến khả năng xảy ra như thế nào?

Khả năng xảy ra là nhận định về khả năng kịch bản xuất hiện trong một khoảng thời gian và bối cảnh đã xác định. Năng lực tác nhân có thể làm thay đổi khả năng thực hiện một số bước, nhưng kết quả còn phụ thuộc vào động cơ, ý định, cơ hội, mức phơi lộ, điểm yếu, kiểm soát và điều kiện môi trường.

```mermaid
flowchart TD
    A[Kịch bản rủi ro cụ thể] --> B[Đánh giá tác nhân]
    B --> C[Năng lực: kỹ năng, công cụ, nguồn lực, quyền truy cập]
    B --> D[Động cơ và ý định]
    A --> E[Cơ hội và mức phơi lộ]
    A --> F[Điểm yếu và kiểm soát hiện có]
    C --> G[Nhận định khả năng xảy ra]
    D --> G
    E --> G
    F --> G
    G --> H[Đối chiếu tiêu chí likelihood và ghi độ tin cậy]
```

Ví dụ, một nhóm có năng lực khai thác ứng dụng ở mức cao có thể không tạo ra khả năng xảy ra cao đối với một tổ chức nếu không có bằng chứng về ý định nhắm mục tiêu và ứng dụng không phơi lộ. Ngược lại, một tác nhân có kỹ năng thấp vẫn có thể gây ra sự cố nếu dịch vụ công khai có cấu hình sai nghiêm trọng và công cụ khai thác tự động phổ biến.

Trong thực tế, nhóm đánh giá không nhất thiết phải tính một công thức số học từ năng lực, động cơ và cơ hội. Nếu phương pháp nội bộ có mô hình điểm, cần định nghĩa trọng số, cách xử lý dữ liệu thiếu và kiểm tra tính nhất quán. Không nên cộng điểm tùy ý rồi coi kết quả là xác suất thực tế.

Năng lực cũng có thể ảnh hưởng đến mức độ thành công sau khi tác nhân bắt đầu hành động. Khi ước lượng likelihood, cần xác định sự kiện đang đánh giá là “có nỗ lực tấn công”, “xâm nhập thành công” hay “dữ liệu bị lấy cắp”. Đây là các sự kiện khác nhau và có thể có mức khả năng khác nhau.

## 8. Ví dụ thực hành: tác nhân triển khai mã độc tống tiền

Một doanh nghiệp vận hành hệ thống quản lý đơn hàng. Máy chủ có một số bản vá chậm triển khai; phần mềm bảo vệ điểm cuối đang hoạt động nhưng chưa bao phủ một số máy chủ cũ. Bản sao lưu hằng ngày vẫn kết nối với mạng nội bộ. Nhóm đánh giá nhận được thông tin về các chiến dịch mã độc tống tiền đang nhắm vào doanh nghiệp cùng ngành.

### Mô tả kịch bản

> Tác nhân tội phạm mạng có thể sử dụng thông tin đăng nhập bị đánh cắp hoặc khai thác máy chủ chưa được cập nhật để xâm nhập mạng nội bộ, triển khai mã độc tống tiền và mã hóa dữ liệu đơn hàng cùng bản sao lưu đang kết nối, gây gián đoạn hoạt động bán hàng.

### Đánh giá năng lực

Nhóm đánh giá xem xét các yêu cầu của kịch bản:

- Tìm kiếm máy chủ và dịch vụ có thể tiếp cận.
- Sử dụng thông tin đăng nhập hoặc khai thác điểm yếu để xâm nhập.
- Di chuyển đến máy chủ chứa dữ liệu và thiết bị sao lưu.
- Triển khai mã độc trên nhiều hệ thống.
- Làm gián đoạn khả năng khôi phục hoặc duy trì quyền truy cập đủ lâu để gây tác động.

Thông tin về chiến dịch trong ngành cho thấy có công cụ và phương thức được sử dụng phổ biến. Tuy nhiên, nhóm cần kiểm tra mức độ liên quan của chiến dịch, kỹ thuật đã quan sát và khả năng tác nhân tiếp cận hệ thống của doanh nghiệp. Nếu bằng chứng cho thấy tác nhân có công cụ phù hợp và khả năng phối hợp nhiều bước, có thể xếp năng lực ở mức 4 — Cao cho kịch bản này. Mức xếp hạng phải kèm nguồn thông tin và độ tin cậy.

### Kết hợp với các yếu tố khác

Năng lực mức cao chưa tự động khiến likelihood ở mức cao nhất. Nhóm cần xem xét thêm:

- **Động cơ và ý định:** có chiến dịch nhắm vào ngành, đối tác hoặc tổ chức tương tự hay có dấu hiệu nhắm mục tiêu trực tiếp không?
- **Cơ hội:** máy chủ có thể truy cập từ Internet không; tài khoản bị lộ hoặc điểm xâm nhập ban đầu có tồn tại không?
- **Điểm yếu:** bản vá chậm, máy chủ chưa được bảo vệ đầy đủ và bản sao lưu kết nối mạng có tạo điều kiện cho kịch bản không?
- **Kiểm soát:** phân đoạn mạng, giám sát, hạn chế quyền và khả năng khôi phục có thể ngăn hoặc giảm thành công đến mức nào?

Giả sử nhóm đánh giá có bằng chứng về hoạt động nhắm vào ngành, máy chủ phơi lộ và một số kiểm soát chưa bao phủ đầy đủ. Theo thang likelihood nội bộ, nhóm có thể xếp kịch bản ở mức 4 — Nhiều khả năng trong một năm. Đây là nhận định minh họa dựa trên giả định; tổ chức cần dùng dữ liệu và tiêu chí thực tế để xác nhận.

### Ghi nhận kết quả

| Trường | Nội dung minh họa |
|---|---|
| Kịch bản | Mã độc tống tiền xâm nhập và mã hóa dữ liệu đơn hàng cùng bản sao lưu. |
| Năng lực tác nhân | Mức 4 — Cao đối với việc triển khai chiến dịch nhiều bước. |
| Căn cứ năng lực | Thông tin về công cụ và kỹ thuật đã quan sát trong chiến dịch cùng ngành; cần xác minh mức liên quan với môi trường của tổ chức. |
| Động cơ/ý định | Có chiến dịch nhắm vào doanh nghiệp cùng ngành; chưa có bằng chứng trực tiếp về mục tiêu cụ thể. |
| Cơ hội/điểm yếu | Máy chủ có bản vá chậm; một số máy chủ chưa được bảo vệ đầy đủ; bản sao lưu kết nối mạng. |
| Kiểm soát liên quan | Phần mềm bảo vệ điểm cuối, sao lưu hằng ngày; phạm vi bao phủ và khả năng khôi phục cần kiểm chứng. |
| Likelihood minh họa | Mức 4 — Nhiều khả năng trong một năm, theo tiêu chí giả định. |
| Độ tin cậy | Trung bình; còn thiếu bằng chứng trực tiếp về ý định nhắm mục tiêu. |

## 9. Bằng chứng và mức độ tin cậy

Đánh giá năng lực thường có độ không chắc chắn vì tổ chức không quan sát được toàn bộ hoạt động của tác nhân. Bằng chứng có thể gián tiếp, cũ hoặc chỉ phản ánh một phần chiến dịch.

Khi xem xét bằng chứng, hãy hỏi:

- Thông tin đến từ nguồn nào và nguồn đó có đáng tin cậy không?
- Thông tin có mới và liên quan đến kịch bản đang đánh giá không?
- Bằng chứng mô tả hành vi đã quan sát, năng lực suy luận hay chỉ là nhận định chung?
- Có nguồn độc lập nào xác nhận không?
- Tác nhân đã thực hiện hành động tương tự trong môi trường có đặc điểm tương đương chưa?
- Có dữ liệu trái chiều hoặc khoảng trống nào cần ghi nhận không?

Có thể sử dụng ba mức tin cậy tham khảo:

| Mức tin cậy | Ý nghĩa |
|---|---|
| Cao | Có nhiều bằng chứng trực tiếp, mới và phù hợp; các nguồn quan trọng nhất quán. |
| Trung bình | Có một số bằng chứng phù hợp nhưng còn giả định hoặc thiếu xác nhận độc lập. |
| Thấp | Thông tin chủ yếu gián tiếp, cũ, không đầy đủ hoặc chưa rõ mức liên quan đến kịch bản. |

Độ tin cậy không phải là mức năng lực. Một tác nhân có thể được ước lượng có năng lực cao nhưng độ tin cậy của nhận định chỉ ở mức thấp do thiếu bằng chứng. Hai thông tin này cần được ghi riêng.

## 10. Lỗi thường gặp khi đánh giá năng lực tác nhân

- **Đánh giá theo danh tiếng:** gán năng lực cao chỉ vì tác nhân nổi tiếng hoặc từng thực hiện một chiến dịch lớn. Cần kiểm tra kỹ thuật và hành động liên quan đến kịch bản.
- **Đồng nhất năng lực với ý định:** tác nhân có kỹ năng không có nghĩa họ đang muốn hoặc sẽ nhắm vào tổ chức.
- **Bỏ qua quyền truy cập:** người bên trong có thể thực hiện hành động nguy hiểm bằng quyền hợp lệ dù không có kỹ năng khai thác chuyên sâu.
- **Đánh giá thấp công cụ phổ biến:** kỹ năng thấp vẫn có thể gây sự cố khi công cụ tự động khai thác điểm yếu dễ tiếp cận.
- **Đánh giá năng lực chung thay vì theo kịch bản:** năng lực trong lừa đảo, khai thác ứng dụng và phá hoại vật lý là các khả năng khác nhau.
- **Dùng thông tin cũ:** kỹ năng, công cụ, hạ tầng và cách thức hoạt động của tác nhân có thể thay đổi.
- **Bỏ qua độ tin cậy:** trình bày suy đoán như sự thật đã xác minh làm người ra quyết định hiểu sai mức chắc chắn.
- **Coi điểm năng lực là điểm likelihood:** năng lực chỉ là một yếu tố; cần kết hợp cơ hội, động cơ, điểm yếu và kiểm soát.

## 11. Bài tập áp dụng

Một tổ chức cung cấp dịch vụ thanh toán trực tuyến. Nhóm bảo mật phát hiện một số tài khoản hỗ trợ khách hàng có quyền tra cứu nhiều hồ sơ giao dịch. Nhân viên hỗ trợ sử dụng xác thực một yếu tố. Gần đây, ngành tài chính ghi nhận các chiến dịch lừa đảo nhằm chiếm tài khoản nhân viên để lấy dữ liệu khách hàng. Chưa có bằng chứng cho thấy tổ chức đang bị nhắm mục tiêu trực tiếp.

**Yêu cầu:**

1. Viết một kịch bản rủi ro rõ ràng, nêu tài sản, tác nhân, hành động và hậu quả.
2. Xác định năng lực cần có để thực hiện kịch bản: kỹ năng lừa đảo, công cụ, nguồn lực, quyền truy cập hoặc khả năng duy trì hoạt động.
3. Đề xuất thang năm mức năng lực và xếp hạng tác nhân trong kịch bản.
4. Phân biệt bằng chứng về năng lực với bằng chứng về động cơ, ý định và cơ hội.
5. Xác định thông tin cần thu thập để tăng độ tin cậy của đánh giá.
6. Kết hợp các yếu tố để đưa ra mức likelihood trong một khoảng thời gian xác định; giải thích giới hạn của kết luận.

**Gợi ý phân tích:**

- Tác nhân có thể sử dụng kỹ thuật lừa đảo và thông tin đăng nhập bị đánh cắp; quyền tra cứu rộng làm tăng hậu quả nếu tài khoản bị chiếm quyền.
- Năng lực của tác nhân cần được xem xét theo phương thức chiếm tài khoản và sử dụng quyền hỗ trợ, không chỉ theo kỹ thuật xâm nhập hệ thống.
- Chiến dịch trong ngành là dấu hiệu về hoạt động và phương thức, nhưng chưa chứng minh ý định nhắm mục tiêu trực tiếp vào tổ chức.
- Bằng chứng cần xem xét gồm trạng thái xác thực, nhật ký đăng nhập, phạm vi quyền, cảnh báo lừa đảo, báo cáo tình báo và kết quả diễn tập nhận thức.
- Nhóm cần ghi rõ khoảng thời gian, giả định, mức độ tin cậy và những điều kiện có thể làm thay đổi xếp hạng likelihood.

## Ghi nhớ

- Năng lực tác nhân là khả năng thực hiện hành động trong một kịch bản cụ thể, dựa trên kỹ năng, kiến thức, công cụ, nguồn lực và quyền truy cập.
- Năng lực khác động cơ, ý định và cơ hội; các yếu tố này cùng ảnh hưởng đến khả năng xảy ra.
- Năng lực phải được đánh giá theo hành động và tài sản cụ thể, dựa trên bằng chứng phù hợp.
- Thang xếp hạng cần có mô tả rõ; mức năng lực và độ tin cậy của nhận định phải được ghi riêng.
- Năng lực cao không tự động đồng nghĩa likelihood cao; tác nhân ít kỹ năng vẫn có thể thành công khi cơ hội thuận lợi hoặc điểm yếu nghiêm trọng.
- Kết quả cần ghi nguồn bằng chứng, giả định, khoảng trống thông tin và thời điểm đánh giá.

Đánh giá năng lực tác nhân giúp làm rõ một phần của khả năng xảy ra trong phân tích rủi ro. Khi kết hợp với động cơ, ý định, cơ hội, điểm yếu và hiệu lực kiểm soát, tổ chức có thể đưa ra nhận định likelihood có căn cứ hơn và xác định biện pháp cần ưu tiên.
