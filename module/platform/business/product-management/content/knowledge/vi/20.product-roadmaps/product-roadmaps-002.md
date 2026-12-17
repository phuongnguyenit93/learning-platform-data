# Thiết kế roadmap theo kết quả, chủ đề hoặc cơ hội

> **Trọng tâm bài học:** Chọn kết quả, chủ đề hoặc cơ hội làm đơn vị tổ chức roadmap theo quyết định mà người xem cần đưa ra. **Nguyên tắc cốt lõi:** Giữ liên kết từ lựa chọn chiến lược đến bằng chứng và phép đo; giải pháp còn là giả thuyết không được trình bày như cam kết giao hàng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kết quả, chủ đề, cơ hội và đầu ra khi đọc một roadmap.
- Chọn cách tổ chức roadmap phù hợp với đối tượng sử dụng và mức độ hiểu biết hiện tại.
- Viết mục roadmap có phạm vi, bằng chứng, thước đo và điều kiện xem xét lại rõ ràng.
- Chuyển một danh sách tính năng thành các lựa chọn đầu tư có thể kiểm chứng.
- Duy trì nhiều góc nhìn của cùng một roadmap mà không tạo ra các cam kết mâu thuẫn.

## 1. Xác định đơn vị ra quyết định trước khi chọn mẫu trình bày

Một roadmap sản phẩm giúp các bên hiểu đội ngũ sẽ tập trung vào đâu, vì sao điều đó đáng làm và điều gì có thể khiến hướng đi thay đổi. Khi roadmap chỉ có tên tính năng và ngày giao, cuộc thảo luận dễ thu hẹp vào tiến độ, dù đội ngũ chưa chắc tính năng đó giải quyết được vấn đề nào.

Trong quản lý sản phẩm, có ba cách tổ chức roadmap đặc biệt hữu ích:

- **Theo kết quả:** sắp xếp theo những thay đổi cần tạo ra ở hành vi người dùng hoặc hiệu quả kinh doanh.
- **Theo chủ đề:** sắp xếp theo các vùng đầu tư có ý nghĩa chiến lược, đủ rộng để chứa nhiều cách giải quyết.
- **Theo cơ hội:** sắp xếp theo nhu cầu, trở ngại hoặc mong muốn của người dùng mà đội ngũ có bằng chứng để khám phá hoặc giải quyết.

Ba cách này có thể cùng xuất hiện trong một hệ thống. Điều quan trọng là chọn đúng đơn vị để ra quyết định, giữ liên kết giữa vấn đề và kết quả, đồng thời không trình bày giả thuyết thành lời hứa.

### 1.1. Bốn khái niệm dễ bị trộn lẫn

| Khái niệm | Câu hỏi chính | Ví dụ trong một sản phẩm quản lý công việc cho nhóm nhỏ |
|---|---|---|
| Kết quả, hay outcome | Ai cần thay đổi hành vi hoặc đạt lợi ích gì? | Nhiều workspace mới hoàn thành lần phối hợp đầu tiên trong bảy ngày hơn |
| Chủ đề, hay theme | Đội ngũ đầu tư vào vùng vấn đề chiến lược nào? | Khởi đầu cộng tác thuận lợi |
| Cơ hội, hay opportunity | Nhu cầu, trở ngại hoặc mong muốn nào của người dùng đáng giải quyết? | Chủ workspace không biết nên cấp quyền gì khi mời đồng nghiệp đầu tiên |
| Đầu ra, hay output | Đội ngũ tạo hoặc phát hành thứ gì? | Bảng chọn vai trò có mô tả quyền ngay tại bước gửi lời mời |

Một đầu ra có thể hoàn thành đúng hạn nhưng không tạo ra kết quả mong đợi. Ngược lại, một kết quả có thể đạt được bằng nhiều tổ hợp đầu ra, bao gồm cải tiến sản phẩm, thay đổi nội dung hướng dẫn hoặc điều chỉnh quy trình hỗ trợ.

Cụm từ “ra mắt tính năng phân quyền mới” vẫn là đầu ra, kể cả khi được đặt trong cột có tiêu đề “Kết quả”. Cụm từ “cải thiện trải nghiệm” chưa đủ rõ để làm kết quả, vì chưa chỉ ra ai được lợi, thay đổi nào cần quan sát và thế nào là đủ tốt.

### 1.2. Roadmap đứng ở đâu?

Roadmap nối chiến lược với việc thực thi:

```mermaid
flowchart TD
    A["Chiến lược: khách hàng và hướng tạo giá trị"] --> B["Kết quả: thay đổi cần tạo ra"]
    B --> C["Chủ đề: vùng đầu tư và ranh giới"]
    C --> D["Cơ hội: vấn đề có bằng chứng"]
    D --> E["Khám phá: thử nghiệm giải pháp ứng viên"]
    E --> F{"Đủ cơ sở và an toàn để triển khai?"}
    F -->|Có| G["Kế hoạch giao hàng, phát hành và backlog"]
    F -->|Chưa| D
    G --> H["Đo tác động và chỉ số bảo vệ"]
    H --> I{"Tiếp tục, điều chỉnh hay dừng?"}
    I -->|Đổi giải pháp hoặc cơ hội| D
    I -->|Đổi mục tiêu hoặc chiến lược| A
```

Đây là quan hệ định hướng, không phải một chuỗi thác nước phải hoàn tất toàn bộ bước trước mới làm bước sau. Bằng chứng trong thử nghiệm hoặc sau phát hành có thể khiến đội ngũ sửa cơ hội ưu tiên, mục tiêu hoặc cách phân bổ đầu tư.

Roadmap cũng không thay thế các tài liệu khác:

- **Chiến lược** giải thích lựa chọn thị trường, khách hàng và cách tạo lợi thế.
- **Roadmap** thể hiện các lựa chọn đầu tư cùng thứ tự và mức chắc chắn.
- **Backlog** chứa công việc chi tiết có thể thực hiện.
- **Kế hoạch phát hành** phối hợp phạm vi, phụ thuộc và mốc giao hàng cụ thể.

Một tổ chức có thể cần cả bốn. Gộp tất cả vào một bảng thường làm roadmap quá chi tiết nhưng vẫn thiếu lý do ưu tiên.

## 2. Roadmap theo kết quả: bắt đầu bằng thay đổi cần tạo ra

### 2.1. Khi nào cách này hữu ích?

Roadmap theo kết quả phù hợp khi đội ngũ biết hướng chiến lược và có thể quan sát sự thay đổi quan trọng, nhưng muốn giữ quyền lựa chọn giải pháp. Cách này giúp các bên thảo luận về giá trị thay vì sớm thương lượng tên tính năng.

Một mục kết quả nên làm rõ:

1. Nhóm người dùng hoặc phân khúc được ưu tiên.
2. Hành vi, trải nghiệm hoặc hiệu quả cần thay đổi.
3. Chỉ số và cách xác định đối tượng đo.
4. Đường cơ sở, mức mục tiêu và khoảng thời gian đánh giá nếu đã đủ dữ liệu.
5. Chỉ số bảo vệ để tránh đạt mục tiêu bằng cách gây hại ở nơi khác.
6. Giả thuyết về những cơ hội có thể tạo ra thay đổi đó.

Mẫu diễn đạt:

> Đối với [nhóm người dùng], cải thiện [thay đổi mong muốn], được quan sát bằng [chỉ số có định nghĩa], từ [đường cơ sở] hướng tới [mục tiêu] trong [khoảng đánh giá], đồng thời không làm xấu đi [chỉ số bảo vệ].

Không phải mục nào cũng cần nhét toàn bộ chi tiết vào một dòng trên bảng. Có thể dùng tiêu đề ngắn, rồi gắn định nghĩa đo lường và bằng chứng trong thẻ chi tiết.

### 2.2. Kết quả kinh doanh và kết quả người dùng

“Tăng doanh thu” là một kết quả kinh doanh, nhưng thường quá xa hành động của một đội sản phẩm. Đội ngũ cần chỉ ra cơ chế liên hệ với giá trị người dùng:

```text
Chủ workspace thực hiện phối hợp đầu tiên dễ hơn
    → nhiều nhóm thực sự dùng sản phẩm cùng nhau hơn
    → có thể tăng khả năng tiếp tục sử dụng
    → có thể đóng góp vào chuyển đổi trả phí
```

Các mũi tên trên là giả thuyết nhân quả, không tự động là sự thật. Nếu chỉ tối ưu chuyển đổi trả phí bằng một giao diện gây hiểu nhầm, số liệu ngắn hạn có thể tốt lên trong khi giá trị người dùng và niềm tin giảm xuống.

Một mục roadmap tốt giữ cả hai phía:

- Kết quả gần mà đội có thể tác động và học được trong khoảng đánh giá.
- Kết quả xa giải thích vì sao khoản đầu tư có ý nghĩa với tổ chức.

Không cần đưa mọi chỉ số vào cùng một cấp ưu tiên. Có thể dùng một chỉ số chính, một vài chỉ số chẩn đoán và các chỉ số bảo vệ thực sự quan trọng.

### 2.3. Đo kết quả thay vì chỉ đo việc phát hành

Giả sử đội ngũ muốn cải thiện kích hoạt sử dụng. Chỉ số “số màn hình hướng dẫn đã xây” không đo được người dùng có đạt giá trị hay không. Chỉ số “số người bấm tiếp tục” cũng có thể tăng mà không làm tăng số nhóm thực sự cộng tác.

Cần phân biệt:

| Loại chỉ số | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Đầu ra | Đã phát hành bảng chọn vai trò mới | Kiểm tra thực thi |
| Hành vi trung gian | Tỷ lệ workspace gửi được lời mời hợp lệ | Chẩn đoán cơ chế thay đổi |
| Kết quả chính | Tỷ lệ workspace có lần phối hợp đầu tiên trong bảy ngày | Đánh giá tiến triển về giá trị ưu tiên |
| Chỉ số bảo vệ | Tỷ lệ lời mời bị báo là không mong muốn | Ngăn tối ưu sai hướng |

Chỉ số trung gian hữu ích, nhưng chưa đủ để kết luận đã tạo tác động cuối cùng. Tăng số lời mời bằng cách mặc định chọn toàn bộ danh bạ có thể làm số liệu lời mời đẹp hơn và đồng thời gây phiền hà.

### 2.4. Khi chưa có đường cơ sở đáng tin

Không nên tự chọn một con số để mục roadmap trông đầy đủ. Có thể ghi rõ:

> Ưu tiên làm rõ tỷ lệ phối hợp đầu tiên và điểm nghẽn trong hành trình. Hoàn thiện định nghĩa sự kiện, kiểm tra chất lượng dữ liệu và đo một nhóm người dùng đã đủ cửa sổ quan sát trước khi chốt mục tiêu cải thiện.

Trong trường hợp này, cột gần có thể chứa công việc khám phá và đo lường. Hoàn thành công việc đo lường giúp giảm bất định; nó chưa phải bằng chứng rằng trải nghiệm người dùng đã được cải thiện.

## 3. Roadmap theo chủ đề: tạo các vùng đầu tư có trọng tâm

### 3.1. Chủ đề phải mang ý nghĩa lựa chọn

Chủ đề gom các cơ hội hoặc sáng kiến có chung lý do chiến lược. Một chủ đề tốt đủ rộng để không khóa giải pháp, nhưng đủ hẹp để giúp từ chối những việc không liên quan.

So sánh:

| Tên chủ đề | Vấn đề | Cách làm rõ |
|---|---|---|
| Trải nghiệm người dùng | Bao phủ gần như mọi việc | Khởi đầu cộng tác thuận lợi cho nhóm mới |
| AI | Đặt công nghệ lên trước vấn đề | Giảm công sức tổng hợp tiến độ cho trưởng nhóm, nếu bằng chứng xác nhận đây là trở ngại đáng giải quyết |
| Tăng trưởng | Chưa có phân khúc và phạm vi hành vi | Giúp workspace mới đạt giá trị cộng tác ban đầu |
| Chất lượng | Thiếu ranh giới đầu tư | Duy trì sự tin cậy khi nhiều người cùng cập nhật công việc |

Một chủ đề có thể gắn với nhiều kết quả, nhưng phải chỉ rõ kết quả nào là chính trong giai đoạn hiện tại. Nếu chủ đề nào cũng tuyên bố hỗ trợ mọi mục tiêu, đội ngũ không còn cơ sở để phân bổ nguồn lực.

### 3.2. Viết phạm vi bao gồm và không bao gồm

Ví dụ thẻ chủ đề:

```text
Chủ đề: Khởi đầu cộng tác thuận lợi
Đối tượng: Workspace mới của nhóm nhỏ tự đăng ký sử dụng
Kết quả chính: Tăng tỷ lệ có lần phối hợp đầu tiên trong bảy ngày

Bao gồm:
- Hiểu vai trò và quyền khi mời đồng nghiệp đầu tiên.
- Nhận biết trạng thái lời mời.
- Biết bước phối hợp tiếp theo sau khi đồng nghiệp tham gia.

Không bao gồm trong đợt này:
- Hệ thống quản trị danh tính cho doanh nghiệp lớn.
- Thay toàn bộ công cụ quản lý dự án.
- Tự động gửi lời mời hàng loạt để tăng số sự kiện.

Điều kiện rà soát:
- Cơ hội chính không còn được bằng chứng ủng hộ.
- Chi phí phụ thuộc vượt khả năng của đội trong giai đoạn đầu tư.
- Chỉ số bảo vệ cho thấy người dùng bị gây phiền hoặc hiểu sai quyền.
```

Ranh giới này giúp tránh việc gắn nhãn chủ đề cho mọi yêu cầu đến sau. Chỉ vì một tính năng có liên quan xa đến cộng tác không có nghĩa là nó thuộc khoản đầu tư đang ưu tiên.

### 3.3. Ưu điểm và rủi ro của cách tổ chức theo chủ đề

Chủ đề phù hợp cho thảo luận danh mục đầu tư, phối hợp nhiều đội và giải thích chiến lược. Nó cũng có thể duy trì được sự liên tục khi các giải pháp bên dưới thay đổi.

Rủi ro lớn nhất là trở thành một “chiếc ô” quá rộng. Nếu không có kết quả, phạm vi và bằng chứng, tên chủ đề đẹp có thể che giấu một danh sách tính năng không thay đổi. Một rủi ro khác là duy trì chủ đề vô thời hạn, khiến đội ngũ tiếp tục chi nguồn lực chỉ vì chưa bao giờ định nghĩa điều kiện kết thúc.

Mỗi lần rà soát, cần hỏi:

- Chủ đề còn gắn với ưu tiên chiến lược hiện tại không?
- Những cơ hội nào bên trong đã được giải quyết, bị bác bỏ hoặc chưa đủ bằng chứng?
- Có nên thu hẹp, tạm dừng hoặc đóng chủ đề để dành nguồn lực cho vùng khác?

## 4. Roadmap theo cơ hội: ưu tiên vấn đề trước khi chốt giải pháp

### 4.1. Cơ hội là gì?

Trong bài này, cơ hội là một nhu cầu, trở ngại hoặc mong muốn cụ thể của người dùng mà việc giải quyết có thể đóng góp vào kết quả sản phẩm. Cơ hội phải có ngữ cảnh: ai gặp, trong tình huống nào, muốn làm gì và đang bị cản trở ra sao.

Ví dụ:

> Khi mời đồng nghiệp đầu tiên vào workspace, người quản trị chưa chắc vai trò nào cho phép đồng nghiệp thực hiện công việc cần thiết mà không cấp quyền quá rộng.

Đây là một cơ hội có thể nghiên cứu. Các phương án như mô tả quyền ngắn gọn, gợi ý vai trò theo công việc hoặc mẫu cấu hình đều là giải pháp ứng viên.

Ngược lại:

- “Cần xây bảng phân quyền mới” đã khóa vào một giải pháp.
- “Có đối thủ vừa thêm phân quyền” là tín hiệu cạnh tranh, chưa xác nhận vấn đề của người dùng mục tiêu.
- “Khách hàng đề nghị thêm nút sao chép” là một yêu cầu đầu vào. Cần tìm hiểu họ đang muốn hoàn thành việc gì trước khi coi nút đó là mục roadmap.

### 4.2. Cấu trúc một thẻ cơ hội

| Thành phần | Nội dung cần ghi |
|---|---|
| Người dùng và bối cảnh | Nhóm nào, ở giai đoạn hành trình nào? |
| Nhu cầu hoặc trở ngại | Người dùng muốn làm gì, gặp khó khăn gì? |
| Bằng chứng | Phỏng vấn, quan sát, phản hồi hỗ trợ, dữ liệu hành vi; nêu giới hạn mẫu |
| Liên hệ với kết quả | Vì sao xử lý cơ hội có thể giúp đạt mục tiêu? |
| Bất định | Điều gì còn chưa biết về mức phổ biến, nguyên nhân hoặc khả năng tác động? |
| Giải pháp ứng viên | Các phương án có thể thử, chưa mặc định là cam kết xây dựng |
| Bước kiểm chứng tiếp theo | Thử điều gì, học điều gì và ai chịu trách nhiệm? |
| Điều kiện tiếp tục hoặc dừng | Bằng chứng nào đủ để đầu tư thêm hoặc đổi hướng? |

Số người nêu một vấn đề trong phỏng vấn không tự động là tỷ lệ vấn đề đó trong toàn bộ tập khách hàng. Dữ liệu hành vi cho biết điểm rơi rụng; nó cũng không tự giải thích được động cơ của người dùng. Cần kết hợp bằng chứng phù hợp với câu hỏi đang cần trả lời.

### 4.3. Nhìn cơ hội theo cấu trúc thay vì một hàng dài

Có thể nhóm cơ hội thành các nhánh:

```text
Kết quả: Nhiều workspace có lần phối hợp đầu tiên trong bảy ngày
|
+-- Mời đúng người với quyền phù hợp
|   +-- Không hiểu khác biệt giữa các vai trò
|   +-- Lo cấp quyền quá rộng cho người được mời
|
+-- Đưa đồng nghiệp vào workspace thành công
|   +-- Không biết lời mời đã đến hay chưa
|   +-- Đồng nghiệp không hiểu lời mời liên quan đến công việc nào
|
+-- Bắt đầu phối hợp sau khi tham gia
    +-- Không biết giao công việc đầu tiên ở đâu
```

Cấu trúc trên là một mô hình làm việc, không phải bản đồ đã đúng sẵn. Các cơ hội có thể trùng lặp hoặc liên hệ với nhau. Đội ngũ cần kiểm tra xem có đang mô tả cùng một nguyên nhân bằng nhiều cách rồi tính giá trị lặp lại hay không.

Roadmap không nhất thiết hiển thị toàn bộ cây. Có thể chỉ đưa lên những cơ hội được chọn để khám phá hoặc đầu tư tiếp, kèm liên kết tới cấu trúc chi tiết.

### 4.4. Khi nào nên dùng roadmap theo cơ hội?

Cách này đặc biệt hữu ích khi:

- Đội ngũ hiểu mục tiêu nhưng chưa chắc nguyên nhân gây trở ngại.
- Có nhiều yêu cầu tính năng cạnh tranh và cần quay về nhu cầu gốc.
- Sản phẩm đang khám phá phân khúc hoặc hành trình mới.
- Các giải pháp hiện tại thường hoàn thành nhưng không tạo tác động như mong đợi.

Nếu người xem cần biết mốc tích hợp cụ thể để phối hợp vận hành, chỉ liệt kê cơ hội là chưa đủ. Cần bổ sung phần giải pháp đã chọn, các phụ thuộc và kế hoạch giao hàng, nhưng vẫn giữ rõ phần nào đang được khám phá.

## 5. Chọn cách tổ chức theo quyết định cần hỗ trợ

Không có một định dạng tốt nhất cho mọi người xem. Hãy bắt đầu bằng câu hỏi: người đọc cần quyết định điều gì sau khi xem roadmap?

| Tình huống | Góc nhìn nên ưu tiên | Thông tin cần bổ sung |
|---|---|---|
| Lãnh đạo chọn vùng đầu tư giữa nhiều đội | Chủ đề gắn với kết quả | Nguồn lực, đánh đổi, rủi ro và phần chưa được ưu tiên |
| Đội sản phẩm chịu trách nhiệm cải thiện một hành trình | Kết quả và các cơ hội đóng góp | Định nghĩa chỉ số, bằng chứng, thử nghiệm |
| Nhóm khám phá chưa biết nên xây gì | Cơ hội | Mức độ hiểu vấn đề, giả thuyết, bước học tiếp theo |
| Nhóm vận hành cần chuẩn bị cho thay đổi đã chọn | Góc nhìn giao hàng liên kết với roadmap | Phạm vi phát hành, phụ thuộc, khoảng dự báo và người phụ trách |
| Khách hàng hỏi về định hướng | Chủ đề hoặc kết quả phù hợp để chia sẻ | Phân biệt định hướng với cam kết đã được phê duyệt; không lộ dữ liệu nội bộ |

Một giải pháp thực tế là dùng các lớp liên kết:

```text
Chủ đề: Khởi đầu cộng tác thuận lợi
  └─ Kết quả: Tăng tỷ lệ phối hợp đầu tiên trong bảy ngày
       └─ Cơ hội: Chưa hiểu vai trò khi mời đồng nghiệp
            └─ Giải pháp ứng viên: Giải thích quyền ngay tại bước mời
                 └─ Thử nghiệm và công việc triển khai
```

Không phải mọi tổ chức đều dùng đúng thứ tự phân cấp này. Một kết quả có thể cần nhiều chủ đề; một chủ đề có thể đóng góp vào nhiều kết quả. Khi dùng quan hệ nhiều-nhiều, hãy ghi kết quả chính cho mỗi khoản đầu tư và không cộng gộp dự báo tác động như thể các khoản đầu tư hoàn toàn độc lập.

Cấu trúc hỗn hợp chỉ hữu ích khi giữ được tính nhất quán. Nếu một dòng là “tăng kích hoạt”, dòng tiếp là “thêm bộ lọc” và dòng thứ ba là “cải thiện AI”, người đọc không biết đang so sánh kết quả, giải pháp hay công nghệ. Hãy phân lớp hoặc ghi nhãn rõ loại mục.

## 6. Từ danh sách tính năng đến một roadmap có lý do ưu tiên

### Bước 1: Chốt câu hỏi chiến lược và giới hạn

Xác định:

- Nhóm khách hàng nào được ưu tiên trong giai đoạn này?
- Vấn đề hoặc lợi thế nào có ý nghĩa với định vị sản phẩm?
- Nguồn lực và năng lực nào thực sự có sẵn?
- Cam kết đã có, nghĩa vụ bắt buộc hoặc phụ thuộc nào giới hạn lựa chọn?
- Khoảng thời gian nào đủ để học và quan sát kết quả?

Nếu phục vụ mọi phân khúc trong cùng một dòng roadmap, đội ngũ có thể trộn lẫn các nhu cầu trái ngược. Ví dụ, nhóm nhỏ tự đăng ký và doanh nghiệp có quy trình kiểm soát quyền chặt chẽ có thể cần hai cách tiếp cận khác nhau.

### Bước 2: Truy ngược từng yêu cầu về vấn đề

Với mỗi tính năng đang được đề nghị, hỏi:

1. Ai yêu cầu và họ đang cố hoàn thành việc gì?
2. Trở ngại hiện tại là gì? Có ví dụ quan sát được không?
3. Vì sao giải quyết trở ngại này quan trọng hơn các việc khác?
4. Tính năng được đề nghị là phương án duy nhất hay chỉ là một phương án?
5. Bằng chứng nào cho thấy việc đó có thể đóng góp vào kết quả?

Một yêu cầu có thể dẫn tới một cơ hội; nhiều yêu cầu khác nhau cũng có thể cùng chỉ về một cơ hội. Không cần giữ nguyên số lượng dòng sau khi chuyển đổi.

### Bước 3: Chọn kết quả và định nghĩa phép đo

Xác định chỉ số chính trước khi viết mục tiêu số. Chốt sự kiện, mẫu số, phân khúc và cửa sổ đo. Nếu chưa có dữ liệu tin cậy, ghi nhận rõ công việc cần làm để có đường cơ sở.

Chọn mục tiêu theo mức cải thiện có ý nghĩa và khả năng học, thay vì dựa vào một con số tròn. Mục tiêu thể hiện hướng trách nhiệm; nó không bảo đảm tác động chắc chắn của một tính năng chưa được thử.

### Bước 4: Nhóm thành chủ đề, chọn cơ hội và nêu đánh đổi

Đánh giá các cơ hội theo:

- Mức phù hợp với chiến lược và nhóm người dùng ưu tiên.
- Mức nghiêm trọng, tần suất và phạm vi ảnh hưởng có bằng chứng.
- Khả năng đóng góp vào kết quả chính.
- Mức bất định cần giảm trước khi xây.
- Chi phí, phụ thuộc và năng lực thực hiện.
- Rủi ro, tính tiếp cận và tác động đến những nhóm người dùng khác.

Điểm số có thể hỗ trợ thảo luận nhưng không thay thế lý do lựa chọn. Đừng tạo cảm giác chính xác bằng cách nhân các ước lượng rất yếu. Nếu một giả định quyết định toàn bộ thứ tự ưu tiên, hãy kiểm chứng giả định đó trước hoặc thể hiện rõ mức tin cậy thấp.

Ghi cả phần **chưa làm**. Một roadmap chỉ liệt kê việc được chọn mà không thể hiện đánh đổi thường khiến các bên tưởng mọi yêu cầu khác vẫn sẽ được làm trong cùng giai đoạn.

### Bước 5: Sắp xếp theo mức sẵn sàng và phụ thuộc

Có thể dùng ba khoảng:

- **Hiện tại:** phạm vi đầu tư gần đã được chọn, có người chịu trách nhiệm và khả năng thực hiện. Cần phân biệt phần đang khám phá với phần đang triển khai.
- **Tiếp theo:** ứng viên được ưu tiên nhưng còn điều kiện cần thỏa mãn; chưa mặc định bắt đầu ngay khi việc hiện tại kết thúc.
- **Về sau:** hướng có tiềm năng, bằng chứng còn ít hoặc chưa có nguồn lực; không phải lịch giao hàng ẩn.

Ba khoảng trên không tự tương ứng với ba tháng hay ba quý. Nếu người đọc cần mốc thời gian, phải định nghĩa khoảng dự báo và mức chắc chắn trực tiếp.

Độ ưu tiên và thứ tự thực hiện cũng không hoàn toàn giống nhau. Một cơ hội có giá trị cao có thể cần công việc nền tảng trước. Khi đó, ghi quan hệ phụ thuộc thay vì làm như công việc nền tảng tự nó là kết quả người dùng.

### Bước 6: Định nghĩa điểm xem xét lại

Mỗi mục cần có một lần xem xét dựa trên sự kiện hoặc thời điểm phù hợp, chẳng hạn:

- Sau khi hoàn tất vòng quan sát người dùng đã xác định.
- Khi có dữ liệu đầy đủ cho một nhóm đã đi hết cửa sổ đo.
- Khi phụ thuộc quan trọng được xác nhận hoặc bị trì hoãn.
- Khi chỉ số bảo vệ vượt ngưỡng đã thống nhất.
- Khi chiến lược hoặc nguồn lực thay đổi đáng kể.

Thảo luận trước các quyết định có thể xảy ra: tiếp tục, mở rộng, thu hẹp, thay giải pháp, tạm dừng hoặc bỏ mục. Nếu mọi kết quả thử nghiệm đều dẫn tới “tiếp tục xây”, việc kiểm chứng không thực sự ảnh hưởng đến roadmap.

## 7. Sản phẩm mẫu: một tập quyết định, ba góc nhìn

Toàn bộ dữ kiện dưới đây là **tình huống giả lập để học**, không phải số liệu thị trường hay chuẩn tham chiếu cho sản phẩm khác.

### 7.1. Bối cảnh và đường cơ sở

Sản phẩm quản lý công việc phục vụ nhóm nhỏ tự đăng ký. Đội ngũ chọn ưu tiên giá trị cộng tác ban đầu thay vì mở rộng chức năng quản trị cho doanh nghiệp lớn.

Một **workspace đủ điều kiện** trong ví dụ là workspace sản xuất mới, tự đăng ký, thuộc phân khúc nhóm nhỏ; loại trừ môi trường thử nội bộ, tài khoản kiểm thử và dữ liệu trùng. Định nghĩa phân khúc và quy tắc loại trừ phải được giữ nhất quán khi so sánh.

**Lần phối hợp đầu tiên** được ghi nhận khi trong bảy ngày kể từ lúc workspace được tạo:

1. Chủ workspace tạo dự án đầu tiên.
2. Ít nhất một đồng nghiệp chấp nhận lời mời.
3. Có ít nhất một công việc trong dự án được giao cho đồng nghiệp đã tham gia đó.

Nhóm quan sát đã đủ bảy ngày gồm 500 workspace. Các bước trong bảng là tập con lồng nhau, theo đúng thứ tự của hành trình giả lập:

| Bước đã đạt trong bảy ngày | Số workspace | Tỷ lệ trên 500 workspace đủ điều kiện |
|---|---:|---:|
| Tạo dự án đầu tiên | 350 | 70% |
| Sau đó gửi ít nhất một lời mời hợp lệ | 300 | 60% |
| Sau đó có ít nhất một đồng nghiệp chấp nhận lời mời | 250 | 50% |
| Sau đó giao công việc cho đồng nghiệp đã tham gia | 200 | 40% |

Chỉ số chính:

```text
Tỷ lệ phối hợp đầu tiên trong bảy ngày
= Số workspace đủ điều kiện đạt cả ba điều kiện trong bảy ngày
  / Số workspace đủ điều kiện đã có đủ bảy ngày để quan sát

Đường cơ sở = 200 / 500 = 40%
```

Không đưa workspace mới tạo hôm qua vào mẫu số bảy ngày đầy đủ. Nếu không, chỉ số có thể giảm chỉ vì có nhiều người dùng mới chưa đủ thời gian thực hiện hành vi.

Từ phỏng vấn có chủ đích 12 chủ workspace gặp trở ngại ở giai đoạn mời đồng nghiệp:

- 7 người mô tả chưa hiểu nên chọn vai trò nào.
- 5 người mô tả không biết lời mời đã được người nhận nhận biết hay chưa.
- Một người có thể nhắc đến cả hai vấn đề. Không cộng hai con số để suy ra có 12 trường hợp riêng biệt.

Mẫu phỏng vấn này giúp hình thành và làm rõ cơ hội. Nó chưa cho phép kết luận rằng 7/12 hay 5/12 toàn bộ workspace đều gặp cùng vấn đề.

### 7.2. Góc nhìn theo kết quả

| Khoảng | Mục roadmap | Đo lường và điều kiện |
|---|---|---|
| Hiện tại | Giúp workspace mới đạt lần phối hợp đầu tiên trong bảy ngày | Đường cơ sở 40%; mục tiêu làm việc là 55% cho các nhóm đủ cửa sổ đo trong đợt đánh giá tám tuần; ưu tiên kiểm chứng điểm nghẽn mời đồng nghiệp |
| Tiếp theo | Giúp các nhóm đã phối hợp một lần quay lại cộng tác | Chưa chốt mục tiêu số; cần định nghĩa hành vi quay lại, đo đường cơ sở và xác nhận đây là điểm nghẽn tiếp theo |
| Về sau | Giúp nhóm đang phát triển duy trì khả năng kiểm soát quyền | Cần nghiên cứu thêm phân khúc và mức phù hợp với định vị; chưa cam kết giải pháp hay thời điểm |

Mốc tám tuần ở dòng đầu là khoảng đánh giá của ví dụ, không phải cam kết rằng mọi thay đổi sẽ được phát hành vào cùng ngày. Nhóm kết thúc đợt đăng ký phải có đủ bảy ngày quan sát trước khi đưa vào phép đo cuối cùng.

Từ 40% lên 55% là tăng **15 điểm phần trăm**, tương đương mức tăng tương đối **37,5%** so với đường cơ sở:

```text
(55% - 40%) / 40% = 37,5%
```

Nếu mẫu số vẫn là 500, 55% tương ứng 275 workspace, nhiều hơn 75 workspace so với 200. Đây chỉ là quy đổi để hình dung quy mô; không giả định rằng đợt đo tiếp theo nhất định có đúng 500 workspace.

Các chỉ số bảo vệ trong ví dụ cần được định nghĩa trước khi thử nghiệm: lời mời bị báo không mong muốn, yêu cầu hỗ trợ liên quan đến cấp sai quyền và lỗi kỹ thuật khi gửi lời mời. Nếu chưa có đường cơ sở hoặc cách đo ổn định, đó là điều kiện cần xử lý trước khi mở rộng, không phải phần có thể bỏ qua.

### 7.3. Góc nhìn theo chủ đề

| Khoảng | Chủ đề | Kết quả chính | Ranh giới |
|---|---|---|---|
| Hiện tại | Khởi đầu cộng tác thuận lợi | Phối hợp đầu tiên trong bảy ngày | Bước mời, hiểu quyền và bắt đầu giao việc; chưa làm quản trị danh tính cấp doanh nghiệp |
| Tiếp theo | Duy trì nhịp làm việc chung | Quay lại cộng tác sau lần đầu | Chỉ đầu tư sau khi có bằng chứng về nhu cầu và định nghĩa kết quả |
| Về sau | Kiểm soát khi nhóm lớn lên | Chưa chốt | Cần xác nhận phân khúc; chưa phải cam kết mở rộng sang mọi doanh nghiệp |

Bảng này phục vụ thảo luận vùng đầu tư. Nó không chứng minh rằng cả ba chủ đề đều sẽ được triển khai. Nếu dữ liệu cho thấy chiến lược cần thay đổi, chủ đề “Về sau” có thể bị loại.

### 7.4. Góc nhìn theo cơ hội

| Trạng thái quyết định | Cơ hội | Bằng chứng hiện có | Bước tiếp theo |
|---|---|---|---|
| Đang khám phá trong khoản đầu tư hiện tại | Người mời chưa chắc nên chọn vai trò nào | 7/12 phỏng vấn có chủ đích; dữ liệu hành trình cho thấy có rơi rụng ở bước mời nhưng chưa chứng minh nguyên nhân | Quan sát nhiệm vụ chọn quyền trên nguyên mẫu và kiểm tra hiểu biết của người dùng |
| Ứng viên tiếp theo, chưa cam kết xây | Người mời không biết lời mời đã được nhận biết hay chưa | 5/12 phỏng vấn; chưa rõ tỷ lệ phổ biến | Phân tích trạng thái lời mời và quan sát cách người dùng xử lý khi chờ đồng nghiệp |
| Cần thu thập thêm bằng chứng | Nhóm không biết nên làm gì sau khi đồng nghiệp tham gia | 250 workspace đạt bước chấp nhận lời mời, 200 đạt bước giao việc; chưa rõ lý do 50 workspace còn lại không đi tiếp | Nghiên cứu nhóm dừng ở bước này; kiểm tra có phải mọi nhóm đều cần cùng một kiểu giao việc |

Không suy ra rằng 50 workspace ở bước cuối đều bị lỗi giao diện. Họ có thể chưa có công việc phù hợp, hiểu sản phẩm khác kỳ vọng hoặc bị cản trở bởi một nguyên nhân chưa quan sát được.

### 7.5. Từ cơ hội tới thử nghiệm và triển khai

Với cơ hội “chưa chắc nên chọn vai trò nào”, đội ngũ có thể cân nhắc:

- Mô tả quyền bằng ngôn ngữ công việc ngay cạnh lựa chọn.
- Gợi ý một vai trò theo tác vụ người được mời cần làm, vẫn cho người mời xác nhận.
- Cho xem trước quyền thực tế trước khi gửi.

Trước khi xây đầy đủ, một vòng thử nguyên mẫu có thể kiểm tra người dùng có chọn được vai trò phù hợp và giải thích đúng lựa chọn hay không. Phải đặt tiêu chí quan sát và điều kiện dừng trước khi diễn giải kết quả, đặc biệt khi có nguy cơ cấp quyền quá rộng.

Một thử nghiệm sử dụng nguyên mẫu chỉ cho biết thêm về mức hiểu và khả năng thực hiện nhiệm vụ trong bối cảnh thử. Nó không chứng minh rằng tỷ lệ phối hợp bảy ngày sẽ tăng đến 55%.

Nếu giải pháp vượt qua các kiểm tra ban đầu và đủ an toàn để thử trong sản phẩm, đội có thể dùng thử nghiệm đối chứng ngẫu nhiên khi khả thi hoặc thiết kế đánh giá phù hợp khác. Cần xác định đơn vị phân nhóm để tránh các thành viên cùng workspace nhận trải nghiệm mâu thuẫn, cách theo dõi chỉ số bảo vệ và thời gian thu thập đủ dữ liệu. So sánh trước-sau đơn giản phải thận trọng với thay đổi nguồn người dùng, chiến dịch thu hút hoặc yếu tố theo thời gian.

Sau phát hành, một trong các quyết định hợp lý có thể là:

- Giữ giải pháp nếu có bằng chứng tạo giá trị và không vi phạm chỉ số bảo vệ.
- Điều chỉnh nếu người dùng hiểu quyền tốt hơn nhưng điểm nghẽn chính vẫn nằm ở nơi khác.
- Dừng hoặc hoàn tác nếu giải pháp làm tăng cấp sai quyền hay gây rối hành trình.
- Chuyển sang cơ hội khác nếu giả thuyết ban đầu không được ủng hộ.

Hoàn thành phát hành là một mốc thực thi. Đóng vòng học hỏi còn đòi hỏi xem xét kết quả và ghi quyết định tiếp theo.

### 7.6. Bộ quyết định đầu ra có thể dùng để rà soát

Ba bảng ở mục 7.2–7.4 là các góc nhìn của cùng khoản đầu tư. Thẻ dưới đây bổ sung người phụ trách, trạng thái và quy tắc xử lý để biến chúng thành một sản phẩm quản lý có thể vận hành, thay vì ba bản trình chiếu độc lập. Các vai trò và quy tắc là **thiết kế đề xuất cho tình huống giả lập**, không phải kết quả thử nghiệm đã xảy ra.

| Trường | Giá trị đã điền cho khoản đầu tư hiện tại |
|---|---|
| Mã liên kết | Chủ đề TH-01 → Kết quả OUT-01 → Cơ hội OPP-01; dùng cùng mã trong mọi góc nhìn |
| TH-01 | Khởi đầu cộng tác thuận lợi; bao gồm hiểu quyền, bước mời và bắt đầu giao việc; không bao gồm quản trị danh tính cấp doanh nghiệp |
| OUT-01 | Workspace mới của nhóm nhỏ tự đăng ký đạt lần phối hợp đầu tiên trong bảy ngày; đường cơ sở 200/500 = 40%; mục tiêu làm việc 55% trong đợt đánh giá tám tuần |
| OPP-01 | Chủ workspace chưa chắc nên chọn vai trò nào khi mời đồng nghiệp đầu tiên; bằng chứng 7/12 phỏng vấn có chủ đích, chưa phải ước lượng mức phổ biến |
| Trạng thái | Hiện tại / Đang khám phá; chưa phê duyệt giải pháp cụ thể hoặc ngày phát hành |
| Giải pháp ứng viên | Mô tả quyền theo công việc; gợi ý vai trò có xác nhận; xem trước quyền trước khi gửi |
| Người chịu trách nhiệm | PM quản lý OUT-01 và nhật ký quyết định; thiết kế phụ trách quan sát nguyên mẫu; phân tích xác minh phép đo; kỹ thuật xác minh quyền và khả năng hoàn tác |
| Bước tiếp theo | Quan sát nhiệm vụ chọn vai trò và yêu cầu người thử giải thích quyền đã cấp; kiểm tra ghi nhận sự kiện ở cấp workspace trước khi thử trong sản phẩm |
| Phụ thuộc và bảo vệ | Chưa mở rộng nếu chưa kiểm tra dữ liệu lời mời, đường cơ sở và giới hạn chấp nhận của chỉ số bảo vệ; không chấp nhận lỗi cấp quyền vượt lựa chọn đã xác nhận |
| Điểm rà soát | Sau vòng quan sát nguyên mẫu; trước quyết định thử trong sản phẩm; khi cohort đã đủ bảy ngày; ngay khi có dấu hiệu vi phạm quyền |
| Quyết định chưa làm | Chưa xây toàn bộ bảng phân quyền, chưa triển khai email nhắc hàng loạt và chưa cam kết mục “Về sau” |

Quy tắc nghiệm thu quyết định dùng dạng **Given–When–Then**:

| Mã | Given — điều kiện | When — sự kiện | Then — xử lý bắt buộc |
|---|---|---|---|
| R1 | OPP-01 còn ở trạng thái khám phá | Tạo góc nhìn cho khách hàng | Chỉ nêu định hướng giúp nhóm mới cộng tác; không ghi tên giải pháp hoặc ngày giao như cam kết đã duyệt |
| R2 | Nguyên mẫu giúp người thử chọn và giải thích đúng quyền | Đội xin chuyển sang thử trong sản phẩm | Đánh giá tiếp độ an toàn, dữ liệu và thiết kế đánh giá; không kết luận đã đạt mục tiêu 55% |
| R3 | Có cohort chưa đủ bảy ngày quan sát | Tổng hợp kết quả OUT-01 | Tách cohort chưa trưởng thành khỏi phép đo bảy ngày; công bố tử số, mẫu số và quy tắc loại trừ cho phần đủ cửa sổ |
| R4 | Phát hiện hệ thống cấp quyền rộng hơn lựa chọn đã xác nhận | Đang thử trong sản phẩm | Dừng mở rộng, cô lập hoặc hoàn tác thay đổi theo phương án đã duyệt, kiểm tra tác động và chỉ thử lại sau khi lỗi được xác minh đã sửa |
| R5 | Dữ liệu mời không đáng tin hoặc phụ thuộc bị hoãn | Đến điểm rà soát roadmap | Đưa việc xác minh nền tảng lên trước, cập nhật trạng thái và kỳ vọng; không đổi ước lượng thành ngày chắc chắn để lấp chỗ trống |

### 7.7. Vì sao thiết kế như vậy và xử lý trường hợp biên

1. **Một mã cho một quyết định:** TH-01, OUT-01 và OPP-01 giữ quan hệ giữa ba góc nhìn. Khi bằng chứng đổi, cập nhật trạng thái gốc rồi cập nhật các góc nhìn, tránh bản bán hàng hứa xây trong khi đội vẫn khám phá.
2. **Kết quả đi cùng cơ hội nhưng tách khỏi giải pháp:** 55% đặt hướng đánh giá cho OUT-01; danh sách giải pháp vẫn có thể thay. Đội không phải giữ một bảng phân quyền kém hiệu quả chỉ vì nó từng xuất hiện trên bản trình bày.
3. **Tách điều kiện học và điều kiện mở rộng:** vượt kiểm tra nguyên mẫu chỉ giảm bất định về khả năng hiểu quyền. Dữ liệu hành vi đủ cửa sổ và chỉ số bảo vệ mới cho phép đánh giá tác động sau khi thay đổi tới người dùng.
4. **Nêu việc chưa làm và người ra quyết định:** giới hạn phân khúc bảo vệ nguồn lực; PM chịu trách nhiệm giữ trạng thái nhất quán, còn quyết định thử cần đủ kiểm tra của thiết kế, phân tích và kỹ thuật.

**Nhánh biên:** nếu số workspace mới tăng mạnh vào cuối đợt tám tuần, nhiều nhóm chưa đủ bảy ngày. Không coi họ là thất bại và cũng không bỏ họ một cách không giải thích: báo riêng số cohort đang chờ, đánh giá phần đã trưởng thành và bổ sung lần đọc cuối sau khi cohort cuối đủ cửa sổ. Nếu xuất hiện lỗi quyền như R4, xử lý an toàn trước cả khi đủ dữ liệu để đánh giá kết quả; không chờ chỉ số chính có ý nghĩa thống kê mới dừng lỗi quyền đã xác nhận.

## 8. Thể hiện bất định, phụ thuộc và cam kết một cách trung thực

### 8.1. Dùng nhãn có ý nghĩa thống nhất

Các trạng thái có thể gồm:

| Nhãn | Ý nghĩa |
|---|---|
| Cần làm rõ | Chưa đủ bằng chứng về vấn đề hoặc đối tượng |
| Đang khám phá | Đã chọn học thêm; chưa chốt giải pháp |
| Đã chọn hướng giải quyết | Có cơ sở để đầu tư; phạm vi và dự báo có thể còn thay đổi |
| Đang triển khai | Có giải pháp, phạm vi và nhóm thực hiện cụ thể |
| Đang đo tác động | Đã cung cấp thay đổi cho đối tượng xác định, đang thu thập kết quả |
| Tạm dừng hoặc kết thúc | Có quyết định cùng lý do; không còn nằm trong kế hoạch đang hoạt động |

Không dùng nhãn “đã chọn” như một cam kết giao hàng nếu các bên chưa thống nhất điều đó. Định nghĩa nhãn ngay trong hệ thống giúp tránh việc người xem diễn giải “Tiếp theo” thành một hạn giao chắc chắn.

Mức tin cậy cũng nên tách theo câu hỏi. Đội có thể rất tin vấn đề tồn tại, chỉ tin vừa phải vào giải pháp và chưa có cơ sở vững để dự báo ngày hoàn tất. Một nhãn “độ tin cậy cao” duy nhất che mất các khác biệt này.

### 8.2. Giữ chỗ cho công việc nền tảng và bắt buộc

Roadmap theo kết quả không có nghĩa là mọi công việc đều phải được gắn gượng vào một mức tăng sử dụng. Những việc như cải thiện độ tin cậy, khắc phục rủi ro bảo mật, nâng năng lực đo lường hoặc đáp ứng nghĩa vụ đã được xác minh có thể là điều kiện để sản phẩm vận hành.

Cách trình bày nên rõ:

- Loại khoản đầu tư: tạo giá trị mới, duy trì, giảm rủi ro hay đáp ứng nghĩa vụ.
- Lý do cần làm và hậu quả nếu trì hoãn.
- Kết quả vận hành hoặc điều kiện chấp nhận phù hợp.
- Nguồn lực tiêu thụ và ảnh hưởng lên các mục khác.
- Phụ thuộc nào cần xác nhận, ai chịu trách nhiệm.

Ví dụ, “sửa ghi nhận sự kiện lời mời” là đầu ra nền tảng giúp đo đúng kết quả. Không được ghi rằng nó tự làm tăng tỷ lệ phối hợp. Tuy vậy, nó có thể cần ưu tiên trước khi thử một thay đổi lớn vì thiếu dữ liệu sẽ làm đội ngũ không thể đánh giá tác động.

Nếu có một mốc cố định thật sự, hãy nêu mốc, căn cứ và phần phạm vi có thể điều chỉnh. Đừng giấu cam kết cố định trong cột “Về sau”, cũng đừng biến toàn bộ roadmap thành cam kết chỉ vì một mục có hạn bắt buộc.

### 8.3. Giao tiếp ra ngoài phù hợp với đối tượng

Bản chia sẻ cho khách hàng hoặc đối tác nên chỉ chứa nội dung phù hợp với người nhận. Không đưa ghi chú phỏng vấn nhận diện cá nhân, thông tin khách hàng khác hoặc dự báo nội bộ nhạy cảm vào một góc nhìn công khai.

Nêu rõ đâu là định hướng đang cân nhắc, đâu là thay đổi đang được chuẩn bị và đâu là cam kết đã được phê duyệt. Không dùng câu chữ mơ hồ để tạo kỳ vọng bán hàng rồi coi một dòng chú thích là đủ để xóa kỳ vọng đó.

## 9. Vận hành roadmap như một hệ thống ra quyết định

Một roadmap cần người chịu trách nhiệm cập nhật, nhưng không nên phụ thuộc vào trí nhớ của một cá nhân.

### 9.1. Thẻ mục roadmap tối thiểu

```text
Mã mục:
Loại: Kết quả / Chủ đề / Cơ hội
Tên ngắn:
Người dùng và bối cảnh:
Liên kết chiến lược và kết quả chính:
Bằng chứng hiện có và giới hạn:
Phạm vi bao gồm / chưa bao gồm:
Chỉ số chính, đường cơ sở, mục tiêu và cửa sổ đo:
Chỉ số bảo vệ:
Giả thuyết và giải pháp ứng viên:
Trạng thái quyết định:
Phụ thuộc, giới hạn nguồn lực và rủi ro:
Người chịu trách nhiệm:
Bước tiếp theo và điểm rà soát:
Điều kiện tiếp tục, điều chỉnh hoặc dừng:
```

Không phải trường nào cũng có số liệu ngay. “Chưa có, cần đo bằng cách…” trung thực và hữu ích hơn việc điền một ước lượng không có căn cứ. Với thẻ chủ đề, một số chi tiết có thể nằm ở các thẻ kết quả hoặc cơ hội liên kết, tránh sao chép thành nhiều bản dễ lệch nhau.

### 9.2. Chọn nhịp rà soát theo tốc độ học

Đội ngũ có thể kiểm tra công việc đang hoạt động hằng tuần, rà lại thứ tự đầu tư theo một nhịp dài hơn và xem lại chiến lược khi có thay đổi lớn. Đây là cách tổ chức tham khảo, không phải lịch bắt buộc cho mọi sản phẩm.

Trong mỗi lần rà soát, trả lời:

1. Bằng chứng mới nào làm thay đổi hiểu biết của đội?
2. Mục nào tạo kết quả, mục nào chỉ hoàn thành đầu ra?
3. Có chỉ số bảo vệ hoặc nhóm người dùng nào đang bị ảnh hưởng xấu không?
4. Giả định, phụ thuộc hoặc khả năng thực hiện nào đã thay đổi?
5. Cần quyết định điều gì, ai quyết định và hệ quả đối với các bên là gì?

Ghi lại thay đổi có ý nghĩa: điều gì đổi, vì sao đổi, dựa trên bằng chứng nào và ảnh hưởng đến kỳ vọng đã trao đổi. Không cần giữ mọi chỉnh sửa câu chữ như một quyết định chiến lược.

### 9.3. Duy trì một nguồn quyết định chung

Có thể có bản cho lãnh đạo, bản làm việc của đội và bản chia sẻ ra ngoài. Chúng nên là các góc nhìn từ cùng một tập mục, cùng mã định danh và cùng trạng thái được quản lý.

Nếu bản cho khách hàng ghi “sắp có”, bản nội bộ ghi “chưa nghiên cứu” và không ai chịu trách nhiệm đồng bộ, tổ chức đã có các roadmap mâu thuẫn. Khắc phục bằng quy định về người quản lý mục, ý nghĩa trạng thái và cách cập nhật các bên khi kỳ vọng thay đổi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi tên cột “Tính năng” thành “Kết quả” nhưng giữ nguyên nội dung | Đội vẫn bị đánh giá chủ yếu bằng số đầu ra | Viết lại thay đổi cần tạo ra, liên kết tính năng như giải pháp ứng viên |
| Chủ đề rộng như “Tăng trưởng” hoặc “Chất lượng” | Không giúp chọn và bỏ việc | Thêm phân khúc, phạm vi vấn đề và kết quả chính |
| Coi yêu cầu tính năng là cơ hội đã được xác nhận | Khóa giải pháp trước khi hiểu nhu cầu | Truy ngược về người dùng, ngữ cảnh và trở ngại |
| Mục tiêu số không có định nghĩa đo | Các bên nhìn cùng tên chỉ số nhưng tính khác nhau | Chốt sự kiện, mẫu số, cửa sổ và quy tắc loại trừ |
| Chỉ có chỉ số chính, không có chỉ số bảo vệ | Tăng số liệu bằng cách làm xấu trải nghiệm khác | Đặt giới hạn về chất lượng, an toàn và trải nghiệm liên quan |
| Cộng tác động dự báo của các cơ hội chồng lấn | Phóng đại giá trị danh mục đầu tư | Nêu quan hệ phụ thuộc, kiểm tra trùng người dùng và hành vi |
| Hiển thị mọi cơ hội đã biết trên roadmap | Người đọc tưởng mọi việc đều sẽ được làm | Tách kho cơ hội khỏi tập được ưu tiên và ghi rõ trạng thái |
| Thay thứ tự sau mỗi yêu cầu lớn tiếng | Mất tập trung, tăng công việc dang dở | Dùng tiêu chí thống nhất; chỉ phá nhịp khi có lý do rõ ràng |
| Cột “Về sau” trở thành kho lời hứa không bao giờ xét lại | Tích lũy kỳ vọng sai và chi phí quản lý | Có điều kiện rà soát, loại bỏ mục không còn phù hợp |
| Kết thúc khi phát hành | Không biết khoản đầu tư có hiệu quả không | Thêm trạng thái đo tác động và quyết định sau đánh giá |

## Bài thực hành

Bốn bài dưới đây độc lập, tăng dần từ nhận diện đến đo lường, xử lý kỳ vọng và thiết kế tổng hợp. Không cộng dữ kiện giữa các bài. Các số liệu đều giả lập để luyện tập.

### Bài 1. Phân loại và sửa đơn vị roadmap

Một ứng dụng quản lý hóa đơn ưu tiên cửa hàng nhỏ tự đăng ký. Có bốn dòng đề xuất:

| Mã | Nội dung |
|---|---|
| A | Nâng tỷ lệ cửa hàng phát hành hóa đơn hợp lệ đầu tiên trong bảy ngày từ 30% lên 45% trong đợt đánh giá tới |
| B | Khởi đầu bán hàng thuận lợi cho cửa hàng nhỏ |
| C | Chủ cửa hàng không biết thông tin nào bắt buộc khi lập hóa đơn đầu tiên |
| D | Xây trình hướng dẫn lập hóa đơn ba bước |

Định nghĩa tỷ lệ ở A là số cửa hàng mới đủ điều kiện đã phát hành ít nhất một hóa đơn hợp lệ trong bảy ngày chia cho toàn bộ cửa hàng mới đủ điều kiện đã có đủ bảy ngày quan sát. Đã có phép đo đường cơ sở ổn định cho phân khúc này; chưa có thử nghiệm giải pháp.

**Đầu ra:** bảng phân loại A–D thành kết quả, chủ đề, cơ hội, đầu ra; giải thích mỗi dòng bằng một câu. Sau đó viết lại D thành một thẻ cơ hội gồm đối tượng, trở ngại cần xác minh, hai giải pháp ứng viên và bước học tiếp theo; không coi trình hướng dẫn là lựa chọn đã duyệt.

### Bài 2. Tính đường cơ sở khi chưa đủ cửa sổ đo

Một sản phẩm khác có 480 cửa hàng mới đáp ứng tiêu chí phân khúc và loại trừ. Trong đó 80 cửa hàng chưa đủ bảy ngày quan sát. Trong 400 cửa hàng đã đủ bảy ngày, 120 đã phát hành hóa đơn hợp lệ đầu tiên. Đội đặt mục tiêu làm việc 45% cho cohort trưởng thành tiếp theo, chưa thay đổi định nghĩa chỉ số. Không có dữ liệu về chỉ số lỗi hóa đơn.

**Đầu ra:** nêu mẫu số hợp lệ, đường cơ sở, mức tăng cần đạt theo điểm phần trăm và tăng tương đối; tính số cửa hàng đạt giá trị nếu cohort tiếp theo cũng có 400 cửa hàng. Ghi cách báo cáo 80 cửa hàng chưa trưởng thành và một điều kiện phải hoàn tất trước khi mở rộng giải pháp. Không giả định cohort tiếp theo chắc chắn có cùng quy mô.

### Bài 3. Sửa ba góc nhìn mâu thuẫn

Một đội sản phẩm quản lý chi tiêu đang ưu tiên giảm công sức chuẩn bị báo cáo cho quản lý nhóm. Sáu cuộc quan sát có chủ đích ghi nhận việc sao chép dữ liệu thủ công trước buổi rà soát; chưa có bằng chứng về giải pháp tốt nhất hoặc tỷ lệ phổ biến của vấn đề. Bản nội bộ ghi “Tiếp theo — khám phá trở ngại khi chuẩn bị báo cáo”. Một bản dùng cho khách hàng lại ghi “Chắc chắn có dashboard tự động vào tháng tới”. Chưa có cam kết giao hàng được phê duyệt; đội kỹ thuật chưa xác minh phụ thuộc dữ liệu.

**Đầu ra:** thiết kế một thẻ cơ hội chung có mã, bằng chứng và giới hạn, trạng thái, người quản lý, bước tiếp theo, phụ thuộc và điều kiện rà soát. Viết ba câu thay thế tương thích cho lãnh đạo, đội sản phẩm và khách hàng; bản cho khách hàng không được lộ ghi chú nghiên cứu hoặc hứa ngày giao. Nêu cách xử lý bản đã tạo kỳ vọng sai, nhưng không tự biến bài tập thành yêu cầu liên hệ người thật.

### Bài 4. Thiết kế khoản đầu tư từ danh sách tính năng

Dùng tình huống giả lập ở mục 7. Bạn có thêm danh sách yêu cầu sau từ các bên liên quan:

- Thêm bảng phân quyền chi tiết.
- Thêm nút gửi lại lời mời.
- Hiển thị trạng thái lời mời.
- Thêm chuỗi email nhắc người được mời.
- Thêm mẫu dự án đầu tiên.

Không có dữ liệu bổ sung xác nhận hiệu quả của các giải pháp này.

**Dữ kiện để tự giải:** sản phẩm phục vụ nhóm nhỏ tự đăng ký; 500 workspace đủ điều kiện và đủ bảy ngày quan sát, 200 workspace có dự án, đồng nghiệp chấp nhận lời mời và công việc được giao cho đồng nghiệp ấy trong bảy ngày. Mục tiêu làm việc là 55% trong đợt đánh giá tám tuần. Phỏng vấn có chủ đích 12 chủ workspace cho thấy 7 người chưa rõ vai trò, 5 người chưa biết lời mời đã được nhận biết; hai nhóm có thể giao nhau. Chưa có số liệu bảo vệ ổn định để tự đặt ngưỡng mở rộng.

**Đầu ra:** một bản roadmap ngắn gồm bảy phần sau, ghi rõ điều gì còn là giả thuyết và ai chịu trách nhiệm xem lại khoản đầu tư:

1. Viết một mục roadmap theo kết quả, giữ đúng đối tượng và định nghĩa chỉ số của tình huống.
2. Đề xuất một chủ đề có phạm vi bao gồm và không bao gồm.
3. Chuyển ít nhất hai yêu cầu thành những cơ hội cần kiểm chứng. Với yêu cầu chưa thể suy ra cơ hội, ghi câu hỏi cần tìm hiểu thay vì tự gán nguyên nhân.
4. Chọn một cơ hội cho khoảng “Hiện tại”. Giải thích vì sao ưu tiên học về nó, không chỉ vì nó có giải pháp dễ làm.
5. Đề xuất một phép kiểm chứng ban đầu, điều cần học và loại kết luận chưa được phép rút ra.
6. Ghi một chỉ số bảo vệ, một phụ thuộc và một điều kiện có thể làm đội ngũ đổi hướng.
7. Tính mức tăng theo điểm phần trăm và mức tăng tương đối nếu đạt mục tiêu 55% từ đường cơ sở 40%.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** A là kết quả vì chỉ ra thay đổi hành vi có phép đo; B là chủ đề vì đặt vùng đầu tư theo phân khúc; C là cơ hội vì mô tả trở ngại của người dùng; D là đầu ra vì chốt một thứ đội sẽ xây. Thẻ cơ hội sửa từ D có thể là: “Chủ cửa hàng nhỏ mới tự đăng ký chưa biết cần chuẩn bị thông tin nào để lập hóa đơn hợp lệ đầu tiên; cần xác minh bằng quan sát nhiệm vụ”. Hai giải pháp ứng viên là giải thích trường dữ liệu tại chỗ và cho xem mẫu hóa đơn đã điền; trình hướng dẫn vẫn là phương án thứ ba. Quan sát người dùng lập hóa đơn và hỏi họ giải thích thông tin bắt buộc giúp kiểm tra trở ngại trước khi chọn giải pháp. Không mặc định mọi bỏ dở đều do thiếu hướng dẫn.

**Bài 2.** Mẫu số hợp lệ là 400; đường cơ sở = 120/400 = 30%. Từ 30% lên 45% là tăng 15 điểm phần trăm, tương đối 15/30 = 50%. Nếu mẫu số tiếp theo cũng là 400 thì cần 180 cửa hàng, hơn 60 so với mức nền tương ứng. Báo 80 cửa hàng còn chờ đủ cửa sổ ở nhóm riêng và cập nhật khi đủ bảy ngày, không tính họ là không đạt ngay. Trước mở rộng, định nghĩa và đo đường cơ sở lỗi hóa đơn, thống nhất giới hạn chấp nhận và phương án xử lý lỗi; nếu chưa có dữ liệu thì ghi điều kiện chưa đạt thay vì điền ngưỡng tùy ý. Điều này ngăn tăng phát hành bằng cách chấp nhận hóa đơn sai.

**Bài 3.** Một thẻ đạt yêu cầu có thể là: OPP-R01; “Quản lý nhóm mất công sao chép dữ liệu trước buổi rà soát”; bằng chứng sáu quan sát có chủ đích, chưa suy rộng mức phổ biến; trạng thái “Tiếp theo / Chưa chọn giải pháp”; PM quản lý; bước tiếp theo là đối chiếu nhu cầu theo nhóm người dùng và thử các cách tổng hợp; phụ thuộc vào khả năng truy xuất dữ liệu do kỹ thuật xác minh; rà soát sau quan sát và kiểm tra phụ thuộc, không tự chuyển sang triển khai chỉ vì đến tháng mới.

- Lãnh đạo: “Ưu tiên khám phá giảm công sức chuẩn bị báo cáo, chưa có cơ sở cam kết phạm vi hoặc lịch giao”.
- Đội sản phẩm: “OPP-R01 đang chờ làm rõ nhu cầu và xác minh phụ thuộc dữ liệu trước khi chọn giải pháp”.
- Khách hàng: “Chúng tôi đang xem xét cách giảm công sức chuẩn bị báo cáo; hiện chưa có tính năng hoặc thời điểm phát hành được xác nhận”.

Cập nhật nguồn quyết định và thay bản sai, xác định ai đã thấy lời hứa và giao người phụ trách làm rõ kỳ vọng theo quy trình được duyệt. Chỉ sửa một bản nội bộ là chưa đủ vì kỳ vọng sai có thể vẫn tồn tại ở bản đã chia sẻ. Ba câu trên là bản nháp luyện tập, không phải thông báo đã gửi.

**Bài 4.** Có thể trả lời theo nhiều cách, miễn giữ được liên kết bằng chứng và không tự biến giải pháp thành cam kết.

1. **Mục kết quả:** giúp workspace mới của nhóm nhỏ tự đăng ký hoàn thành lần phối hợp đầu tiên trong bảy ngày; đường cơ sở 40%, hướng tới 55% trong đợt đánh giá đã nêu, chỉ tính các nhóm đủ cửa sổ đo. Kết quả giữ quyền đổi giải pháp nhưng vẫn tạo trách nhiệm về giá trị cần quan sát.
2. **Chủ đề:** khởi đầu cộng tác thuận lợi; bao gồm bước mời và bắt đầu phối hợp, chưa bao gồm quản trị danh tính cho doanh nghiệp lớn. Phạm vi giúp từ chối yêu cầu không phục vụ nhóm người dùng đang ưu tiên.
3. **Cơ hội ứng viên:** chưa hiểu vai trò khi mời; không biết lời mời đã được người nhận nhận biết hay chưa. Nút gửi lại và email nhắc là các giải pháp ứng viên, chưa phải bằng chứng về nguyên nhân. Mẫu dự án có thể liên quan đến khó khăn thiết lập công việc đầu tiên, nhưng cần tìm hiểu thêm thay vì mặc định mọi workspace dừng đều thiếu mẫu.
4. **Cơ hội ưu tiên học:** chọn vấn đề hiểu vai trò vì có mô tả cụ thể từ phỏng vấn và liên hệ hợp lý với hành trình. Không kết luận đây là cơ hội lớn nhất toàn bộ sản phẩm chỉ từ số người nhắc đến trong mẫu có chủ đích.
5. **Kiểm chứng:** quan sát nhiệm vụ chọn vai trò trên nguyên mẫu; kiểm tra người dùng hiểu quyền nào được cấp. Kết quả tốt chưa chứng minh tác động đến tỷ lệ phối hợp bảy ngày vì kiểm tra nguyên mẫu không đo hành vi cộng tác thực tế theo cohort.
6. **Chỉ số bảo vệ, phụ thuộc, đổi hướng:** theo dõi cấp quyền không phù hợp hoặc lời mời không mong muốn, thống nhất định nghĩa và giới hạn trước khi mở rộng; không tự đặt ngưỡng khi chưa rõ đường cơ sở và mức rủi ro chấp nhận. Phụ thuộc là ghi nhận đúng sự kiện lời mời và giao việc ở cấp workspace. Nếu người dùng hiểu vai trò nhưng không mời vì chưa có nhu cầu cộng tác, quay lại đánh giá cơ hội thay vì chỉ xây bảng quyền chi tiết hơn. Giao PM quản lý khoản đầu tư và xem lại sau vòng nguyên mẫu hoặc khi dữ liệu đủ cửa sổ, cùng người phụ trách thiết kế, phân tích và kỹ thuật tương ứng.
7. **Phép tính:** tăng 15 điểm phần trăm; mức tăng tương đối là 37,5%. Phân biệt hai cách biểu diễn để không mô tả mục tiêu sai quy mô.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “ra mắt phân quyền mới” không trở thành kết quả chỉ bằng cách đổi tên cột roadmap?
2. Khi nào nên ưu tiên góc nhìn theo chủ đề thay vì hiển thị toàn bộ cơ hội cho lãnh đạo?
3. Nếu hai cơ hội cùng ảnh hưởng một nhóm người dùng và một hành vi, có thể cộng hai mức tác động dự báo không? Vì sao?
4. Một nguyên mẫu giúp người thử chọn đúng quyền. Điều gì đã được học và điều gì chưa thể kết luận về kết quả bảy ngày?
5. Khi chưa có đường cơ sở đáng tin, nên ghi gì trên roadmap thay cho một mục tiêu số tự chọn?
6. “Hiện tại”, “Tiếp theo”, “Về sau” có tự đại diện cho ba quý liên tiếp không? Khi xuất hiện một nghĩa vụ có hạn cố định đã xác minh, cần thể hiện khác ra sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Nội dung vẫn mô tả thứ đội sẽ giao, không phải thay đổi của người dùng hay kinh doanh. Cần thêm đối tượng, hành vi và phép đo, rồi liên kết phân quyền như một giải pháp ứng viên để đánh giá tác động thay vì chỉ đánh dấu hoàn tất.
2. Khi lãnh đạo cần phân bổ nguồn lực giữa các vùng đầu tư hoặc phối hợp nhiều đội. Chủ đề cần có kết quả chính, ranh giới, nguồn lực và đánh đổi; hiển thị mọi cơ hội có thể làm người xem nhầm toàn bộ kho ý tưởng là kế hoạch sẽ thực hiện.
3. Không cộng máy móc vì có thể tính hai lần cùng một thay đổi hoặc bỏ qua phụ thuộc. Cần kiểm tra giao nhau, cơ chế tác động và giả định; trình bày mức bất định trước khi ước lượng đóng góp chung.
4. Đã có thêm bằng chứng về khả năng hiểu và chọn quyền trong bối cảnh thử. Chưa biết người dùng thực tế có cộng tác nhiều hơn, có đạt 55% hay có phát sinh tác động phụ; các kết luận đó cần đánh giá trong sản phẩm với thiết kế và cửa sổ đo phù hợp.
5. Ghi rõ câu hỏi đo lường, định nghĩa sự kiện/phân khúc/mẫu số, việc kiểm tra chất lượng dữ liệu, người phụ trách và điểm chốt đường cơ sở. Đây là mục tiêu học để giảm bất định; không được coi hoàn tất đo lường là bằng chứng người dùng đã đạt giá trị tốt hơn.
6. Không; các khoảng thể hiện thứ tự và mức sẵn sàng theo định nghĩa của đội, không tự là lịch giao hàng. Với hạn cố định, nêu căn cứ, ngày hạn, người chịu trách nhiệm, phần phạm vi có thể thay đổi và ảnh hưởng lên các khoản đầu tư khác để các bên thấy đánh đổi thật.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng được nhận diện rõ là kết quả, chủ đề, cơ hội hay đầu ra; không trộn các loại mà không có quan hệ liên kết.
- [ ] Kết quả ghi rõ phân khúc, hành vi, tử số, mẫu số, cửa sổ quan sát và quy tắc loại trừ.
- [ ] Đường cơ sở có nguồn và dữ liệu đủ cửa sổ; mục tiêu chưa được xác minh được ghi là mục tiêu làm việc hoặc điều cần học.
- [ ] Mỗi chủ đề có kết quả chính cùng phạm vi bao gồm và không bao gồm để kiểm tra yêu cầu mới.
- [ ] Mỗi cơ hội có bối cảnh người dùng, bằng chứng, giới hạn mẫu và giả định chưa kiểm chứng; không chỉ đổi tên tính năng.
- [ ] Mục đang ưu tiên có trạng thái quyết định, người chịu trách nhiệm, bước tiếp theo và điểm rà soát cụ thể.
- [ ] Phụ thuộc, nguồn lực và công việc bắt buộc đã xác minh được thể hiện cùng ảnh hưởng lên thứ tự đầu tư.
- [ ] Chỉ số bảo vệ có định nghĩa, người theo dõi và quy tắc phản ứng; điều kiện chưa đủ để mở rộng được ghi công khai trong bản làm việc.
- [ ] Cohort chưa đủ cửa sổ và trường hợp vi phạm an toàn có nhánh xử lý riêng, không bị che bởi tỷ lệ trung bình.
- [ ] Các góc nhìn dùng chung mã và trạng thái; bản ngoài tổ chức không lộ dữ liệu nhạy cảm và không biến định hướng thành lời hứa giao hàng.
- [ ] Mục phát hành xong vẫn có bước đo tác động và quyết định tiếp tục, đổi hướng hoặc dừng; tác động của các cơ hội chồng lấn không bị cộng hai lần.

## Kết luận

Roadmap theo kết quả giúp xác định thay đổi cần tạo ra. Roadmap theo chủ đề giúp phân bổ sự chú ý và nguồn lực vào các vùng đầu tư có ý nghĩa. Roadmap theo cơ hội giúp giữ quyết định gần với nhu cầu và trở ngại có bằng chứng của người dùng.

Hãy chọn một góc nhìn chính cho từng cuộc thảo luận, liên kết các lớp còn lại và thể hiện rõ bất định. Một roadmap hữu ích cần trả lời được: đội ngũ đang tập trung vào ai, vì sao chọn vấn đề này, dự định học hoặc tạo thay đổi gì, và bằng chứng nào có thể khiến đội ngũ quyết định khác đi.

## Tài liệu tham khảo

- [Atlassian — Product roadmaps](https://www.atlassian.com/agile/product-management/roadmaps)
  Tra cứu vai trò của roadmap trong kết nối chiến lược, ưu tiên và giao tiếp; phân biệt định hướng sản phẩm với kế hoạch thực thi chi tiết.
- [Product Talk — tài liệu gốc của Teresa Torres](https://www.producttalk.org/)
  Tra cứu chủ đề “Opportunity Solution Trees” để nối kết quả mong muốn với cơ hội, giải pháp ứng viên và các phép thử giả định. Dẫn trang chính thức để tìm tài liệu theo chủ đề.
- [Silicon Valley Product Group — bài viết của SVPG](https://www.svpg.com/)
  Tra cứu các bài về product roadmaps và outcome để đối chiếu rủi ro của roadmap khóa vào tính năng cùng cách giao vấn đề cần giải quyết cho đội sản phẩm. Dẫn trang chính thức để tìm bài theo chủ đề.
