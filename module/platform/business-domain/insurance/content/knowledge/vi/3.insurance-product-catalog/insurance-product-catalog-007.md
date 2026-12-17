# Quản lý mã sản phẩm và biến thể theo kênh phân phối

> Mã sản phẩm xuất hiện trên ứng dụng ngân hàng, cổng đại lý hay website có thể chỉ là những tên gọi khác nhau của cùng một cấu hình bảo hiểm, nhưng cũng có thể trỏ đến các quyền lợi khác nhau. Người phân tích nghiệp vụ phải xác định được mã thuộc hệ thống nào, ánh xạ đến biến thể và phiên bản nào, được dùng cho giao dịch nào và có hiệu lực trong khoảng thời gian nào; không được lấy mã đang bán hôm nay để diễn giải lại hợp đồng đã phát hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mã sản phẩm chuẩn, mã biến thể, phiên bản điều khoản, mã chào bán và mã riêng của đối tác.
- Xác định khi nào một khác biệt theo kênh chỉ cần ánh xạ hoặc tên hiển thị, khi nào cần cấu hình biến thể có căn cứ.
- Lập bảng ánh xạ có không gian định danh, phạm vi giao dịch, thời gian hiệu lực và người chịu trách nhiệm.
- Theo dấu mã từ tư vấn, báo phí và phát hành đến phục vụ hợp đồng, yêu cầu quyền lợi và tái tục.
- Áp dụng đúng phiên bản hợp đồng tại ngày xảy ra sự kiện, kể cả khi mã ngoài đã được đổi hoặc ngừng bán.
- Kiểm chứng hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ cùng sử dụng hạn mức, không chia hạn mức theo mã kênh.

Các mã, sản phẩm, doanh nghiệp, nhân vật, ngày tháng và phép tính trong bài đều là giả định học tập. Mô hình dưới đây là một phương án đặc tả nghiệp vụ, không phải bộ mã chuẩn bắt buộc hay quy định pháp lý áp dụng cho mọi doanh nghiệp bảo hiểm. Khi làm với sản phẩm thật, cần đối chiếu tài liệu sản phẩm, hợp đồng phân phối, cấu hình đã phê duyệt và bộ hợp đồng cụ thể.

## 1. Một chữ “mã sản phẩm” có thể che nhiều đối tượng

### 1.1. Nhận diện đối tượng trước khi chọn quy tắc đặt mã

Tên gọi nội bộ có thể khác nhau. Điều quan trọng là mỗi mã phải trả lời được nó định danh **cái gì**, chứ không chỉ có hình thức dễ đọc.

| Đối tượng cần nhận diện | Câu hỏi mà mã trả lời | Ví dụ giả định | Điều không được suy ra từ mã |
|---|---|---|---|
| Dòng sản phẩm chuẩn | Đây là dòng bảo hiểm nào trong danh mục của doanh nghiệp? | `P-HEALTH-01` | Mọi hợp đồng của dòng này có cùng quyền lợi |
| Biến thể cấu hình | Tổ hợp quyền lợi và điều kiện nào được cung cấp? | `V-STD40`, `V-BANK50`, `V-PLUS60` | Kênh tiếp nhận hồ sơ hiện tại tự quyết định biến thể |
| Phiên bản quy tắc | Bản định nghĩa hoặc điều khoản nào được sử dụng? | `STD40-R1` | Bản có số lớn nhất luôn áp dụng cho sự kiện cũ |
| Chào bán theo kênh | Một cấu hình được đưa ra bán qua kênh, đối tác và nhóm khách hàng nào? | `O-B01-STD40` | Chào bán tồn tại đồng nghĩa khách hàng đã tham gia |
| Mã ngoài của đối tác | Mã nào được đối tác gửi hoặc hiển thị trong hệ thống của họ? | `CARE`, `A40` | Mã này duy nhất trên toàn thị trường |
| Tên thương mại | Nhãn nào xuất hiện trong tư vấn hoặc chiến dịch? | “An tâm mỗi ngày” | Đổi tên là đổi điều khoản hợp đồng |
| Hợp đồng đã phát hành | Khách hàng đã được chấp thuận với cấu hình nào? | `HD-270615-01` | Đọc lại danh mục hiện hành là đủ để dựng hợp đồng |

Đừng cố nhét mọi chiều thông tin vào một chuỗi như `BANK_HEALTH_GOLD_V2_2027`. Chuỗi dài vẫn không giải quyết được quan hệ giữa đối tác, tài liệu nguồn, hiệu lực bán và hiệu lực hợp đồng. Mã có thể dễ đọc, nhưng thuộc tính nghiệp vụ cần được quản lý rõ ràng thay vì chỉ suy từ từng đoạn ký tự.

### 1.2. Kênh, đối tác và điểm tiếp xúc không đồng nhất

Một cấu trúc phân phối giả định có thể gồm:

- **Kênh:** đại lý, ngân hàng, trực tiếp hoặc môi giới, theo cách phân loại được doanh nghiệp chốt.
- **Đối tác:** một ngân hàng, tổ chức môi giới hoặc đơn vị phân phối cụ thể.
- **Điểm tiếp xúc:** quầy, ứng dụng, cổng web, nhân viên hoặc đầu mối phục vụ.
- **Giao dịch:** tư vấn, báo phí, nộp đề nghị, phát hành, thay đổi hợp đồng, nhận hồ sơ quyền lợi hoặc tái tục.

Ứng dụng của một ngân hàng không mặc nhiên là “kênh trực tiếp” của doanh nghiệp bảo hiểm. Một hồ sơ quyền lợi gửi qua website không làm hợp đồng vốn bán qua đại lý trở thành sản phẩm trực tiếp. Phải phân biệt **nguồn phân phối ban đầu** với **kênh phục vụ đang thực hiện một giao dịch**.

Điều này còn giúp xác định trách nhiệm. Đơn vị phân phối có thể tiếp nhận thông tin trong phạm vi được giao, trong khi quyết định nhận bảo hiểm, đổi quyền lợi hay duyệt chi thuộc thẩm quyền khác. Bảng mã không được tự cấp thêm quyền nghiệp vụ cho bên đang gửi dữ liệu.

## 2. Cùng sản phẩm hay khác biến thể: quyết định bằng nội dung

### 2.1. Bảng so sánh phải đi trước yêu cầu tạo mã mới

Khi một đối tác yêu cầu “mã riêng”, hãy hỏi khác biệt phục vụ mục đích gì. Một nhãn riêng có thể cần cho báo cáo hoặc giao tiếp, nhưng chưa chứng minh có một cấu hình quyền lợi mới.

| Khác biệt được đề nghị | Cách phân tích ban đầu | Căn cứ cần có trước khi chốt |
|---|---|---|
| Đổi tên hiển thị, logo hoặc mô tả chiến dịch | Có thể chỉ là nhãn thương mại hoặc thông tin chào bán | Nội dung khách hàng nhìn thấy và xác nhận không đổi thỏa thuận |
| Đổi mã mà đối tác gửi, còn cấu hình bảo hiểm giữ nguyên | Có thể thêm ánh xạ mã ngoài | Phạm vi đối tác, ngày chuyển đổi và các giao dịch chịu ảnh hưởng |
| Khác nhóm khách hàng được chào bán | Cần tách điều kiện phân phối và điều kiện được nhận bảo hiểm | Tài liệu thị trường mục tiêu, tiêu chí đủ điều kiện, cơ chế kiểm tra |
| Khác tài liệu cần thu hoặc quy trình chuyển hồ sơ | Cần xác định quy tắc vận hành theo giao dịch | Thẩm quyền, yêu cầu bằng chứng và quan hệ với điều kiện hợp đồng |
| Khác quyền lợi, loại trừ, khấu trừ hoặc giới hạn | Cần cấu hình nghiệp vụ và tài liệu áp dụng riêng hoặc phiên bản thay đổi phù hợp | Quyết định phê duyệt sản phẩm, bộ điều khoản và phạm vi áp dụng |
| Khác phí hoặc cách thu phí | Phải xác định đó là giá, cách thanh toán hay thay đổi cấu hình | Biểu phí, điều kiện nhận bảo hiểm và tài liệu đã được chấp thuận |
| Khác hoa hồng phân phối | Không tự coi là khác quyền lợi khách hàng | Thỏa thuận phân phối, quy tắc tính và báo cáo; không suy quyền lợi từ hoa hồng |

Không có quy tắc phổ quát “khác phí luôn là sản phẩm mới” hoặc “cùng tên luôn cùng quyền lợi”. Quyết định phân tách cần dựa trên mô hình danh mục của doanh nghiệp và nội dung đã phê duyệt. Nếu chưa rõ, ghi điểm cần làm rõ thay vì tạo một mã rồi để các bộ phận tự hiểu.

### 2.2. Một biến thể có thể được phân phối qua nhiều kênh

Trong mô hình của bài, `V-STD40` có cùng quyền lợi và cùng bộ quy tắc dù xuất hiện qua đại lý hoặc ngân hàng. Cả hai mã ngoài đều ánh xạ về một biến thể chuẩn. Tuy nhiên, mỗi chào bán vẫn có thể có thời gian bán, đầu mối hỗ trợ và điều kiện phân phối riêng.

Ngược lại, `V-BANK50` và `V-PLUS60` thực sự khác mức bảo vệ trong bộ tài liệu giả định. Không thể gom chúng vào `V-STD40` chỉ vì cùng thuộc dòng `P-HEALTH-01`.

Một bản ghi đối chiếu hữu ích nên nêu rõ:

```text
Khác biệt được yêu cầu: đối tác B01 muốn dùng nhãn CARE mới từ tháng 7.
Câu hỏi phải chốt:
  1. Chỉ đổi nhãn hay đổi phạm vi quyền lợi?
  2. Tác động đến đề nghị mới, hợp đồng cũ hay cả hai?
  3. Bộ điều khoản nào được phê duyệt cho cấu hình đó?
  4. Đối tác được gửi mã cũ cho giao dịch nào sau ngày chuyển đổi?
  5. Ai chịu trách nhiệm xác nhận và thông báo thay đổi?
```

EIOPA mô tả việc đơn vị phân phối cần hiểu thông tin sản phẩm từ bên thiết kế và duy trì sắp xếp phân phối phù hợp. Trong bài, đây là một tham chiếu về quản trị thông tin giữa các bên, không phải căn cứ áp dụng luật EU cho hợp đồng Việt Nam. [Nguồn: Product distribution arrangements](https://www.eiopa.europa.eu/rulebook/idd-insurance-distribution-directive/article-2720_en).

## 3. Thiết kế bảng ánh xạ có phạm vi và lịch sử

### 3.1. Một mã ngoài phải có không gian định danh

Chuỗi `CARE` không đủ để xác định sản phẩm. Hai ngân hàng có thể dùng chuỗi này cho hai cấu hình khác nhau. Ngay trong một đối tác, mã còn có thể được dùng khác nhau giữa môi trường thử nghiệm và vận hành hoặc giữa các hệ thống.

Một cách đặc tả bản ghi ánh xạ:

| Nhóm dữ liệu | Trường minh họa | Lý do cần giữ |
|---|---|---|
| Nguồn mã | Bên phát hành mã, hệ thống nguồn, môi trường | Không nhầm mã của hai đơn vị hoặc nhầm dữ liệu thử |
| Mã ngoài | `external_product_code` | Tra đúng giá trị đầu vào, bảo toàn dấu vết gốc |
| Phạm vi phân phối | Kênh, đối tác, thỏa thuận hoặc chào bán liên quan | Không áp ánh xạ của đối tác khác |
| Phạm vi giao dịch | Báo phí, phát hành mới, tái tục, phục vụ hoặc hồ sơ cũ | Không dùng điều kiện bán mới để chặn nghĩa vụ cũ |
| Khoảng thời gian sử dụng | Mốc bắt đầu, kết thúc, quy ước biên và múi giờ | Tái hiện được kết quả tại thời điểm cắt chuyển |
| Đích chuẩn | Dòng sản phẩm, biến thể, phiên bản hoặc chào bán phù hợp | Không chỉ đổi tên chuỗi mà mất cấu hình nghiệp vụ |
| Căn cứ | Tài liệu phê duyệt, đầu mối, ngày chấp thuận | Biết ai cho phép ánh xạ và dựa trên nội dung gì |
| Trạng thái và lịch sử | Dự thảo, được duyệt, mở bán, dừng bán, phục vụ tồn tại | Không xóa nhầm dữ liệu vẫn cần để phục vụ |
| Dấu vết thay đổi | Ai đổi, đổi gì, lý do, thời điểm ghi nhận | Điều tra sai khác hoặc sửa sai có kiểm soát |

Tên trường chỉ mang tính minh họa. Đội dự án cần thống nhất kiểu dữ liệu và nơi lưu sau khi chốt ý nghĩa, không lấy bảng này làm một mô hình vật lý bắt buộc.

### 3.2. Tính duy nhất nằm trong phạm vi, không chỉ ở cột mã

Trong cùng nguồn mã, đối tác, loại giao dịch và thời điểm, nếu `CARE` trỏ đồng thời đến hai đích mà không có tiêu chí phân biệt thì đó là ánh xạ mơ hồ. Không được tự chọn dòng cuối, dòng mới hơn hoặc biến thể có giới hạn cao hơn.

Ví dụ quy ước cho giao dịch đề nghị mới của đối tác B01:

| Mã ngoài | Khoảng áp dụng cho thời điểm tiếp nhận đề nghị mới | Đích đã duyệt |
|---|---|---|
| `CARE` | Từ 01/01/2027, trước 01/07/2027 | `V-STD40 / STD40-R1` |
| `CARE` | Từ 01/07/2027, trước 01/01/2028 | `V-BANK50 / BANK50-R1` |

Ở đây, các khoảng có biên trái được tính và biên phải không được tính, theo giờ Việt Nam trong dữ liệu giả định. Mốc 01/07 thuộc dòng thứ hai. Một hồ sơ đã báo phí trước 01/07 nhưng nộp sau đó phải theo quy tắc chuyển tiếp đã được phê duyệt; không tự suy rằng lúc báo phí hoặc lúc đồng bộ dữ liệu là mốc duy nhất.

Cần có kết quả rõ cho ít nhất bốn tình huống:

- Có đúng một đích phù hợp: tiếp tục kiểm tra điều kiện nghiệp vụ.
- Không có đích: báo chưa nhận diện được, không tự đổi sang sản phẩm mặc định.
- Có nhiều đích: chặn quyết định tự động bị ảnh hưởng và chuyển xác minh.
- Có đích nhưng giao dịch không được phép: xử lý đúng phạm vi giao dịch, không tự mở quyền.

### 3.3. Ánh xạ không thay cho kiểm tra đủ điều kiện

Tìm được `V-BANK50` không có nghĩa khách hàng đủ điều kiện tham gia. Sau bước nhận diện còn có thể phải kiểm tra người tham gia, phạm vi lãnh thổ, loại giao dịch, tổ hợp quyền lợi, kết quả thẩm định và các điều kiện cụ thể khác.

Cần tách hai câu hỏi:

1. **Dữ liệu này đang đề nghị cấu hình nào?** Đây là câu hỏi nhận diện và ánh xạ.
2. **Cấu hình đó có được áp dụng cho khách hàng và giao dịch này không?** Đây là câu hỏi nghiệp vụ, dựa trên tài liệu đã chốt.

Lỗi ở câu hỏi đầu là vấn đề nhận diện; lỗi ở câu hỏi sau có thể là không đủ điều kiện, thiếu chứng cứ hoặc cần phê duyệt. Gộp tất cả vào thông báo “mã sản phẩm sai” khiến người dùng không biết cần sửa dữ liệu hay xử lý nghiệp vụ.

## 4. Quản lý phiên bản xuyên suốt vòng đời hợp đồng

### 4.1. Có nhiều đồng hồ, không phải một ngày cập nhật duy nhất

| Mốc thời gian | Dùng để trả lời | Ví dụ sai nếu nhầm |
|---|---|---|
| Hiệu lực của bản ghi ánh xạ | Lúc nào mã ngoài được diễn giải theo đích này cho giao dịch đã chỉ rõ? | Dùng ngày cập nhật bảng mã để đổi cấu hình hợp đồng cũ |
| Cửa sổ chào bán | Khi nào chào bán được phép tiếp nhận giao dịch mới? | Dừng nhận hồ sơ quyền lợi vì đã hết thời gian bán |
| Ngày chấp thuận và phát hành | Cấu hình nào thực sự được ghi nhận cho khách hàng? | Coi báo phí chưa được chấp thuận là hợp đồng đã tham gia |
| Hiệu lực quyền lợi và sửa đổi | Quyền lợi thay đổi từ khi nào, cho người và phạm vi nào? | Nâng quyền lợi hồi tố chỉ vì có phụ lục mới |
| Ngày xảy ra sự kiện | Phiên bản nào và phạm vi nào cần đối chiếu để xét sự kiện? | Lấy cấu hình tại ngày nộp hồ sơ để tính sự kiện trước đó |
| Ngày tiếp nhận hoặc bổ sung | Hồ sơ được xử lý, bổ sung bằng chứng lúc nào? | Tạo khấu trừ mới cho cùng sự kiện vì nhận giấy tờ vào tháng sau |
| Ngày thực hiện thanh toán | Ai đang có căn cứ nhận tiền, lệnh nào đã thực hiện? | Dùng người nộp qua kênh mới làm người nhận tiền |

Đặc biệt, chọn đúng phiên bản tại ngày sự kiện không có nghĩa mọi loại bảo hiểm chỉ cần đúng một mốc thời gian. Với sản phẩm thật, phải kiểm tra định nghĩa sự kiện, thời hạn thông báo, thời điểm yêu cầu và các điều kiện liên quan. Bảng trên hướng dẫn tách mốc để không vô tình thay chúng bằng “ngày hiện tại”.

### 4.2. Giữ cấu hình đã phát hành, không chỉ giữ mã ngoài

Hồ sơ hợp đồng nên tái hiện được cấu hình đã được chấp thuận và các sửa đổi có hiệu lực. Trong mô hình giả định, dữ liệu tối thiểu gồm:

```text
Hợp đồng: HD-270615-01
Dòng chuẩn: P-HEALTH-01
Biến thể đã chấp thuận: V-STD40
Phiên bản quy tắc: STD40-R1
Kênh phân phối ban đầu: BANK
Đối tác ban đầu: B01
Mã ngoài đã nhận: CARE
Bản ghi ánh xạ tại phát hành: MAP-B01-01
Người được bảo hiểm: Lan
Kỳ bảo hiểm: 15/06/2027 đến hết 14/06/2028
Bản quyền lợi và các điều khoản riêng: có tham chiếu xác thực
Lịch sử sửa đổi: lưu riêng, có phạm vi và hiệu lực
```

Bản ghi `MAP-B01-01` giúp truy vết đầu vào. Căn cứ giải quyết quyền lợi vẫn là bộ hợp đồng, người tham gia, quyền lợi và lịch sử hiệu lực đã xác minh; không biến bảng mã thành văn bản quyết định quyền lợi mới.

Nếu dữ liệu cũ chỉ lưu `CARE`, cần quy trình khôi phục dựa trên hợp đồng và tài liệu nguồn. Không đoán biến thể từ cấu hình CARE đang bán để bù lỗ hổng dữ liệu.

### 4.3. Dừng bán không đồng nghĩa xóa sản phẩm

Một biến thể có thể ngừng nhận đề nghị mới mà vẫn có hợp đồng còn hiệu lực và nghĩa vụ cần giải quyết. Cần đặc tả riêng:

- Có tiếp tục báo phí không?
- Đề nghị đang xử lý được chuyển tiếp thế nào?
- Có được tái tục không, theo cấu hình và điều kiện nào?
- Ai tiếp tục nhận yêu cầu thay đổi và hồ sơ quyền lợi?
- Tài liệu, mã lịch sử và ánh xạ cũ phải được truy cập trong phạm vi nào?

EIOPA có nội dung riêng về theo dõi, rà soát sản phẩm và xem xét kênh phân phối trong quá trình quản trị sản phẩm. Bài vận dụng ý tưởng theo dõi vòng đời để xây câu hỏi phân tích, không coi nó là một quy tắc dừng bán cụ thể tại Việt Nam. [Nguồn: Product monitoring and review](https://www.eiopa.europa.eu/rulebook/idd-insurance-distribution-directive/article-2717_en).

## 5. Luồng xử lý mã từ giao dịch đến căn cứ quyết định

```mermaid
flowchart TD
    A["Nhận giao dịch và mã ngoài"] --> B["Xác định đối tác nguồn và loại giao dịch"]
    B --> C{"Hợp đồng đã phát hành?"}
    C -->|"Chưa"| D["Tra ánh xạ theo phạm vi và thời điểm đã chốt"]
    D --> E{"Đích duy nhất và được phép?"}
    E -->|"Chưa rõ"| F["Dừng phần quyết định bị ảnh hưởng và xác minh"]
    E -->|"Có"| G["Kiểm tra cấu hình và điều kiện tham gia"]
    G --> H["Ghi cấu hình được chấp thuận khi phát hành"]
    C -->|"Có"| I["Đọc bộ hợp đồng và lịch sử hiệu lực"]
    H --> I
    I --> J["Xác định người quyền lợi và ngày sự kiện"]
    J --> K["Kiểm tra bổ sung trùng và hạn mức dùng chung"]
    K --> L["Quyết định theo thẩm quyền và lưu căn cứ"]
    F --> B
```

Sơ đồ không yêu cầu mọi giao dịch thực tế phải đi qua cùng một hàng đợi. Nó thể hiện ranh giới: nhận diện mã cho bán mới khác với tra hợp đồng đã tồn tại; tính quyền lợi phải đọc căn cứ hợp đồng, không diễn giải lại cấu hình từ một mã quảng bá hiện tại.

Tại các điểm bàn giao, cần bảo toàn cả mã gốc và mã chuẩn. Nếu chỉ gửi mã chuẩn, khó điều tra sai lệch giữa đối tác và doanh nghiệp. Nếu chỉ gửi mã ngoài, bộ phận phục vụ phải tiếp tục đoán cấu hình. Khi chuyển dữ liệu sang hệ thống khác, hãy thống nhất thông tin nguồn, phiên bản và ngữ cảnh thời gian thay vì chỉ đồng ý rằng cả hai bên đều có cột `product_code`.

## 6. Ví dụ hoàn chỉnh: một mã CARE, hai thời kỳ bán, một hợp đồng cũ

### 6.1. Danh mục và quy tắc giả định

Doanh nghiệp giả định phân phối dòng `P-HEALTH-01` với các cấu hình sau. Các số tiền là **triệu đồng**; không có đồng chi trả trong bài toán.

| Biến thể và phiên bản | Chào bán theo giả định | Hạn mức năm theo người | Khấu trừ cùng sự kiện | Giới hạn cùng sự kiện |
|---|---|---:|---:|---:|
| `V-STD40 / STD40-R1` | Đại lý và B01 cho đề nghị thuộc thời kỳ đã chốt | 40 | 1 | 20 |
| `V-BANK50 / BANK50-R1` | B01 cho đề nghị mới từ 01/07/2027 | 50 | 1 | 25 |
| `V-PLUS60 / PLUS60-R1` | Chào bán trực tiếp riêng | 60 | 1 | 30 |

Bộ quy tắc giả định còn nêu:

1. Điều trị nội trú và phẫu thuật của cùng người được bảo hiểm trong cùng kỳ cùng sử dụng một hạn mức năm; không cấp hạn mức mới theo mã hồ sơ, mã ngoài hay kênh gửi.
2. Chi phí đã được xác minh thuộc cùng một sự kiện được cộng dồn, trừ khấu trừ **một lần cho sự kiện**, rồi áp giới hạn sự kiện và hạn mức năm còn phân bổ được.
3. Đợt chứng từ bổ sung phải được kiểm chứng liên quan và chưa sử dụng; bản gửi lại không làm tăng chi phí.
4. Khoản được duyệt bổ sung bằng tổng quyền lợi có thể phân bổ cho hồ sơ sau tính lại, trừ phần đã chi cho chính hồ sơ đó, không âm.
5. Khi có nhiều hồ sơ cạnh tranh cùng phần hạn mức, dùng thứ tự phân bổ đã được phê duyệt cho sản phẩm; giữ chỗ và chuyển sang đã chi phải bảo toàn tổng sử dụng, không tính hai lần.
6. Đổi chào bán cho đề nghị mới không tự thay đổi hợp đồng đã phát hành. Không có sửa đổi nào làm đổi cấu hình `HD-270615-01` trong tình huống này.

Đây là điều kiện tự đặt của bài, không trích từ sản phẩm thật trong tài liệu tham khảo.

### 6.2. Mã theo kênh và dữ kiện hợp đồng

| Nguồn | Mã ngoài | Loại giao dịch và thời kỳ | Đích |
|---|---|---|---|
| B01 | `CARE` | Đề nghị mới từ 01/01 đến trước 01/07/2027 | `V-STD40 / STD40-R1` |
| B01 | `CARE` | Đề nghị mới từ 01/07 đến trước 01/01/2028 | `V-BANK50 / BANK50-R1` |
| Đại lý A01 | `A40` | Chào bán được duyệt trong năm 2027 | `V-STD40 / STD40-R1` |
| Trực tiếp | `WEB60` | Chào bán riêng trong năm 2027 | `V-PLUS60 / PLUS60-R1` |

B01 đổi tên hiển thị từ “CARE” sang “CARE Mỗi ngày” ngày 01/08/2027. Trong bài, đây chỉ là đổi nhãn chào bán; nó không tạo thêm một biến thể hay sửa đổi quyền lợi.

Hùng là **bên mua**, Lan là **người được bảo hiểm** trong hợp đồng `HD-270615-01`, được phát hành qua B01 ngày 15/06/2027. Cấu hình đã chấp thuận là `V-STD40 / STD40-R1`. Với khoản hoàn trả chi phí đang xét, bộ hợp đồng giả định xác định Lan là người nhận; Hùng được phép nộp hồ sơ nhưng không vì vậy tự trở thành người nhận tiền. Bình được chỉ định cho một quyền lợi tử vong khác, không tự nhận khoản hoàn trả chi phí này.

### 6.3. Sự kiện cũ được nộp qua kênh mới

Lan có sự kiện ngày **25/06/2027**, chi phí hợp lệ ban đầu **18**. Hồ sơ `HS-L01` được nhận ngày **10/07/2027**. Các hồ sơ khác của Lan trong cùng kỳ đã chi **15**, không có giữ chỗ khác tại lần xét đầu. Người nhận, phạm vi và các điều kiện khác đã được xác minh theo đề bài.

Hùng nộp dữ liệu qua website. Cổng này được phép tiếp nhận hồ sơ của hợp đồng tồn tại trong giả định, dù `WEB60` là mã đang dùng để bán cấu hình khác. Vì vậy:

- Kênh nộp là website, nhưng cấu hình hợp đồng vẫn là STD40.
- CARE của B01 đang bán BANK50 cho đề nghị mới, nhưng hồ sơ không phải đề nghị mua mới.
- Sự kiện 25/06 được xét theo phiên bản STD40-R1 đã xác minh của hợp đồng; không dùng giới hạn năm 50 hoặc 60.
- Bên nộp là Hùng, người được bảo hiểm và người nhận khoản hoàn trả này là Lan; không trộn với chỉ định Bình cho quyền lợi khác.

Tính lần đầu:

```text
Chi phí hợp lệ sau khấu trừ = max(18 - 1, 0) = 17
Giới hạn cùng sự kiện = 20
Hạn mức còn lại trước HS-L01 = 40 - 15 = 25
Số tiền duyệt HS-L01 = min(17, 20, 25) = 17
```

Giả sử 17 đã được thanh toán đúng. Tổng đã sử dụng hạn mức năm là **15 + 17 = 32**, còn **8**. Khoản 17 phải gắn với người nhận và lệnh thanh toán cụ thể; kết quả phê duyệt không tự chứng minh tiền đã được chuyển.

### 6.4. Bổ sung sau ngày đổi tên không tạo hạn mức mới

Ngày 05/08, Lan nộp thêm chứng từ chi phí **8** cho đúng sự kiện 25/06, đã được kiểm chứng chưa tính trước đó. Trong **nhánh A**, chưa có hồ sơ khác chiếm phần hạn mức còn lại.

```text
Tổng chi phí hợp lệ của sự kiện = 18 + 8 = 26
Tổng sau khấu trừ một lần = max(26 - 1, 0) = 25
Giới hạn cùng sự kiện của STD40-R1 = 20
Hạn mức dành được cho toàn bộ HS-L01 = 40 - 15 = 25
Tổng quyền lợi HS-L01 sau bổ sung = min(25, 20, 25) = 20
Đã chi cho chính HS-L01 = 17
Khoản chi thêm = max(20 - 17, 0) = 3
Tổng sử dụng năm sau bổ sung = 15 + 17 + 3 = 35
Phần còn lại = 40 - 35 = 5
```

Không tính thêm một khấu trừ cho đợt giấy tờ mới. Không coi tên “CARE Mỗi ngày” là nguồn tạo hạn mức 50. Cũng không lấy số còn lại 8 làm trần **tổng** HS-L01 rồi trừ tiếp 17 đã chi; đó là tính phần đã chi của chính hồ sơ hai lần.

### 6.5. Yêu cầu trùng và hồ sơ độc lập phải tách nhau

**Bản gửi lại cùng chứng từ:** nếu một nhân viên B01 cũng gửi bộ chứng từ đã nộp trên website, phải xác minh quan hệ với hợp đồng, người, sự kiện, số chứng từ và lịch sử đã dùng. Mã yêu cầu của hai kênh có thể khác nhau nhưng không tạo hai quyền lợi. Sau xác nhận trùng, gắn dấu vết vào hồ sơ gốc, không cộng lại chi phí hoặc tạo khoản chi mới.

Không được chỉ so tên tập tin hoặc số yêu cầu do kênh tự sinh. Ngược lại, hai hồ sơ cùng hợp đồng chưa chắc là trùng: chúng có thể là hai sự kiện hoặc hai phần chứng từ thật sự khác nhau. Kiểm tra trùng là quyết định dựa trên dữ kiện, không phải xóa mọi lần gửi lặp một trường mã.

**Nhánh B độc lập với nhánh A:** sau lần chi 17 nhưng **trước** khi xét bổ sung, hồ sơ `HS-L02` thuộc sự kiện khác đã được xác minh và được giữ chỗ **6** trong cùng hạn mức năm. Đề bài giả định thứ tự này đã được phê duyệt hợp lệ. Số có thể cấp thêm cho HS-L01 là:

```text
Đã chi hồ sơ khác trước đó = 15
Đã chi HS-L01 = 17
Đang giữ cho HS-L02 = 6
Khả dụng chưa phân bổ = 40 - 15 - 17 - 6 = 2
Nhu cầu bổ sung HS-L01 trước xét hạn mức chung = 20 - 17 = 3
Cấp thêm HS-L01 = min(3, 2) = 2
Phần HS-L01 chưa được cấp trong nhánh này = 1
Tổng: đã chi 15 + 17 + 2, đang giữ 6 = 40
```

Nếu 6 của HS-L02 chuyển sang đã chi, phải bỏ đúng phần giữ chỗ tương ứng; tổng sử dụng vẫn 40, không phải 46. Nếu quyết định HS-L02 thay đổi, việc giải phóng và phân bổ lại thực hiện theo quy tắc đã chốt, không tự hứa rằng phần chưa được cấp của HS-L01 chắc chắn sẽ được trả.

Trong một thứ tự giả định khác, nếu nhánh A đã cấp đủ 3 trước, còn 5 thì HS-L02 chỉ có thể được giữ 5 trong khi nhu cầu là 6. Hai kết quả khác nhau do thứ tự phân bổ, **không phải do mã ngân hàng và mã website cấp hai sổ hạn mức khác nhau**. Các nhánh không được cộng dồn vào cùng một lịch sử.

### 6.6. Đầu ra phân tích cần bàn giao

Một bộ đầu ra có thể gồm:

| Thành phần | Nội dung tối thiểu cho tình huống |
|---|---|
| Danh mục chuẩn | P-HEALTH-01 và ba biến thể với khác biệt đã xác minh |
| Ánh xạ ngoài | B01/CARE theo hai thời kỳ đề nghị mới; A01/A40; trực tiếp/WEB60 |
| Cấu hình hợp đồng | HD-270615-01 gắn STD40-R1, người Lan và kỳ đã chốt |
| Bảng giao dịch | Bán mới, tiếp nhận hồ sơ tồn tại và tái tục có phạm vi riêng |
| Bản ghi quyết định | Ngày sự kiện, phiên bản, căn cứ tính, khấu trừ, giới hạn và người nhận |
| Liên kết hồ sơ | HS-L01, các chứng từ bổ sung hoặc trùng, HS-L02 độc lập |
| Sổ hạn mức | Cùng khóa hợp đồng/người/nhóm quyền lợi/kỳ theo quy tắc đã chốt, không chứa mã kênh như một cách tự tách quỹ |
| Điểm còn cần xác nhận | Quy tắc chuyển tiếp, thẩm quyền, thứ tự phân bổ và xử lý thay đổi giữ chỗ |

Bốn điểm thiết kế rút ra là: giữ ổn định đối tượng chuẩn; quản lý mã ngoài trong đúng phạm vi; lưu cấu hình thực sự được chấp thuận; và không để chuyển kênh hoặc đổi nhãn làm thay đổi quyền lợi hay tạo tiền mới.

### 6.7. Bộ tiêu chí nghiệm thu đầu-cuối

Bảng dưới là sản phẩm đặc tả đề xuất cho đúng bộ dữ kiện đã chốt ở mục 6.1–6.5. Người kiểm thử cần nhìn được cả kết quả nghiệp vụ lẫn dấu vết nguồn, không chỉ thông báo nhận dữ liệu thành công. Các số tiền vẫn là triệu đồng. Hai nhánh A và B có cùng điểm xuất phát sau lần chi đầu nhưng là hai lịch sử độc lập; không chạy nối chúng để tính một số dư duy nhất.

| Mã | Cho trước — Given | Khi — When | Kết quả và bằng chứng đạt — Then |
|---|---|---|---|
| AC-01 | Hai khoảng ánh xạ B01/CARE cho đề nghị mới đã được phê duyệt, lấy thời điểm tiếp nhận theo giờ Việt Nam như bảng 6.2 | Nhận riêng hai đề nghị lúc 23:59 ngày 30/06 và 00:00 ngày 01/07/2027 | Đề nghị trước mốc nhận diện STD40-R1; đề nghị đúng mốc nhận diện BANK50-R1. Mỗi kết quả lưu mã gốc, nguồn B01, loại giao dịch, mốc thời gian và bản ghi ánh xạ; nhận diện đúng chưa thay cho thẩm định hay phát hành |
| AC-02 | Một bản ghi thử có hai đích cùng hiệu lực cho cùng nguồn, mã, giao dịch và thời điểm; chưa có tiêu chí tách đích | Hệ thống xử lý đầu vào thuộc phần chồng lấn | Giữ nguyên đầu vào, ghi lỗi nhận diện mơ hồ và chuyển xác minh phần quyết định bị ảnh hưởng; không chọn dòng cuối, cấu hình cao hơn hay sản phẩm mặc định |
| AC-03 | HD-270615-01 đã phát hành với STD40-R1; sự kiện của Lan ngày 25/06; không có sửa đổi áp dụng cho sự kiện | Hùng gửi HS-L01 qua website ngày 10/07, lúc CARE mới bán BANK50 và website chào WEB60 | Đọc bộ hợp đồng cũ, dùng hạn mức năm 40, giới hạn sự kiện 20 và khấu trừ 1. Lưu riêng BANK/B01 là nguồn phân phối ban đầu và website là nơi tiếp nhận; không viết lại cấu hình hợp đồng thành BANK50 hoặc PLUS60 |
| AC-04 | Bộ hợp đồng đã xác minh Hùng là bên mua/người nộp, Lan là người được bảo hiểm và nhận khoản hoàn trả, Bình chỉ được chỉ định cho quyền lợi tử vong khác | Kiểm tra vai trò trước quyết định và thanh toán HS-L01 | Gắn đúng từng vai trò với quyền lợi đang xét; khoản hoàn trả chuyển tới Lan theo hồ sơ nhận tiền đã xác minh. Việc Hùng nộp hoặc B01 gửi lại dữ liệu không tự cấp quyền nhận khoản tiền này |
| AC-05 | HS-L01 có chi phí hợp lệ 18; hồ sơ khác đã chi 15; không có giữ chỗ khác; đủ điều kiện xét và đúng người nhận | Phê duyệt rồi thực hiện lần chi đầu theo thẩm quyền | Số tiền là min(18 − 1, 20, 40 − 15) = 17. Sau thanh toán, đã chi tổng cộng 32, còn 8; truy được bản tính, quyết định và kết quả thanh toán, không coi phê duyệt là bằng chứng đã chuyển tiền |
| AC-06 | Nhánh A: 17 đã chi cho HS-L01; bổ sung 8 chi phí mới hợp lệ cùng sự kiện; chưa có hồ sơ khác dùng 8 còn lại | Tính lại sau ngày đổi nhãn 01/08 | Tổng quyền lợi HS-L01 là 20, chi thêm 3; tổng đã sử dụng năm 35, còn 5. Chỉ một khấu trừ cho sự kiện; không dùng nhãn mới để cấp hạn mức mới, không trừ khoản 17 của chính hồ sơ hai lần |
| AC-07 | Bộ chứng từ đã dùng của HS-L01 được B01 gửi lại dưới mã yêu cầu khác; sau đối chiếu xác nhận đúng là bản trùng | Tiếp nhận lần gửi lại xuyên kênh | Lưu liên kết với hồ sơ/chứng từ gốc và kết quả xác minh, không tăng chi phí, khấu trừ, quyền lợi hay tạo thanh toán mới. Nếu chưa đủ chứng cứ xác nhận trùng, giữ trạng thái cần xác minh thay vì tự loại bỏ hoặc tự cộng tiền |
| AC-08 | Nhánh B độc lập: các khoản đã chi là 15 và 17; HS-L02 giữ chỗ 6 theo thứ tự đã chốt; HS-L01 còn nhu cầu bổ sung 3 | Phê duyệt và trả thêm cho HS-L01 rồi chuyển đủ khoản giữ của HS-L02 sang đã chi | HS-L01 được cấp và trả thêm 2, còn 1 chưa được cấp; trước chuyển giữ chỗ, đã chi 34 và giữ 6, tổng 40. Sau HS-L02 trả 6, đã chi 40 và giữ 0. Không nhân quỹ theo mã kênh, không tính cùng 6 vào cả giữ chỗ và đã chi; lưu căn cứ thứ tự phân bổ |

AC-02 là phép thử dữ liệu lỗi riêng, không sửa hai khoảng hợp lệ của AC-01. AC-07 không mặc định mọi lần gửi cùng hợp đồng là trùng. Với AC-06 và AC-08, mỗi ca khởi tạo lại sổ hạn mức theo dòng Given tương ứng; kết quả được cấp phải tiếp tục đi qua phê duyệt, xác minh người nhận và thanh toán theo quy trình, không tự biến phần chưa được cấp thành cam kết chắc chắn sẽ chi sau này.

## 7. Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa trong đặc tả |
|---|---|---|
| Dùng mã ngoài làm khóa duy nhất toàn hệ thống | Mã của hai đối tác đè hoặc trỏ nhầm nhau | Ghi rõ nguồn, đối tác, hệ thống và phạm vi áp dụng |
| Nhét quyền lợi vào tên mã rồi suy ngược bằng cắt chuỗi | Đổi cách đặt tên làm sai diễn giải hợp đồng | Tra cấu hình chuẩn và tài liệu đã chấp thuận, không lấy cấu trúc chuỗi làm căn cứ duy nhất |
| Mỗi tên thương mại tạo một biến thể bảo hiểm | Danh mục phân mảnh, báo cáo không so sánh được | Đối chiếu nội dung; quản lý nhãn riêng nếu không có thay đổi cấu hình |
| Cùng tên sản phẩm thì gom chung mọi kênh | Mất khác biệt thực sự về quyền lợi hoặc điều kiện | Dùng bảng so sánh có căn cứ trước khi quyết định hợp nhất |
| Tra ánh xạ hiện hành cho hợp đồng cũ | Nâng/hạ quyền lợi không có sửa đổi hợp lệ | Giữ bản cấu hình phát hành và lịch sử hiệu lực |
| Dừng bán rồi xóa ánh xạ, tài liệu cũ | Không giải thích được hồ sơ còn tồn tại | Tách đóng bán mới khỏi phục vụ nghĩa vụ và lưu lịch sử |
| Ánh xạ có hai đích thì lấy dòng mới nhất | Tự quyết một quyền lợi chưa có căn cứ | Bắt mơ hồ, chặn phần quyết định tự động và xác minh đúng nguồn |
| Nhầm kênh nộp với kênh phân phối ban đầu | Chọn sai biến thể hoặc giới hạn | Lưu hai thuộc tính, tách điều kiện tiếp nhận khỏi quyền lợi |
| Tạo hồ sơ mới theo mã yêu cầu mỗi kênh | Chi phí, khấu trừ hoặc thanh toán bị lặp | Liên kết về hợp đồng/người/sự kiện/chứng từ và lịch sử sử dụng |
| Tách hạn mức theo alias hoặc kênh | Một người được cấp vượt quỹ chung | Xác định khóa hạn mức theo điều khoản, kiểm tra trên toàn bộ hồ sơ liên quan |
| Nhầm người nộp hồ sơ với người nhận | Thanh toán sai người hoặc sai quyền lợi | Xác minh vai trò, chỉ định và đại diện theo khoản tiền cụ thể |
| Đổi cấu hình hệ thống trước khi chốt chuyển tiếp | Hồ sơ đang xử lý bị đổi đích giữa chừng | Chốt mốc, giao dịch, tài liệu và thẩm quyền trước phát hành thay đổi |

Không khắc phục các lỗi này bằng một bảng đổi mã đơn thuần. Vấn đề cốt lõi là quan hệ giữa nhận diện, cấu hình, hiệu lực và quyền quyết định của từng bên.

## 8. Bài thực hành

Mỗi bài là một ca độc lập. Không cộng dữ kiện hoặc hạn mức giữa các bài. Đơn vị tiền trong Bài 3 và Bài 4 là triệu đồng.

### Bài 1: Phân loại yêu cầu đổi mã

Đối tác B02 gửi bốn yêu cầu:

1. Đổi nhãn hiển thị của cấu hình không đổi từ “Bảo vệ A” sang “Bảo vệ A Plus”.
2. Giữ mã ngoài `A1` nhưng từ tháng 7 muốn bán cấu hình có giới hạn năm khác cho đề nghị mới.
3. Bổ sung mã `A2` để chuyển dữ liệu cùng cấu hình đang bán, không đổi quyền lợi hoặc điều kiện.
4. Cho phép dùng mã đang bán để tìm lại mọi hợp đồng cũ mà không giữ phiên bản phát hành.

Với từng yêu cầu, xác định lớp dữ liệu chịu tác động, căn cứ cần lấy và việc không được tự suy ra. Không cần thiết kế cơ sở dữ liệu vật lý.

### Bài 2: Xử lý ánh xạ mơ hồ tại mốc chuyển đổi

Có hai dòng ánh xạ của B03 cho mã `SAFE`, cùng loại đề nghị mới và cùng hệ thống nguồn:

- Dòng M1 ghi “đến hết 30/06/2027”, đích V-A.
- Dòng M2 ghi “từ 30/06/2027”, đích V-B.

Một đề nghị được nhận lúc 15:00 ngày 30/06/2027 theo giờ Việt Nam. Chưa có quy tắc chuyển tiếp nào khác. Hãy nêu lỗi, kết quả xử lý phù hợp, câu hỏi cần xác nhận và cách biểu diễn khoảng sau khi được chốt. Không tự chọn V-A hoặc V-B.

### Bài 3: Tính bổ sung cho hợp đồng cũ

Một hợp đồng giả định đã chấp thuận cấu hình OLD: hạn mức năm **30**, khấu trừ **1 cho cùng sự kiện**, giới hạn sự kiện **15**. Sự kiện 10/05 thuộc OLD theo bộ hợp đồng đã xác minh; mã ngoài tại ngày nộp 05/07 đang bán NEW với hạn mức 50, nhưng không có sửa đổi áp dụng cho sự kiện này.

Các điều kiện phạm vi và người nhận đã được xác minh. Hồ sơ khác cùng quỹ đã chi **12**, không có giữ chỗ. Chi phí ban đầu hợp lệ **13**, đã được thanh toán đúng. Sau đó có thêm **6** chi phí mới hợp lệ cho cùng sự kiện; chưa có hồ sơ khác sử dụng quỹ giữa hai lần xét.

Tính lần đầu, tổng quyền lợi sau bổ sung, phần trả thêm và tổng sử dụng năm. Giải thích vì sao không dùng NEW hoặc khấu trừ hai lần.

### Bài 4: Kiểm tra trùng xuyên kênh và quỹ dùng chung

Một hợp đồng có quỹ chung 40 theo người/kỳ. Đã chi các hồ sơ khác 15 và hồ sơ H1 là 17. H2 độc lập đang giữ chỗ 6. H1 có nhu cầu bổ sung 3 theo tính toán quyền lợi, đã xác minh chưa cộng chứng từ này trước đó.

- Tính phần còn có thể cấp thêm cho H1 và phần chưa được cấp trong trạng thái đã nêu.
- Nếu hồ sơ H1 và cùng chứng từ được B01 gửi lại dưới mã khác, chỉ ra cần kiểm tra gì và điều gì không được tăng.
- Nếu H2 chuyển giữ chỗ sang đã chi, mô tả thay đổi hai loại số dư và kiểm tra tổng.
- Nếu chưa có căn cứ xác định một lần gửi là trùng, nêu cách xử lý thay vì tự bỏ hồ sơ hoặc tự tạo khoản chi.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Yêu cầu | Cách phân tích | Căn cứ và giới hạn kết luận |
|---|---|---|
| 1 | Nhãn thương mại hoặc thông tin chào bán | Xác nhận quyền lợi/điều kiện không đổi; không suy chữ Plus là tăng bảo vệ |
| 2 | Cấu hình khác và ánh xạ có hiệu lực cho đề nghị mới | Cần phê duyệt cấu hình, tài liệu và mốc chuyển tiếp; không nâng quyền lợi hợp đồng cũ |
| 3 | Ánh xạ mã ngoài tới cấu hình đã có | Cần phạm vi B02, giao dịch, thời gian và tiêu chí tính duy nhất; không nhất thiết tạo biến thể mới |
| 4 | Đề nghị không bảo toàn căn cứ lịch sử | Phải giữ hoặc khôi phục cấu hình hợp đồng bằng tài liệu xác thực; mã bán hiện tại không thay thế dữ liệu phát hành |

**Bài 2**

Ngày 30/06 nằm trong cả hai cách diễn đạt, nên ánh xạ có thể có hai đích cho cùng phạm vi. Không chọn theo thứ tự dòng hoặc giới hạn quyền lợi. Ghi kết quả chưa nhận diện duy nhất, bảo toàn đề nghị và đầu vào, dừng quyết định tự động bị ảnh hưởng, chuyển chủ sở hữu danh mục và người có thẩm quyền xác nhận.

Cần chốt đúng ngày/giờ cắt chuyển, múi giờ, mốc giao dịch được dùng, xử lý đề nghị đang dở và phạm vi của mỗi đích. Sau khi được chốt, có thể biểu diễn bằng các khoảng biên trái có tính, biên phải không tính. Ví dụ **chỉ nếu người có thẩm quyền xác nhận cắt vào 01/07** thì M1 kết thúc trước 01/07 và M2 bắt đầu đúng 01/07. Đây không phải đáp án mặc định cho dữ kiện đang mơ hồ.

**Bài 3**

```text
Trước hồ sơ: quỹ còn = 30 - 12 = 18
Lần đầu = min(max(13 - 1, 0), 15, 18) = 12
Tổng chi phí sau bổ sung = 13 + 6 = 19
Tổng quyền lợi = min(max(19 - 1, 0), 15, 30 - 12) = 15
Đã chi cho chính hồ sơ = 12
Trả thêm = 15 - 12 = 3
Tổng sử dụng năm = 12 (hồ sơ khác) + 12 + 3 = 27
Quỹ còn = 3
```

Phần 12 của hồ sơ khác và phần 12 đã trả cho hồ sơ đang xét là hai khoản khác nhau dù cùng số tiền. OLD là cấu hình đã xác minh cho sự kiện; NEW chỉ là chào bán hiện hành, không có sửa đổi áp dụng. Khấu trừ có đơn vị sự kiện, không phải lần nhận chứng từ.

**Bài 4**

Khả dụng chưa phân bổ là `40 - 15 - 17 - 6 = 2`. H1 được cấp thêm tối đa 2 trong trạng thái này, còn 1 nhu cầu chưa được cấp. Nếu 2 được trả, đã chi là 34 và đang giữ 6; tổng 40.

Lần gửi lại cần đối chiếu hợp đồng, người, sự kiện, số chứng từ, nội dung và lịch sử sử dụng; mã kênh khác không làm phát sinh chi phí hay hạn mức mới. Nếu xác nhận trùng, giữ dấu vết liên kết và không tạo lần thanh toán khác. Nếu chưa xác nhận, tiếp tục xác minh theo quy trình, không vừa tính tiền vừa để mở nghi vấn trùng.

Khi H2 chuyển đủ 6 sang đã chi, giảm giữ chỗ từ 6 xuống 0, tăng đã chi từ 34 lên 40; tổng vẫn 40. Không để cả 6 giữ chỗ và 6 đã chi cùng tính vào sử dụng. Nếu khoản bổ sung H1 chưa thực hiện, cần phân biệt đã duyệt/giữ chỗ/đã chi và vẫn kiểm soát toàn bộ tổng phân bổ, không chỉ nhìn số tiền chuyển ngân hàng.

</details>

## 9. Câu hỏi tự kiểm tra

1. Hai đối tác cùng dùng mã CARE có chứng minh cùng một sản phẩm hay không? Thiếu những phạm vi nào để nhận diện?
2. Một biến thể xuất hiện qua hai kênh có nhất thiết cần hai bộ quy tắc quyền lợi khác nhau không?
3. Vì sao ngày nộp hồ sơ quyền lợi không được tự dùng để tra cấu hình đang bán?
4. Dừng bán một mã ngoài có làm mất khả năng phục vụ hợp đồng đã phát hành không? Cần tách những trạng thái nào?
5. Khác biệt giữa hồ sơ bổ sung, yêu cầu trùng và hồ sơ độc lập cạnh tranh cùng hạn mức là gì?
6. Vì sao mã chuẩn hợp lệ vẫn chưa đủ để kết luận hồ sơ được trả tiền và trả cho ai?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Không. Cần nguồn sở hữu mã, hệ thống/môi trường, đối tác, loại giao dịch, phạm vi phân phối và thời điểm. Chỉ sau khi tra đích duy nhất và đối chiếu cấu hình mới biết quan hệ giữa hai mã.
2. Không nhất thiết. Cùng cấu hình được phê duyệt có thể có nhiều chào bán và alias; ngược lại, khác biệt quyền lợi thực sự phải được thể hiện rõ. Không suy từ tên kênh mà bỏ bảng đối chiếu nội dung.
3. Hồ sơ phục vụ hợp đồng đã có, không phải một đề nghị mua mới. Phải đọc bộ hợp đồng và sửa đổi có hiệu lực cho sự kiện; ngày tiếp nhận chỉ là một mốc vận hành, không tự tạo thay đổi quyền lợi.
4. Không tự động. Cần tách cửa sổ bán mới, đề nghị chuyển tiếp, tái tục, phục vụ hợp đồng, giải quyết nghĩa vụ và lưu lịch sử. Từng giao dịch có điều kiện, thẩm quyền và căn cứ riêng; không suy rằng mọi giao dịch đều mở hoặc đều đóng.
5. Bổ sung thêm dữ kiện được xác minh cho hồ sơ/sự kiện; trùng là lần gửi hoặc chứng từ đã được sử dụng bị nhận lại; hồ sơ độc lập có căn cứ riêng nhưng có thể dùng cùng quỹ. Cần kiểm chứng quan hệ và quy tắc theo từng sản phẩm, không chỉ dựa vào mã hồ sơ hoặc kênh.
6. Mã chuẩn chỉ nhận diện cấu hình. Còn phải kiểm tra người được bảo hiểm, hiệu lực, phạm vi, bằng chứng, loại trừ, cách tính, giới hạn, sử dụng hạn mức và thẩm quyền. Người nộp, bên mua, người được bảo hiểm, người thụ hưởng và người nhận khoản tiền cụ thể không mặc nhiên là một người.

</details>

## 10. Checklist rà soát đặc tả mã và biến thể

- [ ] Mỗi loại mã được gắn với đúng đối tượng và có định nghĩa nghiệp vụ.
- [ ] Đã tách dòng chuẩn, biến thể, phiên bản quy tắc, chào bán và mã ngoài.
- [ ] Có bảng so sánh khác biệt theo kênh trước khi kết luận cần biến thể mới.
- [ ] Mã ngoài có nguồn, hệ thống, đối tác và phạm vi giao dịch rõ ràng.
- [ ] Khoảng hiệu lực có quy ước biên, mốc giao dịch và múi giờ đã được chốt.
- [ ] Không có ánh xạ trùng đích mơ hồ hoặc cơ chế tự chọn sản phẩm mặc định.
- [ ] Đã tách nhận diện mã khỏi kiểm tra đủ điều kiện và thẩm quyền hành động.
- [ ] Cấu hình đã phát hành có thể tái hiện từ hợp đồng và lịch sử sửa đổi.
- [ ] Đã phân biệt kênh phân phối ban đầu với kênh tiếp nhận hiện tại.
- [ ] Dừng bán không làm mất tài liệu và đường phục vụ nghĩa vụ tồn tại.
- [ ] Bổ sung, trùng và hồ sơ độc lập được phân loại theo bằng chứng đã xác minh.
- [ ] Hạn mức dùng chung không bị nhân lên theo alias, kênh hoặc mã yêu cầu.
- [ ] Vai trò người nộp, người được bảo hiểm và người nhận được kiểm tra riêng.
- [ ] Các ca cắt chuyển, ánh xạ mơ hồ và quỹ cạnh tranh có kết quả kỳ vọng rõ.

## 11. Ghi nhớ

Quản lý mã theo kênh là quản lý mối liên hệ có phạm vi và thời gian giữa cách bán, cấu hình chuẩn và cam kết đã chấp thuận. Mã là điểm vào để tìm đúng dữ liệu, không phải một cách viết lại quyền lợi hợp đồng.

Khi đi từ bán mới sang phục vụ, hãy chuyển điểm tựa từ chào bán hiện hành sang bộ hợp đồng đã xác minh. Giữ đủ dấu vết để giải thích vì sao một mã cũ vẫn được phục vụ, vì sao một mã mới không áp dụng cho sự kiện cũ và vì sao nhiều kênh vẫn phải cùng nhìn một hạn mức.

## Tài liệu tham khảo

Ba nguồn chính thức dưới đây đã được mở đối chiếu ngày 17/12/2026. Các nguồn hỗ trợ góc nhìn quản trị sản phẩm, phân phối và vòng đời; không quy định các mã, cấu hình, phép tính hoặc quy ước ánh xạ tự đặt trong bài. Các nội dung EIOPA thuộc bối cảnh EU, không được dùng thay luật hoặc hợp đồng Việt Nam.

1. [EIOPA — Product distribution arrangements, Article 10](https://www.eiopa.europa.eu/rulebook/idd-insurance-distribution-directive/article-2720_en): thông tin sản phẩm và trách nhiệm trong sắp xếp phân phối, dùng làm tham chiếu khi đặt câu hỏi về phạm vi thông tin giữa các bên.
2. [EIOPA — Product monitoring and review, Article 7](https://www.eiopa.europa.eu/rulebook/idd-insurance-distribution-directive/article-2717_en): theo dõi, rà soát sản phẩm và các kênh liên quan trong vòng đời, không phải quy tắc tự động đổi hợp đồng cũ.
3. [IAIS — Application Paper on fair treatment of a wide range of consumers, thông báo công bố](https://www.iais.org/2025/07/iais-publishes-application-paper-on-fair-treatment-of-a-wide-range-of-consumers/): góc nhìn đối xử công bằng xuyên suốt thiết kế, phân phối và phục vụ, dùng để tránh xem bảng mã chỉ là nhu cầu báo cáo nội bộ.
