# Lựa chọn chiến lược phát hành theo rủi ro và mức độ sẵn sàng

> **Trọng tâm bài học:** Chọn chiến lược phát hành bằng cách nối rủi ro, mức sẵn sàng và bằng chứng cần học với một phạm vi người dùng cụ thể. **Nguyên tắc cốt lõi:** Chỉ mở rộng khi điều kiện đã thống nhất được đáp ứng; nhóm nhỏ, nhãn beta hay nút tắt không thay thế điều kiện an toàn và khả năng khắc phục hậu quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt việc triển khai phần mềm, mở quyền sử dụng và truyền thông ra mắt.
- Đánh giá rủi ro theo hậu quả, phạm vi ảnh hưởng, khả năng phát hiện và phục hồi.
- Chọn giữa thử nghiệm nội bộ, alpha/beta, pilot, mở theo đợt, phát hành rộng hoặc chuyển đổi bắt buộc.
- Thiết lập điều kiện được mở, được mở rộng, phải giữ nguyên và phải dừng.
- Giải thích lựa chọn với các bên liên quan bằng bằng chứng thay vì bằng áp lực lịch ra mắt.

Một tính năng đã hoàn thành không có nghĩa là nên mở ngay cho mọi người dùng. Nhóm còn phải quyết định ai được dùng trước, phạm vi nào được phép thay đổi, cần học điều gì và sẽ làm gì nếu kết quả xấu hơn dự kiến. Đây là quyết định sản phẩm, không chỉ là lựa chọn kỹ thuật triển khai.

Trong quản lý sản phẩm, chiến lược phát hành nối ba việc với nhau: giả thuyết về giá trị cho người dùng, mức độ rủi ro có thể chấp nhận và năng lực vận hành thực tế. Một kế hoạch tốt vừa tạo cơ hội kiểm chứng giả thuyết, vừa giới hạn hậu quả khi giả thuyết hoặc cách triển khai sai.

## 1. Tách ba quyết định thường bị gộp thành một

### Triển khai, phát hành và ra mắt

| Quyết định | Câu hỏi chính | Ví dụ |
|---|---|---|
| Triển khai phần mềm | Mã và cấu hình đã có trong môi trường vận hành chưa? | Đưa phiên bản mới lên hệ thống nhưng chưa mở tính năng |
| Phát hành cho người dùng | Ai có thể sử dụng khả năng mới, từ khi nào? | Mở quyền dùng cho một số tổ chức được chọn |
| Truyền thông ra mắt | Khi nào và bằng cách nào thị trường biết đến sản phẩm? | Gửi email, giới thiệu trong ứng dụng, tổ chức sự kiện |

Ba quyết định có thể diễn ra vào các thời điểm khác nhau. Nhóm có thể triển khai trước, cho một nhóm nhỏ dùng thật, rồi mới truyền thông rộng khi đã kiểm chứng khả năng đáp ứng nhu cầu. Ngược lại, một thông báo sớm có thể tạo kỳ vọng vượt xa phạm vi sử dụng thực tế.

Vì vậy, câu hỏi không chỉ là “Có kịp ngày ra mắt không?” mà còn là:

> Chúng ta sẵn sàng đưa trải nghiệm nào, đến nhóm người dùng nào, với lời hứa nào và cơ chế bảo vệ nào?

### Chiến lược phát hành không đồng nghĩa với một nhãn duy nhất

Một kế hoạch có thể kết hợp nhiều cơ chế:

- **Pilot** với vài khách hàng để kiểm chứng quy trình làm việc trọn vẹn.
- **Mời tham gia beta** để người dùng biết trước giới hạn của phiên bản.
- **Mở theo từng tổ chức** để giới hạn phạm vi ảnh hưởng.
- **Cờ tính năng** để kiểm soát quyền truy cập, nếu sản phẩm có khả năng đó.
- **Truyền thông theo đợt** để lượng người tìm đến không vượt năng lực hỗ trợ.

Các cơ chế này giải quyết những vấn đề khác nhau. Cờ tính năng không tự tạo ra nhóm thử nghiệm đại diện. Nhãn beta cũng không thay thế được kiểm tra bảo mật hoặc quyền riêng tư.

## 2. Đánh giá rủi ro trước khi chọn cách phát hành

### 2.1. Tách rủi ro giá trị khỏi rủi ro gây hại

**Rủi ro giá trị** là khả năng người dùng không cần, không hiểu hoặc không chấp nhận cách giải quyết. Ví dụ: người quản lý vẫn dùng bảng tính vì tính năng phân công mới không phản ánh quy trình làm việc thực tế.

**Rủi ro khả dụng** là khả năng người dùng không hoàn thành được công việc dù tính năng có giá trị. Ví dụ: giao diện mới khiến họ hiểu nhầm ca làm đã được công bố.

**Rủi ro thực thi và vận hành** là khả năng hệ thống hoặc tổ chức không cung cấp được trải nghiệm đã hứa. Ví dụ: lịch không đồng bộ, thông báo gửi sai, bộ phận hỗ trợ không biết cách xử lý lỗi.

**Rủi ro kinh doanh và nghĩa vụ** gồm chi phí phục vụ, ảnh hưởng hợp đồng, quyền truy cập dữ liệu, cam kết với khách hàng và các yêu cầu áp dụng cho sản phẩm. Những nội dung này cần được người có thẩm quyền đánh giá khi liên quan.

Một pilot có thể cho thấy tính năng rất hữu ích nhưng vẫn chưa chứng minh rằng dữ liệu được cô lập đúng giữa các khách hàng. Không dùng thành công ở một chiều để kết luận mọi chiều đều an toàn.

### 2.2. Xem xét bốn thuộc tính của mỗi tình huống xấu

| Thuộc tính | Câu hỏi cần trả lời | Tác động đến chiến lược |
|---|---|---|
| Hậu quả | Nếu sai thì người dùng mất gì? | Hậu quả lớn đòi hỏi điều kiện an toàn chặt hơn, không chỉ nhóm nhỏ hơn |
| Phạm vi ảnh hưởng | Một lỗi tác động đến một người, cả tổ chức hay mọi khách hàng? | Chọn đơn vị mở quyền có thể cô lập ảnh hưởng thực tế |
| Khả năng phát hiện | Nhóm có nhận biết được trước khi thiệt hại lan rộng không? | Phát hiện chậm cần phạm vi hẹp hơn và thời gian quan sát dài hơn |
| Khả năng phục hồi | Có thể khôi phục trạng thái và niềm tin không? | Khó phục hồi cần diễn tập, sao lưu, đối soát hoặc trì hoãn |

Ví dụ, lỗi hiển thị màu nút sai thường có thể sửa nhanh. Một thông báo lịch sai đã gửi đến nhân viên không biến mất khi tắt tính năng. Dữ liệu nhạy cảm đã bị lộ cũng không được “thu hồi” chỉ bằng quay về phiên bản cũ.

**Tắt tính năng, quay lại phiên bản trước và khắc phục hậu quả là ba việc khác nhau.** Kế hoạch phải nói rõ cả ba nếu chúng có liên quan.

### 2.3. Đừng để điểm trung bình che khuất rủi ro nghiêm trọng

Có thể dùng thang thấp, vừa, cao để hỗ trợ thảo luận, nhưng không nên cộng các điểm rồi mặc định điểm tổng thấp là được phát hành. Một lỗ hổng phân quyền nghiêm trọng không được bù bằng giao diện đẹp, tài liệu đầy đủ hoặc cơ hội doanh thu lớn.

Trước hết, phân loại:

1. **Điều kiện bắt buộc:** vi phạm thì chưa mở ra đối tượng bị ảnh hưởng, chẳng hạn chưa xác minh cô lập dữ liệu giữa các tổ chức.
2. **Rủi ro có thể giảm bằng giới hạn phạm vi:** chẳng hạn chưa chắc nhu cầu hỗ trợ tăng bao nhiêu.
3. **Bất định cần học từ sử dụng thật:** chẳng hạn người quản lý có hiểu mô hình lập lịch mới không.

Chỉ nhóm thứ hai và thứ ba mới có thể được xử lý chủ yếu bằng một đợt phát hành học hỏi có kiểm soát. Nhóm thứ nhất cần được giải quyết hoặc có đánh giá và biện pháp xử lý phù hợp trước khi cho người dùng tiếp xúc với rủi ro đó.

## 3. “Sẵn sàng” phải gắn với phạm vi cụ thể

Không có một mức sẵn sàng chung cho mọi kiểu phát hành. Sản phẩm có thể sẵn sàng cho ba tổ chức tự nguyện tham gia pilot nhưng chưa sẵn sàng phục vụ hàng nghìn tổ chức không có người hướng dẫn.

Cách diễn đạt hữu ích là:

> Sẵn sàng cho **đối tượng X**, dùng **luồng Y**, trong **điều kiện Z**, với **hỗ trợ và giới hạn W**.

### 3.1. Sáu mặt cần có bằng chứng

| Mặt sẵn sàng | Bằng chứng nên tìm | Dấu hiệu chưa đủ |
|---|---|---|
| Giá trị và đối tượng | Vấn đề rõ, nhóm mục tiêu xác định, giả thuyết có thể kiểm chứng | Chỉ có danh sách tính năng hoặc ý kiến nội bộ |
| Trải nghiệm | Luồng chính dùng được, lỗi có hướng xử lý, nội dung dễ hiểu | Chỉ xem bản trình diễn theo kịch bản thành công |
| Chất lượng và dữ liệu | Đã kiểm tra luồng quan trọng, phân quyền, tính toàn vẹn dữ liệu và giới hạn tải cần thiết | Chỉ biết “bản dựng chạy được” |
| Đo lường | Sự kiện và mẫu số được định nghĩa, dữ liệu có thể kiểm tra, phân biệt được từng đợt mở | Có bảng số nhưng không biết ai nằm trong nhóm nào |
| Vận hành và hỗ trợ | Có người trực, hướng dẫn, kênh báo lỗi, quyền quyết định dừng và cách phục hồi | Hỗ trợ chỉ được thông báo vào ngày mở |
| Thương mại và cam kết | Lời hứa đúng phạm vi, thông báo giới hạn rõ, các phê duyệt liên quan đã có | Truyền thông hứa “dùng ngay cho mọi khách hàng” trong khi mới mở thử |

Không phải mỗi ô đều cần một tài liệu dài. Điều quan trọng là bằng chứng tồn tại, có người chịu trách nhiệm và người ra quyết định hiểu giới hạn của nó.

### 3.2. Phân biệt điều kiện tối thiểu và phần có thể hoàn thiện sau

Một nhóm pilot có thể chấp nhận đào tạo trực tiếp thay cho hệ thống hướng dẫn tự phục vụ đầy đủ. Tuy nhiên, việc đào tạo không bù cho lỗi làm người không có quyền xem được dữ liệu của tổ chức khác.

Tương tự, sản phẩm có thể chưa cần tự động hóa mọi thao tác vận hành nếu nhóm phục vụ được phạm vi nhỏ bằng quy trình thủ công đã kiểm soát. Khi đó, kế hoạch phải nêu rõ giới hạn công suất. Không lấy hiệu quả của hỗ trợ thủ công cường độ cao để suy ra sản phẩm đã sẵn sàng mở rộng tự phục vụ.

Mỗi thiếu hụt nên có một trong ba cách xử lý:

- Hoàn thành trước khi mở.
- Loại luồng hoặc đối tượng liên quan khỏi phạm vi đợt này.
- Chấp nhận có điều kiện trong phạm vi được phép, kèm người xử lý và hạn kết thúc.

“Biết là còn thiếu” chưa phải là một phương án xử lý.

## 4. Các chiến lược và bài toán mỗi chiến lược giải được

### 4.1. Thử nghiệm nội bộ và alpha giới hạn

Cho nhân sự nội bộ hoặc một nhóm được chọn dùng phiên bản sớm để phát hiện lỗi rõ ràng, kiểm tra khả năng vận hành và học cách giải thích sản phẩm.

**Phù hợp khi:** trải nghiệm còn thay đổi nhanh, nhóm cần luyện quy trình hỗ trợ hoặc chưa muốn tạo kỳ vọng bên ngoài.

**Giới hạn:** người nội bộ hiểu thuật ngữ, có động lực khác và thường bỏ qua những khó khăn người dùng thật sẽ gặp. Việc nhân viên dùng được không chứng minh khách hàng sẽ tự sử dụng thành công. Nếu thử nghiệm với dữ liệu thật, các yêu cầu bảo vệ dữ liệu vẫn áp dụng.

### 4.2. Pilot với khách hàng được chọn

Pilot là một đợt triển khai có phạm vi, mục tiêu học, người tham gia và thời điểm quyết định tiếp theo rõ ràng. Nhóm thường theo sát hành trình sử dụng thực tế.

**Phù hợp khi:** sản phẩm gắn với quy trình nhiều bước, cần phối hợp nhiều vai trò hoặc cần đào tạo, cấu hình và tích hợp.

**Cần chuẩn bị:** tiêu chí chọn khách hàng, trách nhiệm mỗi bên, phạm vi hỗ trợ, giới hạn của phiên bản và cách kết thúc pilot. Việc mời hoặc cam kết với khách hàng phải theo thẩm quyền của tổ chức.

**Giới hạn:** khách hàng thân thiết và có người hỗ trợ sát thường thành công hơn khách hàng thông thường. Pilot cho bằng chứng sâu về một số bối cảnh, không tự cho bằng chứng rộng về toàn bộ thị trường.

### 4.3. Beta tự nguyện hoặc mở bằng lời mời

Người dùng chủ động tham gia để trải nghiệm sớm. Beta theo lời mời còn giúp kiểm soát số lượng và nhóm đối tượng.

**Phù hợp khi:** cần phản hồi từ người dùng có nhu cầu cao, có thể truyền đạt giới hạn rõ và người dùng có thể quay về trải nghiệm cũ một cách hợp lý.

**Giới hạn:** người đăng ký sớm có thể chấp nhận bất tiện tốt hơn số đông. Nhãn beta không phải là sự đồng ý cho mọi loại rủi ro và không loại bỏ nghĩa vụ bảo vệ người dùng.

### 4.4. Mở theo đợt hoặc theo nhóm

Mở cho từng nhóm và chỉ mở tiếp khi bằng chứng đạt điều kiện. Nhóm có thể được chia theo tổ chức, khu vực, gói sản phẩm hoặc đặc điểm vận hành phù hợp.

**Phù hợp khi:** cần kiểm soát tải, lượng yêu cầu hỗ trợ và phạm vi ảnh hưởng; có thể tách các nhóm đủ rõ.

**Cần chú ý:** đơn vị mở phải tương ứng với đơn vị tương tác. Với sản phẩm cộng tác, chia ngẫu nhiên từng cá nhân có thể làm một đội dùng hai quy trình khác nhau. Mở theo cả tổ chức có thể hợp lý hơn dù số người được mở không bằng nhau giữa các đợt.

**Giới hạn:** nhóm đầu không đại diện cho nhóm sau. Khi mở sang một ngành, quy mô hoặc cách tích hợp mới, cần xem đó là bất định mới chứ không chỉ tăng một con số phần trăm.

### 4.5. Canary và kiểm soát bằng cờ tính năng

Canary thường đưa thay đổi tới một phần nhỏ lưu lượng hoặc đối tượng để quan sát tín hiệu vận hành trước khi tăng phạm vi. Cờ tính năng là cơ chế bật/tắt hoặc phân quyền sử dụng mà không nhất thiết phải triển khai lại mã.

**Phù hợp khi:** có khả năng cô lập đối tượng, đo theo phiên bản/nhóm và dừng có hiệu lực đủ nhanh.

**Giới hạn:** phần nhỏ lưu lượng không nhất thiết là phần nhỏ rủi ro. Một tác vụ nền tác động toàn bộ dữ liệu hoặc một thay đổi cấu trúc dữ liệu dùng chung có thể vượt ra ngoài nhóm được mở giao diện. Cần xác minh phạm vi kỹ thuật thực sự cùng nhóm phụ trách hệ thống.

Canary chủ yếu giúp phát hiện vấn đề vận hành. Nó không tự chứng minh tính năng có giá trị, cũng không thay thế thiết kế đánh giá nhân quả.

### 4.6. Phát hành rộng ngay

Mở cho toàn bộ phạm vi mục tiêu tại một thời điểm. Cách này có thể phù hợp với thay đổi đơn giản, rủi ro thấp, dễ phục hồi hoặc tình huống mà trải nghiệm cần đồng nhất trên toàn bộ mạng lưới.

**Điều kiện quan trọng:** chất lượng, công suất, hỗ trợ và truyền thông đều đủ cho phạm vi đó. Lợi ích của việc mở đồng thời phải rõ hơn lợi ích của việc học qua từng đợt.

**Giới hạn:** lỗi được tiếp xúc với nhiều người trước khi có cơ hội điều chỉnh. Một chiến dịch truyền thông lớn càng làm chi phí dừng hoặc đổi lời hứa cao hơn.

### 4.7. Chuyển đổi bắt buộc có kế hoạch

Một số thay đổi không thể duy trì hai phiên bản lâu dài, ví dụ thay thế một quy trình hoặc hệ thống cũ. Khi đó, cần kế hoạch chuyển đổi thay vì coi đây chỉ là một lần bật tính năng.

Kế hoạch thường phải xét đến: đối tượng bị ảnh hưởng, chuyển dữ liệu, đối soát, đào tạo, thời gian hỗ trợ, khả năng hoãn, thời hạn duy trì lối cũ và phương án xử lý khi không thể quay lại. Chạy song song chỉ hữu ích khi nhóm kiểm soát được nguồn dữ liệu chuẩn và tránh tạo hai trạng thái mâu thuẫn.

Việc khó đảo ngược là lý do cần chuẩn bị kỹ hơn, không phải lý do để bỏ qua bước kiểm chứng trước chuyển đổi.

## 5. Quy trình chọn chiến lược

Sơ đồ dưới đây thể hiện các cổng quyết định, không phải lịch tự động tăng phần trăm người dùng. Sau mỗi thay đổi về phạm vi hoặc biện pháp sửa, nhóm phải kiểm tra lại bằng chứng tương ứng.

```mermaid
flowchart TD
    A["Xác định người dùng, luồng và câu hỏi cần học"] --> B["Đánh giá rủi ro và điều kiện bắt buộc"]
    B --> C{"Điều kiện bắt buộc đã đạt?"}
    C -->|Chưa| D["Chưa phát hành; xử lý thiếu hụt trong môi trường kiểm soát"]
    D --> B
    C -->|Đạt| E["Chọn đơn vị cô lập, nhóm đầu và chiến lược"]
    E --> F["Chốt chỉ số, cơ hội sử dụng, người trực và cách dừng"]
    F --> G["Mở phạm vi đã duyệt và quan sát"]
    G --> H{"Có tín hiệu phải dừng?"}
    H -->|Có| I["Dừng phạm vi liên quan và khắc phục hậu quả"]
    I --> B
    H -->|Không| J{"Đủ bằng chứng và đạt điều kiện mở rộng?"}
    J -->|Chưa| K["Giữ nguyên; điều tra hoặc quan sát có thời hạn"]
    K --> G
    J -->|Đạt| L["Duyệt nhóm tiếp theo và kiểm tra bất định mới"]
    L --> E
```

### Bước 1: Ghi rõ quyết định đang cần bằng chứng gì

Không mở thử chỉ để “xem có ổn không”. Hãy nêu câu hỏi dẫn đến quyết định tiếp theo:

- Người dùng mục tiêu có tự hoàn thành luồng chính không?
- Một tổ chức dùng thật có thay đổi được quy trình làm việc không?
- Lượng yêu cầu hỗ trợ có nằm trong công suất không?
- Chất lượng có giữ được khi tăng số tổ chức cùng hoạt động không?

Câu hỏi khác nhau cần nhóm tham gia, thời gian quan sát và chỉ số khác nhau.

### Bước 2: Loại bỏ phương án vi phạm điều kiện bắt buộc

Nếu chưa thể giới hạn quyền truy cập đúng, chưa biết dữ liệu có bị hỏng hay không hoặc không có cách xử lý hậu quả nghiêm trọng đã nhận diện, lựa chọn có thể là **chưa phát hành**. Một đợt nhỏ không biến rủi ro không chấp nhận được thành rủi ro được phép.

Có thể tiếp tục học bằng nguyên mẫu, dữ liệu giả lập hoặc kiểm tra trong môi trường phù hợp trong khi xử lý điều kiện còn thiếu. Không đưa người dùng thật vào thay cho kiểm tra nền tảng.

### Bước 3: Chọn đơn vị cô lập và nhóm mở đầu

Đơn vị có thể là tài khoản cá nhân, tổ chức, cửa hàng hoặc một quy trình riêng biệt. Hãy kiểm tra cả luồng dữ liệu, tích hợp và tác vụ nền để chắc rằng ranh giới đó có ý nghĩa.

Chọn nhóm đầu theo mục tiêu học, không chỉ theo sự thuận tiện. Nếu chỉ chọn khách hàng nhỏ không tích hợp, hãy ghi rõ rằng đợt này chưa xác minh tổ chức lớn có tích hợp.

### Bước 4: Chọn phạm vi nhỏ nhất vẫn tạo bằng chứng hữu ích

Phạm vi quá rộng làm tăng hậu quả khi sai. Phạm vi quá hẹp hoặc quan sát quá ngắn có thể không tạo đủ cơ hội sử dụng để kết luận.

Một tính năng dùng hằng tháng có thể không cho bằng chứng hành vi trong một đợt kéo dài hai ngày. Một sản phẩm cộng tác có thể cần cả nhóm cùng tham gia để trải nghiệm giá trị. Vì vậy, không lấy “5% trong 24 giờ” làm công thức mặc định cho mọi sản phẩm.

### Bước 5: Định nghĩa bốn trạng thái quyết định

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Mở rộng | Đạt điều kiện và không có tín hiệu chặn | Mở nhóm kế tiếp đã xác định |
| Giữ nguyên | Chưa đủ cơ hội sử dụng hoặc còn bất định chưa giải thích | Không tăng phạm vi; tiếp tục quan sát hoặc điều tra có thời hạn |
| Dừng mở mới | Có vấn đề cần khống chế nhưng chưa nhất thiết tắt toàn bộ | Ngừng thêm người dùng, bảo vệ nhóm đang dùng và xử lý |
| Thu hẹp hoặc ngừng | Điều kiện dừng đã xảy ra | Vô hiệu hóa phần liên quan, khắc phục hậu quả, thông báo theo kế hoạch |

Không có lỗi được báo về chưa đủ để chọn “mở rộng”. Có thể chưa ai dùng luồng quan trọng hoặc nhóm không đo được lỗi.

### Bước 6: Tách lịch truyền thông khỏi điều kiện mở rộng

Chuẩn bị nội dung và kênh truyền thông trước, nhưng chỉ kích hoạt mức quảng bá phù hợp với khả năng phục vụ đã kiểm chứng. Nếu điều kiện mở rộng chưa đạt, cần điều chỉnh lời hứa, phạm vi hoặc thời điểm. Không âm thầm đổi tiêu chuẩn để giữ ngày công bố.

## 6. Ví dụ hoàn chỉnh: phát hành tính năng lập lịch ca

### 6.1. Bối cảnh và giả thuyết

Các số liệu dưới đây là tình huống minh họa, không phải chuẩn chung của ngành.

Một sản phẩm quản lý cửa hàng sắp thay màn hình lập lịch ca. Nhóm muốn giúp quản lý hoàn thành một bản lịch ít thao tác hơn mà không làm tăng số lần nhân viên nhận lịch sai. Phạm vi mục tiêu đầu tiên là cửa hàng đơn lẻ, không dùng tích hợp bên ngoài.

Khả năng mới tác động đến hai vai trò: quản lý tạo lịch và nhân viên nhận lịch đã công bố. Cửa hàng phải là đơn vị mở quyền để tránh chia một nhóm làm việc thành hai quy trình không tương thích.

Nhóm nhận diện các rủi ro chính:

- Người quản lý hiểu nhầm nút lưu nháp thành công bố.
- Một bản lịch không nhất quán giữa màn hình quản lý và màn hình nhân viên.
- Nhân viên nhận thông báo không đúng ca.
- Người thuộc cửa hàng khác truy cập được lịch không thuộc quyền của mình.
- Hỗ trợ phải sửa lịch thủ công quá nhiều khi tăng phạm vi.

Kiểm tra phân quyền và tính nhất quán là điều kiện trước khi mở. Phản hồi “dễ dùng” từ nội bộ không thay thế được các điều kiện đó.

### 6.2. Lựa chọn và phương án bị loại

Nhóm chọn **pilot theo lời mời ở cấp cửa hàng, sau đó mở theo từng nhóm cửa hàng**.

Không chọn mở rộng ngay vì hậu quả của thông báo sai không thể thu hồi hoàn toàn. Không chọn ngẫu nhiên từng nhân viên vì giá trị và rủi ro nằm ở quy trình chung của cửa hàng. Không chỉ dùng thử nội bộ vì nhân viên sản phẩm không đại diện cho quản lý cửa hàng trong giờ làm thực tế.

Pilot đầu tiên có hỗ trợ hướng dẫn để phát hiện vấn đề quy trình. Đợt tiếp theo sẽ giảm hỗ trợ chủ động nhằm kiểm tra khả năng tự sử dụng. Hai đợt trả lời hai câu hỏi khác nhau.

### 6.3. Kế hoạch theo đợt

| Đợt | Phạm vi minh họa | Mục tiêu học | Điều kiện chuyển tiếp |
|---|---|---|---|
| Kiểm tra trước mở | Nhân sự được phân công, dữ liệu kiểm thử phù hợp | Xác nhận luồng trọng yếu, đo lường và cách dừng | Các điều kiện bắt buộc đạt; diễn tập dừng và xử lý dữ liệu thành công |
| Pilot | 3 cửa hàng tự nguyện, cùng phân khúc mục tiêu | Theo dõi trọn vẹn việc lập và nhận lịch | Mỗi cửa hàng có cơ hội dùng đủ hai chu kỳ lịch; không có tín hiệu chặn; vấn đề quy trình đã có kết luận |
| Mở rộng có giới hạn | 10 cửa hàng khác cùng phân khúc, ít hỗ trợ chủ động hơn | Kiểm tra tự phục vụ và tải hỗ trợ | Đạt tiêu chí chất lượng, sử dụng và công suất hỗ trợ đã chốt |
| Mở rộng tiếp | Nhóm cùng phân khúc lớn hơn theo năng lực phục vụ | Kiểm tra độ ổn định khi tăng phạm vi | Xem lại bằng chứng trước mỗi lần tăng; chưa mở sang tích hợp hoặc chuỗi nhiều cửa hàng |

Số cửa hàng và số chu kỳ là lựa chọn của tình huống. Chúng cần được điều chỉnh nếu tần suất sử dụng, mức rủi ro hoặc công suất hỗ trợ khác đi. Hai chu kỳ chỉ là điều kiện có cơ hội quan sát, không bảo đảm tìm ra mọi lỗi hiếm gặp.

### 6.4. Chỉ số dẫn đến hành động

Nhóm dùng ba lớp bằng chứng thay vì chỉ nhìn số lượt bật tính năng.

**Giá trị và khả dụng:** số cửa hàng tự hoàn thành chu kỳ lập lịch; thời gian hoàn thành của người quản lý; điểm phải nhờ hỗ trợ. Trong pilot có hướng dẫn, phải ghi rõ lần hoàn thành nào được nhân sự hỗ trợ trực tiếp.

**Chất lượng bảo vệ người dùng:** số tình huống lịch hiển thị sai, thông báo sai, quyền truy cập sai; phản ánh từ quản lý và nhân viên; kết quả đối soát giữa bản lịch đã công bố và trải nghiệm nhận lịch.

**Khả năng vận hành:** số yêu cầu hỗ trợ trên số cửa hàng hoạt động trong kỳ; thời gian và mức can thiệp thủ công cần thiết; khả năng xử lý theo thời gian đáp ứng đã cam kết.

Ví dụ, ở đợt 10 cửa hàng, nhóm chốt trước:

- Chỉ xem xét mở rộng sau khi cả 10 cửa hàng đã có cơ hội thực hiện hai chu kỳ lịch.
- Ít nhất 8/10 cửa hàng hoàn thành chu kỳ thứ hai mà không cần nhóm sản phẩm sửa hoặc lập lịch thay. Các trường hợp không hoàn thành vẫn phải được phân tích nguyên nhân.
- Mọi báo cáo có khả năng liên quan đến truy cập trái quyền hoặc lịch/thông báo sai phải được phân loại và giải quyết theo mức độ trước quyết định mở rộng. Một sự cố đã xác nhận có hậu quả nghiêm trọng sẽ kích hoạt dừng phạm vi liên quan, không chờ tính tỷ lệ.
- Công suất dành riêng cho đợt này là tối đa 5 yêu cầu hỗ trợ mỗi tuần, phản hồi chậm nhất ngày làm việc kế tiếp. Nếu vượt công suất, trễ phản hồi hoặc xuất hiện xu hướng lỗi chưa giải thích được, giữ nguyên phạm vi và xác định việc cần xử lý trước lần đánh giá tiếp theo.

Đây là tiêu chí ra quyết định cho một đợt nhỏ, không phải bằng chứng thống kê rằng 80% toàn thị trường sẽ thành công. “Không ghi nhận sự cố” cũng không đồng nghĩa rủi ro bằng không.

### 6.5. Đọc kết quả mà không tự thuyết phục mình

Giả sử có 10 cửa hàng được mở, nhưng mới 8 cửa hàng thực sự đến kỳ lập lịch thứ hai. Trong 8 cửa hàng đó, 7 cửa hàng tự hoàn thành, 1 cửa hàng cần hỗ trợ. Tuần đang xét ghi nhận 3 yêu cầu hỗ trợ, đều được phản hồi đúng hạn; chưa có tín hiệu chặn về chất lượng trong dữ liệu đã kiểm tra.

- Tỷ lệ tự hoàn thành trong nhóm đã có cơ hội dùng là **7/8 = 87,5%**.
- Mức bao phủ quan sát là **8/10 = 80%** cửa hàng được mở.
- Chưa thể kết luận điều kiện “ít nhất 8/10 cửa hàng tự hoàn thành chu kỳ thứ hai” đã đạt, vì hiện mới có 7 cửa hàng đáp ứng và chưa đủ cơ hội quan sát theo kế hoạch.

Quyết định hợp lý là giữ nguyên phạm vi, chờ hoặc tìm hiểu hai cửa hàng chưa đến kỳ sử dụng, đồng thời xử lý nguyên nhân cần hỗ trợ ở cửa hàng còn lại. Không đổi mẫu số thành 8 chỉ để tuyên bố kế hoạch đã đạt.

Nếu nhóm muốn thay tiêu chí vì bối cảnh sử dụng khác dự kiến, cần ghi rõ lý do, người duyệt và hệ quả đối với kết luận. Không sửa tiêu chí hồi tố rồi trình bày như đó là điều kiện ban đầu.

### 6.6. Dừng phải có nghĩa trong thực tế

Giả sử phát hiện một số nhân viên nhận thông báo ca không đúng. Tắt giao diện mới chỉ ngăn thêm hành động từ giao diện đó. Nhóm còn phải xác minh các tác vụ đã chờ xử lý, bản lịch nào là nguồn chuẩn và người nào đã nhận thông báo sai.

Kế hoạch sản phẩm cần phân công rõ người điều phối khắc phục, nhóm xác minh dữ liệu, người quyết định có thể mở lại và đầu mối truyền đạt cho người dùng theo quy trình đã được duyệt. Chỉ mở lại sau khi nguyên nhân, phạm vi ảnh hưởng và biện pháp sửa đã được kiểm tra đủ cho phạm vi dự kiến.

Kết luận ở đây không phải “cần một nút tắt” mà là **cần một phương án dừng có hiệu lực và xử lý được hậu quả**.

### 6.7. Sản phẩm đầu ra: phiếu quyết định đã điền

Đây là phiếu quyết định cho thời điểm quan sát ở mục 6.5, trước khi có sự cố giả định ở mục 6.6. Trong phiếu này, “đã đến kỳ” là đã có cơ hội thực hiện chu kỳ lịch thứ hai. Các vai trò dưới đây là phân công minh họa của tình huống, cần được thống nhất trước khi mở.

| Trường quyết định | Nội dung hoàn chỉnh |
|---|---|
| Mục tiêu | Kiểm chứng cửa hàng đơn lẻ không tích hợp có tự hoàn thành chu kỳ lịch thứ hai mà nhóm sản phẩm không sửa hoặc lập lịch thay hay không |
| Phạm vi hiện tại | 10 cửa hàng thuộc đợt mở rộng có giới hạn; mở quyền cả cửa hàng, chưa mở chuỗi nhiều cửa hàng hoặc tích hợp |
| Điều kiện đầu vào | Đã kiểm tra phân quyền, đối soát lịch, đo lường theo cửa hàng và diễn tập dừng; nếu bằng chứng này mất hiệu lực thì không tiếp tục dựa vào kết quả sử dụng |
| Bằng chứng hiện có | 8/10 cửa hàng đã đến kỳ thứ hai; 7 cửa hàng tự hoàn thành, 1 cần hỗ trợ; 2 chưa có cơ hội quan sát. Có 3 yêu cầu hỗ trợ/tuần, phản hồi đúng hạn. Chưa ghi nhận tín hiệu chặn trong dữ liệu đang xét, không suy ra rủi ro bằng không |
| Quyết định hôm nay | **Giữ nguyên 10 cửa hàng**, chưa mở thêm và chưa kích hoạt quảng bá rộng; 7/8 không thay thế điều kiện ít nhất 8/10 |
| Việc phải làm | PM làm rõ lịch sử dụng của 2 cửa hàng còn lại và nguyên nhân cần hỗ trợ; hỗ trợ tiếp nhận vấn đề; kỹ thuật đối soát chất lượng và hiệu lực cách dừng |
| Cổng mở rộng | Cả 10 cửa hàng có cơ hội dùng đủ hai chu kỳ; ít nhất 8/10 tự hoàn thành chu kỳ thứ hai; báo cáo chất lượng được xử lý theo mức độ; hỗ trợ không vượt 5 yêu cầu/tuần, phản hồi chậm nhất ngày làm việc kế tiếp và không còn xu hướng lỗi chưa giải thích |
| Cổng dừng ưu tiên | Sự cố nghiêm trọng đã xác nhận về truy cập trái quyền hoặc lịch/thông báo sai: người trực vận hành được dừng phạm vi liên quan ngay, không đợi đạt hay không đạt chỉ số sử dụng |
| Khắc phục và mở lại | Kỹ thuật xác minh dữ liệu chuẩn, tác vụ chờ và ảnh hưởng; hỗ trợ truyền đạt theo quy trình đã duyệt. Người phụ trách phát hành chỉ duyệt mở lại sau khi các đầu mối chất lượng, dữ liệu và hỗ trợ xác nhận đủ điều kiện |
| Lần xem xét tiếp | Sau khi 2 cửa hàng còn lại có cơ hội dùng và nguyên nhân cần hỗ trợ đã có kết luận; PM tổng hợp bằng chứng. Nếu chưa xác nhận được thời điểm sử dụng, chốt lại lịch kiểm tra với người phụ trách thay vì giữ trạng thái vô thời hạn |

Ba lựa chọn thiết kế quyết định chất lượng của phiếu:

1. **Cô lập theo cửa hàng:** quản lý và nhân viên phải nhìn cùng một quy trình; mở theo cá nhân làm giảm tính nhất quán dù số người ít hơn.
2. **Tách cơ hội quan sát khỏi kết quả:** ghi cả 8/10 và 7/8 để không biến người chưa đến kỳ thành người thành công hoặc thất bại; vẫn đối chiếu tiêu chí 8/10 ban đầu.
3. **Đặt điều kiện dừng cao hơn mục tiêu sử dụng:** nhiều cửa hàng hoàn thành không bù được một sự cố nghiêm trọng; phân quyền dừng trước giúp tránh chờ cuộc họp khi cần khống chế ảnh hưởng.

**Nhánh ngoại lệ:** nếu phát hiện thông báo sai như mục 6.6 trong lúc chờ hai cửa hàng còn lại, chuyển ngay từ “giữ nguyên để học” sang “dừng phạm vi liên quan để bảo vệ người dùng”. Tắt quyền mở mới và giao diện chưa đủ; phải đối soát tác vụ chờ, người đã nhận lịch và dữ liệu chuẩn trước khi xem xét mở lại. Như vậy, phiếu dẫn đến hành động cả khi kết quả chưa đủ lẫn khi phát sinh sự cố.

## 7. Bản quyết định phát hành ngắn gọn

Trước cuộc họp quyết định, người quản lý sản phẩm có thể chuẩn bị một bản một trang như sau. Đây là khung để làm rõ trách nhiệm, không phải thủ tục thay thế bằng chứng.

```text
Quyết định cần đưa ra:
Mở cho ai, dùng luồng nào, chưa mở cho ai?

Giả thuyết và bằng chứng cần học:
Điều gì sẽ thay đổi quyết định mở rộng?

Rủi ro không được chấp nhận:
Các điều kiện bắt buộc và bằng chứng đã kiểm tra.

Chiến lược được chọn:
Đơn vị mở quyền, nhóm đầu, cách tăng phạm vi.
Phương án khác đã cân nhắc và lý do không chọn.

Sẵn sàng theo phạm vi:
Trải nghiệm, chất lượng, dữ liệu, hỗ trợ, cam kết.
Thiếu hụt còn lại, biện pháp giới hạn, người chịu trách nhiệm.

Quan sát:
Chỉ số, định nghĩa mẫu số, nguồn dữ liệu, chu kỳ sử dụng cần thấy.
Tín hiệu định tính cần thu thập và cách tổng hợp.

Điều kiện quyết định:
Mở rộng / giữ nguyên / dừng mở mới / thu hẹp hoặc ngừng.
Ai được dừng ngay khi có sự cố? Ai cho phép mở lại?

Phục hồi và truyền thông:
Cách ngăn ảnh hưởng mới, xử lý hậu quả và hỗ trợ người bị ảnh hưởng.
Lời hứa nào được công bố ở mỗi phạm vi?

Lần xem xét tiếp theo:
Thời điểm hoặc mốc sử dụng, chủ trì và người phải tham gia.
```

Khi thảo luận, nên yêu cầu câu trả lời có đối tượng cụ thể. “Đã kiểm thử” cần được làm rõ thành “đã kiểm tra những luồng nào, ở phạm vi nào, còn giới hạn gì”. “Có hỗ trợ” cần thành “ai tiếp nhận, trong khoảng phục vụ nào, tối đa xử lý được bao nhiêu trường hợp”.

Người quản lý sản phẩm kết nối các bằng chứng và đề xuất đánh đổi, nhưng không tự thay thế chuyên môn bảo mật, kỹ thuật, hỗ trợ hoặc người có quyền duyệt các nghĩa vụ liên quan. Quyền quyết định và quyền dừng phải được thống nhất trước khi mở, không chờ đến lúc có sự cố mới phân công.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| 1. “Quay lại phiên bản cũ được nên rủi ro thấp” | Chỉ xét mã, bỏ qua dữ liệu đã đổi, thông báo đã gửi và quyết định người dùng đã thực hiện; quay lại mã không thu hồi được các hậu quả này | Sai: chỉ ghi “rollback”. Đúng: tách ngăn ảnh hưởng mới, khôi phục trạng thái và khắc phục hậu quả; giao người đối soát tác vụ chờ và dữ liệu chuẩn trước khi mở lại |
| 2. “Đợt nhỏ không có lỗi, mở hết” | Nhóm đầu có thể chưa dùng luồng khó, chưa chịu tải cao hoặc khác nhóm tiếp theo; không có báo lỗi không chứng minh an toàn ở phạm vi mới | Liệt kê luồng đã có cơ hội quan sát và đặc điểm chưa được xác minh; chỉ mở nhóm kế tiếp có điều kiện, kiểm tra lại khi thêm tích hợp, ngành hoặc quy mô mới |
| 3. “Càng nhiều đợt càng an toàn”, nên tự tăng theo lịch | Không có dữ liệu tin cậy, người trực hay quyền dừng; thực chất chỉ chia một lần phát hành rộng thành nhiều mốc thời gian | Mỗi đợt phải có người duyệt, bằng chứng đầu vào và cổng giữ/dừng; nếu chưa đủ chu kỳ sử dụng thì giữ nguyên, không tăng chỉ vì đã sang ngày mới |
| 4. Gọi việc mở theo phần trăm là A/B test | Nhầm kiểm soát rủi ro với ước lượng tác động nhân quả; nhóm đầu và nhóm sau khác về thời điểm, động lực hoặc đặc điểm nên dễ kết luận sai giá trị | Ghi mục tiêu là phát hành có kiểm soát; nếu cần kết luận nhân quả, thiết kế so sánh phù hợp riêng với đơn vị tương tác và kiểm soát sai lệch, không dùng chênh lệch giữa hai đợt làm bằng chứng mặc định |
| 5. Đổi tiêu chí hoặc báo “sẵn sàng” để giữ lịch | Lịch bị coi là bằng chứng chất lượng; người dùng nhận lời hứa vượt năng lực và tiêu chí bị sửa hồi tố | Giữ lại tiêu chí gốc, báo thiếu hụt và đề xuất giảm phạm vi, giảm lời hứa hoặc dời thời điểm; nếu cần đổi tiêu chí thì ghi lý do, người duyệt và giới hạn kết luận, không trình bày như đã đạt kế hoạch ban đầu |
| 6. Giới hạn giao diện ở 5% nhưng cho rằng mọi rủi ro cũng chỉ là 5% | Tác vụ nền, dữ liệu dùng chung hoặc tương tác trong đội có thể vượt ranh giới giao diện; một lỗi vẫn ảnh hưởng cả hệ thống | Cùng nhóm kỹ thuật xác minh ranh giới dữ liệu, tích hợp và tác vụ nền; chọn tổ chức/cửa hàng nếu đó mới là đơn vị cô lập thực, chưa mở nếu không kiểm soát được ảnh hưởng nghiêm trọng |

## Bài thực hành

Bốn tình huống dưới đây độc lập với nhau và với ví dụ lập lịch ca. Toàn bộ số liệu và ngưỡng trong bài là giả định học tập, không phải chuẩn áp dụng chung.

### Bài 1 — Tách quyết định và chọn phương án cơ bản

**Đầu vào:** Sản phẩm phục vụ 500 tổ chức. Một bản sửa chính tả trong hướng dẫn tĩnh đã được triển khai nhưng đang ẩn bằng cấu hình. Không đổi thao tác, quyền truy cập, dữ liệu hay truy vấn; kiểm tra hiển thị và cách khôi phục đã đạt. Nhóm hỗ trợ xác nhận không cần đào tạo thêm. Không có mục tiêu kiểm chứng hành vi mới, chỉ cần sửa nội dung sai. Nhóm marketing đề nghị coi ngày triển khai là ngày ra mắt tính năng lớn.

**Đầu ra:** Viết ba dòng phân biệt triển khai, phát hành và truyền thông trong tình huống này. Chọn một chiến lược phát hành, nêu hai lý do và một điều kiện khiến bạn phải xem xét lại lựa chọn.

### Bài 2 — Kiểm soát rủi ro tải trước khi mở báo cáo

**Đầu vào:** Một sản phẩm quản lý bán hàng có 200 tổ chức khách hàng. Báo cáo tồn kho mới chỉ đọc, không sửa dữ liệu gốc. Quyền truy cập đúng trong các luồng đã thử và báo cáo có thể tắt riêng. Nhóm chưa biết truy vấn đồng thời có làm chậm bán hàng; chưa có bằng chứng tải cao điểm hoặc cơ chế cô lập tải đã xác minh. Hỗ trợ theo sát tối đa 10 tổ chức đợt đầu. Kinh doanh muốn gửi email dùng ngay cho toàn bộ khách hàng.

Để đánh giá sau khi các điều kiện trước mở đã đạt, người phụ trách đã chốt ngưỡng minh họa cho luồng bán hàng: p95 độ trễ trước mở là 300 ms; dừng báo cáo nếu p95 vượt 450 ms liên tục 10 phút hoặc tỷ lệ lỗi vượt 0,5% trong cửa sổ 10 phút. p95 là mức độ trễ mà 95% thao tác được đo không vượt quá. Cần quan sát ít nhất một khung cao điểm tương đương trước khi xét tăng phạm vi. Giả sử ở đợt đã được duyệt gồm 5 tổ chức, 4 tổ chức dùng báo cáo thành công nhưng p95 lên 520 ms liên tục 12 phút.

**Đầu ra:** Lập bảng năm hàng: quyết định ở thời điểm chưa có bằng chứng tải; kiểm tra trước mở; chiến lược/đơn vị mở sau khi đạt điều kiện; chỉ số cần theo dõi; quyết định ở kết quả giả định. Thêm một câu xử lý đề nghị email và giải thích vì sao 4/5 dùng thành công không đủ để mở tiếp.

### Bài 3 — Ngoại lệ sau khi đạt chỉ số sử dụng

**Đầu vào:** Một đợt lập lịch ca có 6 cửa hàng. Cả 6 đã tự hoàn thành đủ hai chu kỳ, đáp ứng tiêu chí khả dụng. Tuy nhiên, có một trường hợp nhân viên nhận sai thông báo ca đã được xác nhận là sự cố nghiêm trọng theo kế hoạch. Còn 12 thông báo chờ gửi. Nhóm chưa khoanh vùng được cửa hàng bị ảnh hưởng; có thể dừng riêng luồng thông báo mới, nhưng quay về mã cũ không thu hồi thông báo đã gửi. Người trực có quyền dừng; người phụ trách phát hành có quyền duyệt mở lại sau xác nhận của kỹ thuật và hỗ trợ.

**Đầu ra:** Viết quyết định hiện tại và bốn hành động theo thứ tự ưu tiên, nêu người phụ trách từng hành động. Nêu hai bằng chứng cần có trước khi mở lại. Không giả định lịch nào là nguồn chuẩn khi chưa đối soát.

### Bài 4 — Thiết kế bản quyết định phát hành đầu-cuối

**Đầu vào:** Tính năng duyệt chi phí mới nhắm tới 60 tổ chức. Có 12 tổ chức tự nguyện: 8 tổ chức dùng quy trình đơn giản, 4 tổ chức có tích hợp chưa được xác minh. Một lượt hỗ trợ theo sát tối đa 4 tổ chức. Quy trình diễn ra hằng tuần; nội bộ đã kiểm tra phân quyền, dữ liệu và diễn tập dừng cho phạm vi đơn giản, nhưng chưa có bằng chứng khách hàng tự hoàn thành. Mục tiêu học là tự phục vụ, không phải hiệu quả với tích hợp. Đích khả dụng dự kiến cho đợt đầu: ít nhất 3/4 tổ chức tự hoàn thành chu kỳ thứ hai mà nhân sự sản phẩm không làm thay; hỗ trợ tối đa 4 yêu cầu/ngày và phản hồi chậm nhất ngày làm việc kế tiếp. Sự cố nghiêm trọng về dữ liệu hoặc phân quyền là điều kiện dừng bất kể chỉ số sử dụng.

**Đầu ra:** Điền bản quyết định 8 trường: mục tiêu; phạm vi và nhóm loại trừ; chiến lược cùng lý do không chọn mở rộng ngay; bằng chứng trước mở; đo lường và thời gian quan sát; điều kiện mở rộng/giữ/dừng; người quyết định và khắc phục; phạm vi lời hứa truyền thông. Nêu ít nhất một hạn chế khi suy rộng kết quả và cách kiểm tra hạn chế đó ở đợt sau.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- **Triển khai:** mã/nội dung đã có trong môi trường vận hành, chưa đồng nghĩa khách hàng nhìn thấy.
- **Phát hành:** bật nội dung đã sửa cho các tổ chức thuộc phạm vi mục tiêu.
- **Truyền thông:** quyết định riêng về việc thông báo; không có cơ sở gọi một bản sửa chính tả là tính năng lớn.

Có thể chọn **mở rộng ngay trong phạm vi đã kiểm tra**, kèm theo dõi và đầu mối khôi phục: thay đổi chỉ là nội dung tĩnh, không có rủi ro trạng thái mới; kiểm tra và hỗ trợ đã đủ cho toàn phạm vi. Nhiều vòng pilot không tạo thêm bằng chứng hành vi cần thiết trong giả định này. Nếu bản dịch làm thay đổi ý nghĩa một cam kết hoặc cấu hình bật tác động cả nội dung khác, phải đánh giá lại phạm vi và không giữ nguyên kết luận rủi ro thấp.

### Bài 2

| Trường | Đáp án gợi ý và lý do |
|---|---|
| Quyết định hiện tại | Chưa mở cho khách hàng thật: chỉ đọc vẫn có thể làm chậm bán hàng và chưa chứng minh được cách giới hạn ảnh hưởng |
| Kiểm tra trước mở | Xác minh cùng kỹ thuật tính đúng báo cáo, quyền truy cập, tải đồng thời/cao điểm trong môi trường kiểm soát, cơ chế giới hạn ảnh hưởng, đo lường theo tổ chức và cách dừng có hiệu lực; không dùng khách hàng thay cho kiểm tra nền tảng |
| Chiến lược sau khi đủ điều kiện | Mở bằng lời mời theo tổ chức, chẳng hạn 5 tổ chức phù hợp với mục tiêu học; tối đa 10 theo năng lực hỗ trợ nhưng không buộc dùng hết hạn mức. Nếu tải vẫn không cô lập được, chưa có cơ sở mở dù chỉ 1 tổ chức |
| Quan sát | Giá trị báo cáo và điểm cần hỗ trợ; tính đúng dữ liệu; p95, tỷ lệ lỗi bán hàng theo cửa sổ đã thống nhất; so với nền tương đương và mức hỗ trợ. Phải có khung cao điểm tương đương, không chỉ giờ vắng |
| Kết quả giả định | Dừng báo cáo theo kế hoạch: 520 ms vượt 450 ms trong 12 phút, đã vượt điều kiện 10 phút. Kiểm tra bán hàng phục hồi, điều tra nguyên nhân và xác nhận biện pháp sửa trước khi xem xét mở lại |

Chưa gửi email dùng ngay tới cả 200 tổ chức; chỉ chuẩn bị lời mời đúng phạm vi đã được duyệt, tăng quảng bá sau khi đủ khả năng phục vụ. 4/5 dùng thành công phản ánh giá trị/khả dụng, không bù cho điều kiện bảo vệ luồng bán hàng đã bị vi phạm. Nếu chưa xảy ra tín hiệu dừng nhưng chưa quan sát cao điểm, chọn giữ nguyên chứ không mở tiếp.

### Bài 3

**Quyết định:** dừng luồng thông báo mới cho cả 6 cửa hàng vì chưa cô lập được ảnh hưởng, dừng mở thêm; không tuyên bố toàn bộ kế hoạch thành công dựa trên 6/6 hoàn thành.

1. **Người trực:** kích hoạt quyền dừng, chặn phát sinh mới và phối hợp kỹ thuật tạm dừng 12 thông báo chờ; xác minh lệnh dừng có hiệu lực, không chỉ tắt giao diện.
2. **Kỹ thuật:** giữ dấu vết cần điều tra, đối soát lịch và người nhận, xác định nguồn chuẩn và phạm vi ảnh hưởng; không gửi lại hàng loạt hoặc tự xóa dữ liệu chưa xác minh.
3. **Hỗ trợ cùng người điều phối sự cố:** truyền đạt nội dung đã xác minh cho đúng người bị ảnh hưởng theo quy trình đã duyệt, hướng dẫn kiểm tra lịch đúng; phân biệt điều đã biết và điều đang kiểm tra.
4. **Kỹ thuật, hỗ trợ và người phụ trách phát hành:** sửa nguyên nhân, kiểm tra lại luồng và trạng thái các tác vụ, rồi đánh giá mở lại phạm vi nhỏ đã xác minh; người có thẩm quyền duyệt quyết định và ghi bằng chứng.

Hai bằng chứng tối thiểu: (a) đã xác định và đối soát phạm vi lịch/người nhận/tác vụ chờ, có phương án khắc phục cho thông báo đã gửi; (b) kiểm tra xác nhận nguyên nhân đã được xử lý, cách dừng vẫn có hiệu lực và hỗ trợ sẵn sàng cho phạm vi mở lại. Quay lại mã không đủ vì hậu quả đã ra ngoài hệ thống.

### Bài 4

Một đáp án hợp lý là phiếu sau; có thể chọn phạm vi nhỏ hơn nếu vẫn giải thích được bằng chứng sẽ thu được.

| Trường | Nội dung mẫu |
|---|---|
| Mục tiêu | Kiểm chứng tổ chức dùng quy trình đơn giản tự hoàn thành duyệt chi phí, ghi rõ khi nào phải nhờ trợ giúp |
| Phạm vi | Chọn 4 trong 8 tổ chức đơn giản có cơ hội sử dụng trong thời gian quan sát, ghi tiêu chí chọn; loại 4 tổ chức tích hợp khỏi đợt này, chưa mở các tổ chức còn lại |
| Chiến lược | Pilot theo lời mời ở cấp tổ chức rồi mở theo đợt; không chia người duyệt/người gửi trong cùng tổ chức. Không mở cả 60 vì chưa biết tự phục vụ và hỗ trợ chỉ theo sát được 4 |
| Trước mở | Xác nhận bằng chứng phân quyền, dữ liệu và cách dừng áp dụng cho 4 tổ chức được chọn; kiểm tra đo lường chu kỳ, kênh hỗ trợ, người trực, giới hạn và quyền quyết định đã rõ |
| Đo lường | Theo dõi 4 tổ chức qua hai cơ hội dùng hằng tuần; ghi tự hoàn thành, hỗ trợ có làm thay hay chỉ giải thích, lỗi dữ liệu/phân quyền, yêu cầu hỗ trợ/ngày và thời điểm phản hồi. Hai tuần lịch không đủ nếu một tổ chức chưa có giao dịch thực |
| Cổng quyết định | Mở rộng nếu đủ cơ hội quan sát, ít nhất 3/4 tự hoàn thành chu kỳ thứ hai, hỗ trợ không vượt 4 yêu cầu/ngày và phản hồi đúng hạn, không còn tín hiệu chặn. Giữ nếu chưa đủ cơ hội, không đạt khả dụng hoặc vượt công suất nhưng chưa có sự cố buộc dừng; đặt hạn điều tra. Dừng phạm vi liên quan ngay khi xác nhận sự cố nghiêm trọng dữ liệu/phân quyền; dừng rộng hơn nếu chưa cô lập được |
| Chủ trì và khắc phục | PM tổng hợp bằng chứng; kỹ thuật xác nhận dữ liệu và dừng; hỗ trợ theo dõi tải và người bị ảnh hưởng; người trực có quyền dừng theo điều kiện đã chốt. Người phụ trách phát hành duyệt mở rộng/mở lại sau xác nhận của các đầu mối; đây là phân công đề xuất phải thống nhất trước mở |
| Lời hứa | Chỉ mời phạm vi đơn giản đã duyệt, nói rõ giới hạn hỗ trợ và chưa hỗ trợ tích hợp; chưa quảng bá “mọi tổ chức dùng ngay” |

4 tổ chức tự nguyện, quy trình đơn giản có thể kiên nhẫn hơn số đông; mức đạt 3/4 không chứng minh 75% của 60 tổ chức sẽ thành công. Đợt sau chọn tổ chức đơn giản ít được hỗ trợ chủ động hơn và đánh giá lại tiêu chí; tích hợp là nhánh cần kiểm tra riêng trước khi mở, không chỉ tăng số lượng. Giới hạn công suất và tín hiệu nghiêm trọng phải được xét trước mục tiêu tăng trưởng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã triển khai” không đồng nghĩa “đã phát hành” hoặc “đã ra mắt”?
2. Khi nào một thiếu hụt phải chặn phát hành thay vì chỉ giảm kích thước pilot?
3. Vì sao mở cho 5% tài khoản có thể không giới hạn rủi ro ở 5% đối với sản phẩm cộng tác?
4. Nhóm đầu có tỷ lệ hoàn thành cao hơn nhóm sau: vì sao chưa thể kết luận tính năng gây ra khác biệt đó?
5. Điều gì xảy ra nếu tính năng dùng hằng tháng nhưng nhóm chỉ quan sát hai ngày không có lỗi?
6. Nhãn beta và khả năng quay lại phiên bản cũ không thay thế được những trách nhiệm nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Ba quyết định có đối tượng khác nhau:** triển khai đưa mã/cấu hình vào môi trường; phát hành cho phép nhóm người dùng truy cập; ra mắt truyền đạt lời hứa ra thị trường. Tách chúng giúp tránh truyền thông khả năng chưa phục vụ được.
2. **Khi rủi ro không chấp nhận được vẫn tồn tại**, như chưa xác minh cô lập dữ liệu khách hàng hoặc không biết xử lý hậu quả nghiêm trọng. Nhóm nhỏ chỉ giảm một phần phạm vi, không làm hành vi gây hại trở thành được phép; cần xử lý thiếu hụt hoặc loại đối tượng/luồng liên quan trước.
3. **Ranh giới tài khoản có thể không phải ranh giới ảnh hưởng:** một đội phải cùng quy trình, tác vụ nền hoặc dữ liệu dùng chung có thể chạm đến người chưa được mở. Phải chọn đơn vị cô lập theo tương tác và luồng dữ liệu thực tế, chẳng hạn cả tổ chức.
4. **Hai nhóm có thể khác về thời điểm, động lực, hỗ trợ và đặc điểm.** Phát hành theo đợt quản lý rủi ro, không tự tạo ra đối chứng phù hợp; kết luận nhân quả cần thiết kế đánh giá riêng.
5. **Có thể chưa ai có cơ hội dùng luồng cần kiểm chứng.** Không lỗi trong hai ngày không phải bằng chứng sẵn sàng; giữ nguyên và quan sát đủ cơ hội sử dụng theo câu hỏi học, đồng thời xem chất lượng dữ liệu đo.
6. **Vẫn phải bảo vệ quyền truy cập/dữ liệu, thông báo đúng giới hạn, hỗ trợ và khắc phục hậu quả.** Beta không phải sự đồng ý cho mọi rủi ro; quay lại mã không thu hồi thông báo hoặc khôi phục mọi thay đổi dữ liệu, nên phải có kế hoạch phục hồi thực tế.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ phạm vi triển khai, quyền dùng và lời hứa truyền thông, không dùng một trạng thái “xong” cho cả ba.
- [ ] Nêu được nhóm mục tiêu, luồng được mở và nhóm/luồng chưa được mở trong đợt này.
- [ ] Liệt kê hậu quả, phạm vi ảnh hưởng, khả năng phát hiện và phục hồi của từng rủi ro chính; điều kiện bắt buộc có bằng chứng đạt.
- [ ] Xác minh đơn vị mở quyền cô lập được tương tác, dữ liệu, tích hợp và tác vụ nền, không chỉ giao diện.
- [ ] Chọn chiến lược kèm lý do và ít nhất một phương án không chọn; phạm vi không vượt công suất hỗ trợ đã xác nhận.
- [ ] Định nghĩa chỉ số, mẫu số, nguồn dữ liệu, nhóm theo dõi và số cơ hội sử dụng cần quan sát trước khi kết luận.
- [ ] Viết điều kiện mở rộng, giữ nguyên, dừng mở mới và thu hẹp/ngừng; tín hiệu nghiêm trọng không bị bù bằng chỉ số sử dụng tốt.
- [ ] Chỉ định người trực, người được dừng ngay, người duyệt mở rộng/mở lại và thời điểm hoặc sự kiện xem xét tiếp.
- [ ] Kiểm tra cách dừng có hiệu lực; có phương án cho dữ liệu đã đổi, tác vụ chờ, thông báo đã gửi và người bị ảnh hưởng khi liên quan.
- [ ] Ghi giới hạn suy rộng từ nhóm đầu, bất định của nhóm kế tiếp và lời hứa truyền thông đúng phạm vi đã duyệt.

## Tổng kết

Không có một nhãn phát hành đúng cho mọi sản phẩm. Câu trả lời tốt là một lựa chọn có điều kiện: đủ nhỏ để kiểm soát hậu quả, đủ thực tế để học điều cần học và đủ rõ để cả nhóm biết lúc nào nên mở tiếp hoặc dừng lại.

## Tài liệu tham khảo

- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): Tra chương về canary để đối chiếu cách giới hạn phạm vi, đánh giá tín hiệu và kiểm soát rủi ro khi tăng lưu lượng; không dùng nó thay cho kiểm chứng giá trị sản phẩm.
- [AWS Builders’ Library — Ensuring rollback safety during deployments](https://builder.aws.com/content/3F04j2yRAAMBuPSPs50xwXZqg01/ensuring-rollback-safety-during-deployments): Tra bài về an toàn khi quay lại thay đổi để phân biệt phục hồi mã với tương thích trạng thái, dữ liệu và tác động của triển khai.
- [Microsoft Azure Well-Architected Framework — Safe deployment practices](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/safe-deployments): Tra hướng dẫn triển khai an toàn trong trụ cột Operational Excellence, đặc biệt phát hành tăng dần, cổng kiểm tra chất lượng và xử lý khi phát hiện vấn đề.
