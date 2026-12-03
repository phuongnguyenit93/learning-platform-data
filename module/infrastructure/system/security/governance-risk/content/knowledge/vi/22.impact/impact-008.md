# Impact lan truyền

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích tác động lan truyền và phân biệt tác động trực tiếp, gián tiếp, dây chuyền và tác động cộng dồn.
- Nhận diện các mối phụ thuộc giữa tài sản, quy trình, dịch vụ, đơn vị và nhà cung cấp.
- Phân tích đường lan truyền, phạm vi ảnh hưởng và diễn biến theo thời gian của một kịch bản rủi ro.
- Ước lượng tác động tổng thể mà không bỏ sót hậu quả quan trọng hoặc tính trùng một thiệt hại.
- Đề xuất kiểm soát để hạn chế phạm vi lan truyền, duy trì dịch vụ và phục hồi có thứ tự ưu tiên.
- Lưu bằng chứng và trách nhiệm để kết quả đánh giá có thể được kiểm tra, cập nhật.

## 1. Tác động lan truyền là gì?

Trong đánh giá rủi ro, tác động thường được mô tả bằng hậu quả đối với một tài sản hoặc một quy trình khi sự kiện xảy ra. Tuy nhiên, một tổ chức hiếm khi hoạt động bằng các thành phần hoàn toàn độc lập. Dữ liệu, hệ thống, nhân sự, nhà cung cấp và quy trình nghiệp vụ kết nối với nhau. Khi một thành phần gặp sự cố, ảnh hưởng có thể truyền sang những thành phần phụ thuộc, làm gián đoạn nhiều dịch vụ hoặc tạo ra hậu quả rộng hơn sự kiện ban đầu.

**Tác động lan truyền (impact propagation)** là quá trình hậu quả từ một sự kiện ban đầu truyền qua các mối phụ thuộc hoặc quan hệ kết nối, làm ảnh hưởng đến những tài sản, quy trình, đơn vị, đối tác hay nhóm khách hàng khác. Tác động có thể lan truyền theo chuỗi, xảy ra đồng thời tại nhiều nơi, hoặc quay ngược lại làm trầm trọng thêm sự cố ban đầu.

Ví dụ, một nhà cung cấp danh tính dùng chung bị gián đoạn có thể khiến nhiều ứng dụng không xác thực được người dùng. Sự cố ban đầu xảy ra ở dịch vụ danh tính, nhưng hậu quả lan sang bộ phận chăm sóc khách hàng, xử lý đơn hàng, tài chính và các dịch vụ trực tuyến. Nếu tổ chức chỉ đánh giá tác động của riêng hệ thống danh tính, mức ảnh hưởng đến hoạt động có thể bị đánh giá thấp.

Tác động lan truyền cần được xem xét trong quản trị rủi ro an toàn thông tin vì dữ liệu và hệ thống thường có nhiều mối phụ thuộc. Một sự cố về tính bảo mật có thể dẫn đến hậu quả pháp lý, uy tín và tài chính. Một sự cố về tính sẵn sàng có thể làm gián đoạn quy trình, gây tồn đọng giao dịch, trễ thời hạn hợp đồng và ảnh hưởng đến khách hàng. Một thay đổi trái phép đối với dữ liệu dùng chung có thể làm sai lệch nhiều báo cáo và quyết định nghiệp vụ.

Đánh giá tác động lan truyền giúp trả lời ba câu hỏi: sự kiện bắt đầu ở đâu, ảnh hưởng có thể truyền đến đâu và hậu quả cuối cùng đối với mục tiêu của tổ chức là gì.

## 2. Phân biệt các dạng tác động

| Dạng tác động | Ý nghĩa | Ví dụ |
|---|---|---|
| Trực tiếp | Hậu quả xảy ra ngay trên tài sản hoặc quy trình bị sự kiện tác động đầu tiên | Máy chủ lưu trữ bị mã hóa khiến dữ liệu trên máy chủ không truy cập được |
| Gián tiếp | Hậu quả phát sinh ở thành phần khác do phụ thuộc vào thành phần ban đầu | Nhóm bán hàng không thể tạo đơn vì ứng dụng bán hàng phụ thuộc vào máy chủ dữ liệu bị mã hóa |
| Dây chuyền (cascading) | Hậu quả ở một thành phần kích hoạt sự cố hoặc gián đoạn tiếp theo ở thành phần khác | Hệ thống đơn hàng ngừng hoạt động, kho không nhận lệnh xuất, giao hàng bị trễ và phát sinh khiếu nại |
| Cộng dồn | Nhiều ảnh hưởng riêng lẻ cùng tích lũy làm tổng hậu quả tăng lên | Nhiều lần gián đoạn ngắn làm tồn đọng giao dịch và vượt năng lực xử lý sau phục hồi |
| Lan truyền qua bên thứ ba | Hậu quả đi qua nhà cung cấp, đối tác hoặc chuỗi cung ứng | Sự cố tại nền tảng SaaS dùng chung ảnh hưởng nhiều khách hàng và đối tác tích hợp |
| Hệ thống (systemic) | Sự cố hoặc điểm yếu chung ảnh hưởng đồng thời nhiều thành phần, có thể đe dọa hoạt động của toàn tổ chức hoặc một hệ sinh thái | Một dịch vụ định danh dùng chung bị xâm phạm, tạo điều kiện truy cập trái phép đến nhiều ứng dụng |

Các dạng này có thể xuất hiện cùng lúc. Một sự kiện có thể tạo tác động trực tiếp lên máy chủ, gián tiếp lên quy trình, rồi gây tác động dây chuyền đến khách hàng. Khi lập hồ sơ, cần phân biệt đường lan truyền để xác định nguyên nhân, hậu quả và biện pháp kiểm soát phù hợp.

Tác động lan truyền cũng khác với khả năng xảy ra. Khả năng xảy ra xem xét mức độ có thể xuất hiện của kịch bản trong kỳ đánh giá. Tác động lan truyền mô tả phạm vi và mức độ hậu quả nếu sự kiện xảy ra. Một kịch bản có khả năng xảy ra thấp vẫn có thể có tác động lan truyền rất lớn; ngược lại, sự kiện thường xuyên có thể chỉ gây ảnh hưởng cục bộ nếu có khả năng cô lập tốt.

## 3. Vì sao tác động có thể lan rộng?

### 3.1. Phụ thuộc kỹ thuật

Hệ thống thường phụ thuộc vào mạng, máy chủ, lưu trữ, cơ sở dữ liệu, nền tảng định danh, DNS, chứng thư số, dịch vụ đám mây, công cụ giám sát hoặc nền tảng tích hợp. Một thành phần dùng chung có thể trở thành điểm tập trung ảnh hưởng.

Ví dụ, nhiều ứng dụng sử dụng cùng một cơ sở dữ liệu hoặc cùng một cụm máy chủ. Nếu thành phần dùng chung bị gián đoạn, nhiều ứng dụng có thể mất khả năng hoạt động dù mã ứng dụng không gặp lỗi.

### 3.2. Phụ thuộc dữ liệu

Một bộ dữ liệu có thể được sao chép, đồng bộ hoặc sử dụng bởi nhiều quy trình. Nếu dữ liệu nguồn bị sửa trái phép, sai lệch có thể lan sang kho dữ liệu, báo cáo quản trị, hệ thống thanh toán và quyết định nghiệp vụ. Nếu dữ liệu bị lộ, các bản sao ở nhiều nơi làm tăng phạm vi cần đánh giá và xử lý.

Các mối phụ thuộc dữ liệu cần xem xét gồm nguồn dữ liệu chuẩn, luồng đồng bộ, bản sao, quyền truy cập, hệ thống phân tích, thời gian lưu giữ và khả năng truy vết nguồn gốc dữ liệu.

### 3.3. Phụ thuộc quy trình nghiệp vụ

Một quy trình có thể là đầu vào của quy trình khác. Chẳng hạn, xác minh khách hàng là điều kiện để mở tài khoản; mở tài khoản là điều kiện để thực hiện giao dịch; giao dịch hoàn tất là điều kiện để đối soát và báo cáo. Gián đoạn ở bước đầu có thể tạo tồn đọng ở các bước sau.

Khi đánh giá, cần xem xét cả hoạt động thay thế và khả năng xử lý thủ công. Một quy trình có thể tiếp tục trong thời gian ngắn bằng phương án dự phòng nhưng không thể duy trì lâu do giới hạn nhân lực, dữ liệu hoặc yêu cầu kiểm soát.

### 3.4. Phụ thuộc tổ chức và con người

Một số vai trò, nhóm chuyên gia hoặc người có quyền phê duyệt là điểm phụ thuộc của nhiều hoạt động. Nếu thiếu người có năng lực hoặc thẩm quyền, tổ chức có thể không thể khôi phục, phê duyệt thay đổi, xác nhận dữ liệu hoặc thông báo cho các bên liên quan.

Tác động cũng có thể lan qua việc nhân viên dùng chung tài khoản, chia sẻ thông tin sai lệch hoặc thực hiện quy trình thủ công không thống nhất. Các yếu tố con người cần được xem xét cùng hệ thống kỹ thuật.

### 3.5. Phụ thuộc nhà cung cấp và chuỗi cung ứng

Nhà cung cấp có thể cung cấp hạ tầng, phần mềm, lưu trữ, kết nối, hỗ trợ kỹ thuật hoặc xử lý dữ liệu. Một nhà cung cấp có nhiều khách hàng hoặc hỗ trợ nhiều dịch vụ trọng yếu có thể tạo ra phạm vi ảnh hưởng lớn khi xảy ra sự cố.

Không chỉ xem xét nhà cung cấp trực tiếp. Cần xác định dịch vụ phụ thuộc của nhà cung cấp, địa điểm xử lý, nhà thầu phụ, cơ chế thông báo sự cố và khả năng chuyển đổi khi dịch vụ không sẵn sàng.

### 3.6. Tập trung và điểm lỗi chung

Khi nhiều dịch vụ phụ thuộc vào cùng một nền tảng, vùng mạng, tài khoản quản trị, nhà cung cấp hoặc địa điểm, một sự cố chung có thể ảnh hưởng đồng thời nhiều dịch vụ. Dự phòng chỉ có giá trị khi không cùng phụ thuộc vào nguyên nhân gây lỗi ban đầu.

Ví dụ, hai máy chủ được xem là dự phòng nhưng cùng nằm trong một vùng lỗi, cùng dùng một tài khoản quản trị hoặc cùng kết nối đến một hệ thống lưu trữ. Một sự kiện ảnh hưởng đến thành phần dùng chung có thể làm cả hai máy chủ ngừng hoạt động.

## 4. Mô hình hóa đường lan truyền

Để phân tích tác động lan truyền, cần mô tả được mối quan hệ giữa thành phần ban đầu và các thành phần chịu ảnh hưởng. Có thể dùng sơ đồ phụ thuộc, bản đồ dịch vụ, ma trận quan hệ hoặc danh sách luồng dữ liệu.

Ví dụ về một chuỗi phụ thuộc:

```mermaid
flowchart TD
    A[Nhà cung cấp danh tính bị gián đoạn] --> B[Người dùng không xác thực được]
    B --> C[Ứng dụng đơn hàng không truy cập được]
    C --> D[Kho không nhận lệnh xuất]
    D --> E[Giao hàng bị chậm]
    E --> F[Khiếu nại và vi phạm cam kết dịch vụ]
    C --> G[Nhân viên chuyển sang xử lý thủ công]
    G --> H[Tồn đọng và nguy cơ nhập liệu sai]
```

Sơ đồ chỉ là mô hình giả định. Khi đánh giá thực tế, cần xác minh mỗi mối quan hệ bằng kiến trúc, cấu hình, quy trình, hợp đồng hoặc phỏng vấn người chịu trách nhiệm. Không nên coi mọi mũi tên trong sơ đồ là một quan hệ nhân quả chắc chắn.

### 4.1. Xác định nút và mối quan hệ

Một nút có thể là tài sản, ứng dụng, dữ liệu, dịch vụ, quy trình, đơn vị, nhà cung cấp hoặc nhóm khách hàng. Mối quan hệ có thể biểu diễn sự phụ thuộc kỹ thuật, luồng dữ liệu, trình tự nghiệp vụ, quyền quản trị hoặc nghĩa vụ hợp đồng.

Với mỗi quan hệ, ghi rõ:

- Thành phần cung cấp dịch vụ, dữ liệu hoặc năng lực.
- Thành phần nhận hoặc phụ thuộc vào nguồn đó.
- Mức độ quan trọng của quan hệ đối với hoạt động.
- Có phương án thay thế hay không và có thể duy trì trong bao lâu.
- Bằng chứng xác nhận quan hệ và người chịu trách nhiệm.

### 4.2. Xác định điểm bắt đầu và ranh giới phân tích

Chọn một sự kiện cụ thể làm điểm bắt đầu, ví dụ mất quyền truy cập, lộ thông tin xác thực, dữ liệu bị sửa, nhà cung cấp ngừng dịch vụ hoặc mã độc lan sang máy chủ khác. Sau đó xác định phạm vi phân tích: một hệ thống, một quy trình, một đơn vị, toàn tổ chức hay chuỗi cung ứng.

Ranh giới cần đủ rộng để nhận diện hậu quả quan trọng nhưng vẫn đủ rõ để có thể thu thập bằng chứng và giao trách nhiệm. Nếu một kịch bản vượt ra ngoài quyền kiểm soát của tổ chức, cần ghi rõ các bên liên quan và giả định về khả năng phối hợp.

### 4.3. Lần theo chiều lan truyền

Từ điểm bắt đầu, lần theo các mối phụ thuộc trực tiếp trước, sau đó xem xét các hậu quả ở cấp tiếp theo. Với mỗi bước, đặt câu hỏi:

1. Thành phần nào bị ảnh hưởng ngay khi sự kiện xảy ra?
2. Thành phần đó cung cấp dữ liệu hoặc dịch vụ nào cho bên khác?
3. Bên phụ thuộc có thể tiếp tục hoạt động bằng phương án thay thế không?
4. Nếu không, hậu quả tiếp theo là gì và sau bao lâu xuất hiện?
5. Có thể có phản hồi ngược làm sự cố ban đầu nghiêm trọng hơn không?

Không cần mở rộng vô hạn đến mọi thành phần có kết nối. Dừng phân tích khi các hậu quả tiếp theo không còn làm thay đổi quyết định, đã nằm ngoài phạm vi có thể đánh giá hoặc không có quan hệ nhân quả đủ căn cứ. Ghi nhận ranh giới và lý do dừng.

### 4.4. Xem xét thời gian và điều kiện kích hoạt

Tác động có thể tăng theo thời gian. Một dịch vụ ngừng vài phút có thể được xử lý bằng hàng đợi; ngừng nhiều giờ có thể gây tồn đọng, trễ giao dịch và vi phạm SLA; kéo dài nhiều ngày có thể ảnh hưởng dòng tiền, khách hàng và hoạt động của đối tác.

Đánh giá nên xác định các mốc thời gian quan trọng như thời gian phát hiện, thời gian cô lập, thời gian duy trì phương án thay thế, thời hạn nghiệp vụ và thời điểm hậu quả chuyển sang mức nghiêm trọng hơn. Cần đối chiếu với mục tiêu thời gian phục hồi (RTO), điểm khôi phục (RPO), thời gian chịu gián đoạn tối đa và các cam kết dịch vụ nếu có.

## 5. Đánh giá phạm vi và mức độ tác động tổng thể

Tác động lan truyền có thể ảnh hưởng nhiều chiều. Cần đánh giá riêng từng chiều trước khi xác định mức tổng thể.

| Chiều tác động | Câu hỏi cần xem xét | Ví dụ hậu quả lan truyền |
|---|---|---|
| Bảo mật | Thông tin nào bị lộ, ai có thể tiếp cận và các bản sao nằm ở đâu? | Dữ liệu lộ từ kho trung tâm được sao chép sang báo cáo và hệ thống phân tích |
| Toàn vẹn | Sai lệch có truyền sang hệ thống hoặc quyết định khác không? | Dữ liệu giá sai được đồng bộ sang hệ thống báo giá và hóa đơn |
| Sẵn sàng | Dịch vụ nào không thể hoạt động và có phương án thay thế không? | Dịch vụ danh tính gián đoạn khiến nhiều ứng dụng ngừng xác thực |
| Tài chính | Chi phí trực tiếp, doanh thu mất đi, phạt hợp đồng và chi phí phục hồi là gì? | Tồn đọng đơn hàng làm mất doanh thu và tăng chi phí giao nhận |
| Pháp lý và tuân thủ | Có nghĩa vụ thông báo, lưu giữ, bảo vệ hoặc báo cáo nào bị ảnh hưởng? | Sự cố dữ liệu tại nhà cung cấp kéo theo nghĩa vụ đánh giá và thông báo của tổ chức |
| Khách hàng và đối tác | Nhóm nào bị ảnh hưởng, trong thời gian bao lâu và mức độ tin cậy thay đổi thế nào? | Đối tác không nhận được dữ liệu đối soát đúng hạn |
| Uy tín | Sự cố có lan ra bên ngoài, tạo mất niềm tin hoặc ảnh hưởng thương hiệu không? | Nhiều khách hàng công khai phản ánh dịch vụ ngừng hoạt động |
| An toàn con người | Sự cố có thể ảnh hưởng đến sức khỏe hoặc an toàn không? | Hệ thống hỗ trợ điều phối khẩn cấp mất khả năng truy cập |

### 5.1. Đo phạm vi ảnh hưởng

Tùy loại kịch bản, phạm vi có thể được mô tả bằng:

- Số lượng tài sản, hệ thống, dịch vụ hoặc địa điểm bị ảnh hưởng.
- Số quy trình và đơn vị không thể hoạt động bình thường.
- Số khách hàng, nhân viên, đối tác hoặc bản ghi dữ liệu liên quan.
- Thời gian gián đoạn, tồn đọng và thời gian cần để xử lý hậu quả.
- Mức độ phụ thuộc vào một nhà cung cấp hoặc thành phần dùng chung.
- Khả năng phục hồi, thay thế và khôi phục dữ liệu.

Không phải chỉ số nào cũng phù hợp với mọi rủi ro. Ví dụ, số lượng bản ghi bị lộ không phản ánh đầy đủ mức độ nhạy cảm; số lượng máy chủ bị ảnh hưởng không cho biết quy trình trọng yếu nào đã ngừng. Cần kết hợp số liệu với ý nghĩa nghiệp vụ và nghĩa vụ liên quan.

### 5.2. Ước lượng mức tác động tổng thể

Tổ chức cần quy định cách tổng hợp các chiều tác động. Một cách thận trọng thường dùng là lấy mức cao nhất có căn cứ trong các chiều quan trọng, sau đó ghi nhận các hậu quả khác để giải thích. Một số phương pháp có thể dùng ngưỡng riêng cho từng chiều hoặc phân loại tác động theo dịch vụ trọng yếu.

Không nên lấy trung bình các điểm để làm giảm hậu quả nghiêm trọng. Ví dụ, tác động tài chính thấp không bù trừ cho việc vi phạm nghĩa vụ pháp lý hoặc gây nguy hiểm đến con người. Cũng không nên cộng toàn bộ con số của các hệ thống nếu chúng mô tả cùng một thiệt hại hoặc cùng một nhóm người bị ảnh hưởng.

Khi tổng hợp, cần phân biệt:

- **Phạm vi:** bao nhiêu thành phần hoặc bên liên quan bị ảnh hưởng.
- **Mức độ:** hậu quả nghiêm trọng đến đâu đối với từng thành phần.
- **Thời gian:** hậu quả kéo dài bao lâu và có tích lũy không.
- **Khả năng phục hồi:** tổ chức có thể khôi phục bằng nguồn lực hiện có hay không.
- **Tính liên kết:** các ảnh hưởng có làm trầm trọng lẫn nhau hay không.

### 5.3. Tránh tính trùng và phóng đại

Một sự kiện có thể tạo ra nhiều biểu hiện của cùng một hậu quả. Ví dụ, một ngày ngừng dịch vụ vừa làm mất doanh thu vừa tạo chi phí xử lý tồn đọng. Nếu chi phí xử lý tồn đọng đã được tính trong tổng thiệt hại tài chính, không cộng lại lần nữa ở một mục khác. Tương tự, không tính cùng một nhóm khách hàng thành nhiều nhóm bị ảnh hưởng chỉ vì họ xuất hiện trong nhiều hệ thống.

Ghi rõ đơn vị đo, khoảng thời gian, giả định và cách tính. Nếu chưa đủ dữ liệu, sử dụng khoảng ước lượng và nêu độ tin cậy thay vì tạo ra một con số chính xác giả tạo.

## 6. Phân tích kịch bản tác động lan truyền

Một quy trình phân tích có thể thực hiện theo các bước sau.

### Bước 1: Chọn sự kiện khởi phát

Mô tả sự kiện cụ thể và nguyên nhân có thể dẫn đến sự kiện. Ví dụ: tài khoản quản trị của nền tảng dùng chung bị chiếm quyền; nhà cung cấp lưu trữ mất khả năng phục vụ; dữ liệu chuẩn bị sửa sai; hoặc trung tâm dữ liệu bị mất điện.

### Bước 2: Xác định tài sản và dịch vụ ban đầu

Ghi nhận tài sản bị tác động đầu tiên, chủ sở hữu, mức độ trọng yếu, dữ liệu xử lý và các kiểm soát đang có. Xác định sự kiện ảnh hưởng đến bảo mật, toàn vẹn, sẵn sàng hay nhiều thuộc tính cùng lúc.

### Bước 3: Lập bản đồ phụ thuộc

Thu thập sơ đồ kiến trúc, danh mục dịch vụ, luồng dữ liệu, quy trình nghiệp vụ, hợp đồng và thông tin nhà cung cấp. Xác định các thành phần nhận dịch vụ hoặc dữ liệu từ tài sản ban đầu, cũng như các thành phần dùng chung.

### Bước 4: Xây dựng chuỗi hậu quả

Lần theo tác động trực tiếp và gián tiếp, ghi nhận điều kiện để mỗi bước xảy ra. Ví dụ, ứng dụng không truy cập được chỉ dẫn đến gián đoạn kho nếu kho thực sự phụ thuộc vào ứng dụng đó và không có phương án nhập lệnh thay thế.

### Bước 5: Xác định thời gian và phạm vi

Ước lượng khi nào hậu quả xuất hiện, kéo dài bao lâu, có thể lan đến bao nhiêu dịch vụ hoặc bên liên quan. Xác định các ngưỡng khiến tác động chuyển từ mức nhẹ sang nghiêm trọng, chẳng hạn tồn đọng vượt năng lực xử lý hoặc gián đoạn vượt thời gian chịu đựng.

### Bước 6: Đánh giá các chiều tác động và mức tổng thể

Đánh giá bảo mật, toàn vẹn, sẵn sàng, tài chính, pháp lý, khách hàng, uy tín và an toàn con người theo tiêu chí của tổ chức. Ghi nhận phương pháp tổng hợp, hậu quả đặc biệt và nguy cơ tính trùng.

### Bước 7: Kiểm tra phương án ngăn chặn và phục hồi

Xác định điểm có thể chặn chuỗi lan truyền, khả năng cô lập, phương án thay thế, sao lưu, khôi phục và truyền thông. Đánh giá liệu phương án có thực sự độc lập với thành phần gây sự cố hay không.

### Bước 8: Ghi nhận kết quả và quyết định

Lưu sơ đồ, giả định, bằng chứng, mức độ tác động, chủ sở hữu, hành động và người phê duyệt. Đối chiếu với khẩu vị và giới hạn rủi ro; ưu tiên xử lý các điểm có phạm vi ảnh hưởng lớn hoặc thời gian phục hồi dài.

## 7. Ví dụ thực tế: sự cố nền tảng định danh dùng chung

Một tổ chức sử dụng một nền tảng định danh để xác thực nhân viên vào hệ thống quản lý đơn hàng, quản lý kho, tài chính và cổng hỗ trợ khách hàng. Nền tảng này do một nhà cung cấp bên ngoài vận hành. Tổ chức có cơ chế xác thực mạnh và giám sát đăng nhập, nhưng các ứng dụng đều phụ thuộc vào cùng một dịch vụ xác thực.

**Sự kiện khởi phát:** nhà cung cấp gặp sự cố nghiêm trọng khiến dịch vụ định danh không thể xử lý yêu cầu xác thực trong vài giờ.

**Tác động trực tiếp:** người dùng không thể đăng nhập vào nền tảng định danh. Các ứng dụng phụ thuộc từ chối phiên đăng nhập mới; một số phiên hiện tại có thể tiếp tục đến khi hết hạn, tùy cấu hình.

**Tác động lan truyền:**

1. Nhân viên bán hàng không thể truy cập hệ thống đơn hàng, làm giảm khả năng tiếp nhận và xử lý đơn mới.
2. Bộ phận kho không nhận được lệnh xuất hàng mới từ hệ thống, dẫn đến chậm đóng gói và giao nhận.
3. Nhóm tài chính không thể xử lý một số nghiệp vụ cần xác thực, làm chậm đối soát và thanh toán.
4. Bộ phận chăm sóc khách hàng không xem được lịch sử đơn hàng để phản hồi, khiến thời gian xử lý yêu cầu tăng.
5. Khi dịch vụ phục hồi, các giao dịch tồn đọng được nhập lại. Nếu không có đối soát, nguy cơ trùng lệnh hoặc sai lệch dữ liệu tăng lên.

**Đánh giá phạm vi:** sự cố không làm mất dữ liệu trực tiếp, nhưng ảnh hưởng đến tính sẵn sàng của nhiều quy trình. Nếu kéo dài vượt thời gian chịu đựng của kho hoặc bộ phận tài chính, hậu quả có thể tăng thành vi phạm cam kết giao hàng, chậm thanh toán và giảm niềm tin khách hàng.

**Biện pháp giảm lan truyền:**

- Xác định ứng dụng nào có thể duy trì phiên hiện tại và ứng dụng nào phụ thuộc hoàn toàn vào xác thực mới.
- Chuẩn bị tài khoản khẩn cấp được quản lý chặt chẽ, giới hạn phạm vi và có nhật ký sử dụng.
- Xây dựng phương án vận hành thủ công có kiểm soát cho những quy trình thiết yếu.
- Thiết kế khả năng chuyển đổi sang dịch vụ định danh dự phòng nếu phù hợp với kiến trúc và mô hình rủi ro.
- Thiết lập quy trình đối soát giao dịch sau khi hệ thống phục hồi.
- Đưa mức độ phụ thuộc nhà cung cấp, cam kết khôi phục và thông báo sự cố vào quản trị dịch vụ bên thứ ba.

Ví dụ cho thấy việc có nhiều ứng dụng riêng lẻ không đồng nghĩa có khả năng phục hồi độc lập. Nếu tất cả cùng phụ thuộc vào một dịch vụ nền tảng, sự cố ở dịch vụ đó có thể tạo ảnh hưởng đồng thời và lan qua nhiều quy trình.

## 8. Kiểm soát để hạn chế tác động lan truyền

Kiểm soát cần được lựa chọn theo điểm mà tổ chức có thể can thiệp trong chuỗi lan truyền. Có thể chia thành bốn nhóm.

### 8.1. Ngăn sự kiện khởi phát

- Quản lý lỗ hổng, vá lỗi và gia cố cấu hình.
- Xác thực mạnh, quyền tối thiểu và rà soát tài khoản đặc quyền.
- Kiểm soát thay đổi, kiểm thử và phê duyệt trước triển khai.
- Đánh giá nhà cung cấp, hợp đồng và biện pháp bảo vệ dữ liệu.
- Đào tạo và quy trình giảm sai sót do con người.

### 8.2. Hạn chế khả năng lan truyền

- Phân đoạn mạng và tách vùng có mức độ tin cậy khác nhau.
- Giới hạn quyền truy cập giữa các hệ thống, dịch vụ và tài khoản.
- Tách môi trường phát triển, thử nghiệm và sản xuất.
- Giới hạn phạm vi thông tin xác thực, khóa và tài khoản dịch vụ.
- Thiết kế hàng đợi, giới hạn tốc độ và cơ chế ngắt mạch để tránh lỗi lan qua dịch vụ phụ thuộc.
- Kiểm soát luồng dữ liệu, xác thực nguồn và kiểm tra tính toàn vẹn khi đồng bộ.

### 8.3. Phát hiện và cô lập

- Giám sát tập trung các dấu hiệu bất thường trên hệ thống và luồng kết nối.
- Cảnh báo khi có hoạt động quản trị, truy cập hoặc thay đổi bất thường.
- Thiết lập ngưỡng phát hiện tồn đọng, độ trễ và lỗi phụ thuộc.
- Chuẩn bị quy trình cô lập tài sản hoặc kết nối bị ảnh hưởng.
- Xác định người có quyền quyết định và kênh liên lạc khi cần hành động khẩn cấp.

### 8.4. Duy trì và phục hồi hoạt động

- Thiết kế dự phòng độc lập về vùng lỗi, danh tính, mạng và nhà cung cấp khi phù hợp.
- Sao lưu và kiểm thử khôi phục định kỳ.
- Xây dựng phương án vận hành thay thế và hướng dẫn xử lý thủ công.
- Xác định thứ tự ưu tiên phục hồi dựa trên phụ thuộc nghiệp vụ.
- Kiểm thử kế hoạch liên tục kinh doanh và khôi phục sau thảm họa theo kịch bản lan truyền.
- Đối soát dữ liệu và giao dịch sau khi dịch vụ trở lại.

Một biện pháp có thể làm giảm một chiều tác động nhưng không làm giảm chiều khác. Ví dụ, sao lưu giúp khôi phục dữ liệu nhưng không ngăn dữ liệu bị lộ. Phân đoạn mạng có thể hạn chế di chuyển ngang nhưng không loại bỏ gián đoạn ở hệ thống ban đầu. Cần xác định rõ kiểm soát tác động đến giai đoạn nào và có bằng chứng hiệu lực hay không.

## 9. Phân tích điểm tập trung và khả năng chịu lỗi chung

Để phát hiện rủi ro lan truyền có phạm vi lớn, tổ chức cần tìm các thành phần được nhiều dịch vụ cùng sử dụng. Có thể lập danh sách các phụ thuộc trọng yếu:

| Thành phần dùng chung | Dịch vụ phụ thuộc | Câu hỏi quản trị |
|---|---|---|
| Nền tảng định danh | Ứng dụng nghiệp vụ, cổng nhân viên, hệ thống quản trị | Có phương án xác thực dự phòng và tài khoản khẩn cấp được kiểm soát không? |
| Mạng lõi hoặc DNS | Nhiều hệ thống nội bộ và dịch vụ công khai | Có vùng lỗi độc lập, cấu hình dự phòng và quy trình chuyển đổi không? |
| Nền tảng lưu trữ | Cơ sở dữ liệu, máy ảo, bản sao lưu | Bản sao lưu có độc lập về quyền quản trị và miền lỗi không? |
| Nhà cung cấp SaaS | Nhiều quy trình và nhóm người dùng | Có đánh giá phụ thuộc, cam kết phục hồi và kế hoạch thoát dịch vụ không? |
| Tài khoản quản trị đặc quyền | Nhiều hệ thống và môi trường | Quyền có được phân tách, giám sát và thu hồi độc lập không? |
| Đường truyền hoặc trung tâm dữ liệu | Dịch vụ tại một khu vực | Có tuyến thay thế và khả năng duy trì khi cùng khu vực gặp sự cố không? |

Không phải mọi thành phần dùng chung đều là điểm lỗi đơn. Cần kiểm tra thiết kế dự phòng, miền lỗi, quyền quản trị, vị trí địa lý, nguồn điện, kết nối và cách vận hành. Hai thành phần có tên khác nhau vẫn có thể phụ thuộc cùng một nguyên nhân.

Một số chỉ số hữu ích để theo dõi gồm:

- Số dịch vụ trọng yếu phụ thuộc vào một thành phần duy nhất.
- Tỷ lệ phụ thuộc trọng yếu có phương án thay thế đã kiểm thử.
- Số nhà cung cấp hoặc nền tảng tập trung hỗ trợ nhiều dịch vụ quan trọng.
- Thời gian phát hiện và cô lập sự cố lan truyền.
- Tỷ lệ kịch bản phục hồi liên dịch vụ được kiểm thử thành công.
- Số ngoại lệ về phụ thuộc hoặc dự phòng quá hạn xử lý.

Các chỉ số này cần được phân tích theo mức độ trọng yếu và tác động thực tế. Một con số thấp không đủ chứng minh rủi ro thấp nếu phụ thuộc còn lại có thể làm ngừng hoạt động toàn tổ chức.

## 10. Vai trò và trách nhiệm

Đánh giá tác động lan truyền thường cần phối hợp giữa chủ sở hữu rủi ro, chủ sở hữu tài sản, đơn vị nghiệp vụ và nhóm kỹ thuật.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu rủi ro | Chịu trách nhiệm về kịch bản, đánh giá tác động, kế hoạch xử lý và đề xuất chấp nhận rủi ro |
| Chủ sở hữu tài sản/dịch vụ | Xác nhận giá trị, mức độ trọng yếu, phụ thuộc và hậu quả đối với dịch vụ |
| Chủ sở hữu quy trình nghiệp vụ | Mô tả trình tự hoạt động, thời gian chịu gián đoạn và phương án thay thế |
| Nhóm kiến trúc/CNTT/vận hành | Cung cấp sơ đồ, cấu hình, luồng dữ liệu, phụ thuộc kỹ thuật và phương án phục hồi |
| An toàn thông tin/quản lý rủi ro | Hướng dẫn phương pháp, thách thức giả định, tổng hợp kết quả và theo dõi kiểm soát |
| Quản lý nhà cung cấp/mua sắm | Cung cấp hợp đồng, phụ thuộc bên thứ ba, cam kết dịch vụ và phương án thoát |
| Lãnh đạo có thẩm quyền | Phê duyệt ưu tiên, nguồn lực, ngoại lệ và chấp nhận rủi ro theo phạm vi được giao |
| Kiểm toán nội bộ | Đánh giá độc lập về phương pháp, bằng chứng và việc thực hiện cơ chế quản trị |

Một nhóm kỹ thuật có thể mô tả đường lan truyền nhưng không tự quyết định mức ảnh hưởng nghiệp vụ. Chủ sở hữu quy trình cần xác nhận hậu quả đối với hoạt động; chủ sở hữu rủi ro chịu trách nhiệm về đánh giá và đề xuất xử lý. Quyết định chấp nhận rủi ro phải do người có thẩm quyền phê duyệt.

## 11. Hồ sơ đánh giá và bằng chứng cần lưu

Một hồ sơ đánh giá tác động lan truyền nên có đủ thông tin để người khác hiểu chuỗi hậu quả và kiểm tra căn cứ.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã và mô tả kịch bản | Sự kiện khởi phát, nguyên nhân và hậu quả dự kiến |
| Phạm vi | Tài sản, dịch vụ, quy trình, đơn vị, địa điểm và bên thứ ba liên quan |
| Sơ đồ phụ thuộc | Các nút, mối quan hệ, hướng lan truyền và ranh giới phân tích |
| Các bước hậu quả | Tác động trực tiếp, gián tiếp, dây chuyền và điều kiện kích hoạt |
| Thời gian | Thời điểm hậu quả xuất hiện, thời gian chịu đựng và thời gian phục hồi |
| Các chiều tác động | Bảo mật, toàn vẹn, sẵn sàng, tài chính, pháp lý, khách hàng, uy tín và an toàn |
| Phạm vi định lượng | Số dịch vụ, đơn vị, khách hàng, bản ghi hoặc thời gian bị ảnh hưởng nếu có căn cứ |
| Giả định và bất định | Thông tin chưa xác minh, giới hạn phân tích và độ tin cậy |
| Kiểm soát hiện có | Biện pháp ngăn chặn, cô lập, phát hiện và phục hồi cùng bằng chứng hiệu lực |
| Mức tác động tổng thể | Phương pháp tổng hợp, quy tắc ưu tiên và giải thích |
| Quyết định và hành động | Chủ sở hữu, người phê duyệt, biện pháp, thời hạn và ngày rà soát |

Bằng chứng có thể gồm sơ đồ kiến trúc, danh mục dịch vụ, bản đồ luồng dữ liệu, BIA, kế hoạch liên tục kinh doanh, hợp đồng nhà cung cấp, kết quả kiểm thử phục hồi, nhật ký sự cố và biên bản phỏng vấn. Cần ghi ngày, nguồn và phiên bản để biết thông tin còn hiệu lực hay không.

Không chia sẻ rộng các sơ đồ chứa thông tin nhạy cảm như vị trí hệ thống, tài khoản đặc quyền, điểm lỗi chung hoặc đường kết nối nội bộ. Hồ sơ cần được lưu theo phân loại thông tin và quyền truy cập phù hợp.

## 12. Những sai lầm thường gặp

- **Chỉ đánh giá tài sản ban đầu:** bỏ qua các dịch vụ và quy trình phụ thuộc.
- **Coi sơ đồ kiến trúc là bằng chứng đầy đủ:** không xác minh cấu hình và cách vận hành thực tế.
- **Giả định có dự phòng là sẽ phục hồi được:** không kiểm tra miền lỗi, quyền quản trị và kết quả diễn tập.
- **Bỏ qua yếu tố thời gian:** không xem xét tồn đọng, thời hạn nghiệp vụ và thời điểm hậu quả tăng mức nghiêm trọng.
- **Chỉ đếm số hệ thống:** không xem xét giá trị, tính trọng yếu và mức độ phụ thuộc của từng dịch vụ.
- **Tính trùng thiệt hại:** cộng nhiều biểu hiện của cùng một tổn thất hoặc đếm lặp cùng nhóm bị ảnh hưởng.
- **Gộp các chiều tác động bằng trung bình:** có thể che khuất hậu quả nghiêm trọng về pháp lý, quyền riêng tư hoặc an toàn con người.
- **Không phân biệt tác động và khả năng xảy ra:** dùng phạm vi hậu quả để suy ra xác suất hoặc ngược lại.
- **Bỏ qua nhà cung cấp phụ và nền tảng dùng chung:** đánh giá từng hợp đồng riêng lẻ mà không xem xét tập trung rủi ro.
- **Không cập nhật bản đồ phụ thuộc:** tiếp tục dùng sơ đồ cũ sau khi kiến trúc, quy trình hoặc nhà cung cấp thay đổi.
- **Không gắn kết quả với hành động:** có sơ đồ lan truyền nhưng không xác định điểm cô lập, người quyết định và thứ tự phục hồi.

## 13. Bài tập tự kiểm tra

**Tình huống:** Một doanh nghiệp bán lẻ sử dụng nền tảng đám mây để lưu dữ liệu đơn hàng và quản lý tồn kho. Hệ thống thanh toán, kho vận và chăm sóc khách hàng đều lấy dữ liệu từ nền tảng này. Nhà cung cấp gặp sự cố lưu trữ khiến dữ liệu mới không thể ghi trong sáu giờ. Dữ liệu đã ghi trước đó vẫn đọc được, nhưng một số giao dịch được xử lý tạm thời bằng bảng tính tại cửa hàng.

Hãy thực hiện các yêu cầu sau:

1. Xác định tác động trực tiếp và ít nhất ba tác động gián tiếp có thể phát sinh.
2. Vẽ hoặc mô tả chuỗi lan truyền từ nền tảng lưu trữ đến thanh toán, kho vận và chăm sóc khách hàng.
3. Phân tích các hậu quả khác nhau nếu sự cố kéo dài hai giờ, sáu giờ hoặc một ngày.
4. Chỉ ra dữ liệu và bằng chứng cần thu thập để ước lượng phạm vi ảnh hưởng, tránh tính trùng giao dịch.
5. Đề xuất điểm có thể ngăn lan truyền và biện pháp duy trì hoạt động trong thời gian chờ phục hồi.
6. Xác định ai chịu trách nhiệm xác nhận tác động nghiệp vụ, ai điều phối kỹ thuật và ai phê duyệt quyết định chấp nhận rủi ro.

Một phương án tốt cần xem xét sự khác biệt giữa dữ liệu cũ còn đọc được và giao dịch mới không thể ghi; quy trình nào phụ thuộc vào dữ liệu mới; cách cửa hàng xử lý thủ công; khả năng đồng bộ và đối soát sau phục hồi; nguy cơ trùng hoặc thiếu giao dịch; cùng cam kết với khách hàng và nhà cung cấp. Cần xác minh dữ liệu thực tế và giới hạn chịu gián đoạn trước khi gán mức tác động cuối cùng.

## Kết luận

Tác động lan truyền cho thấy hậu quả của một sự kiện có thể vượt khỏi tài sản ban đầu và truyền qua các phụ thuộc kỹ thuật, dữ liệu, quy trình, tổ chức và nhà cung cấp. Đánh giá cần xác định điểm khởi phát, lập bản đồ phụ thuộc, lần theo chuỗi hậu quả theo thời gian, xem xét các chiều tác động và tránh tính trùng. Kết quả giúp tổ chức nhận diện điểm tập trung, lựa chọn kiểm soát để ngăn hoặc cô lập sự cố, ưu tiên phục hồi và lưu bằng chứng cho quyết định quản trị rủi ro.
