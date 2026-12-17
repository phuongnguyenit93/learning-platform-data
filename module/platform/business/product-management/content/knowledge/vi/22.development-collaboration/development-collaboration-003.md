# Làm rõ mục tiêu, phạm vi và bối cảnh trước khi nhóm lập kế hoạch

> **Trọng tâm bài học:** Chuyển yêu cầu mơ hồ thành cách hiểu chung về vấn đề, kết quả mong đợi, ranh giới và các điều kiện ảnh hưởng tới kế hoạch. **Nguyên tắc cốt lõi:** Chỉ cam kết phần việc có căn cứ và đủ an toàn; biến bất định quan trọng thành câu hỏi có người phụ trách, đầu ra và mốc kiểm tra thay vì che bằng một ngày giao hàng.

## Mục tiêu học tập

- Phân biệt mục tiêu sản phẩm, đầu ra tính năng, phạm vi và bối cảnh trong một yêu cầu cụ thể.
- Viết mục tiêu có đối tượng, chỉ số, cửa sổ quan sát và điều kiện an toàn; tính đúng mức tham chiếu từ dữ kiện được cung cấp.
- Thiết kế ranh giới trong/ngoài phạm vi theo hành trình đầu-cuối, bao gồm nhánh lỗi và kiểm tra quyền.
- Chuyển giả định và phụ thuộc thành việc xác minh có vai trò phụ trách, kết quả cần có và thời điểm ra quyết định.
- Lựa chọn có căn cứ giữa lập kế hoạch toàn bộ, một lát cắt độc lập hoặc tìm hiểu trước khi cam kết.

Một nhóm phát triển có thể ước lượng rất kỹ nhưng vẫn lập sai kế hoạch nếu mỗi người đang giải một bài toán khác nhau. Quản lý sản phẩm muốn tăng tỷ lệ người dùng hoàn thành một công việc, thiết kế đang tối ưu một màn hình, còn kỹ thuật hiểu yêu cầu là thay một dịch vụ. Những cách hiểu đó có thể liên quan, nhưng chưa chắc dẫn tới cùng một kết quả.

Trước khi chia việc và bàn thời gian, người quản lý sản phẩm cần cùng nhóm tạo ra một cách hiểu chung: **ai đang gặp vấn đề gì, thay đổi nào đáng đạt được, phần việc nào đang được xem xét và những điều kiện nào chi phối lựa chọn**. Đây là cầu nối giữa khám phá sản phẩm và lập kế hoạch phát triển. Nó giúp nhóm kiểm chứng giả thuyết, ưu tiên theo giá trị, chọn phần ra mắt phù hợp và biết cần đo gì sau đó.

Sau bài học, người học có thể chuyển một yêu cầu mơ hồ thành bản mô tả đủ rõ để nhóm thảo luận phương án, nhận ra điểm chưa biết có thể làm lệch kế hoạch và quyết định nên lập kế hoạch triển khai hay tìm hiểu thêm.

## 1. Bối cảnh và phạm vi của bước làm rõ

Làm rõ trước lập kế hoạch không nhằm viết tài liệu hoàn hảo hoặc loại bỏ mọi bất định. Mục đích là phát hiện sớm những khác biệt có thể làm nhóm xây sai sản phẩm, bỏ sót công việc quan trọng hoặc hứa một thời hạn thiếu cơ sở.

Xét yêu cầu:

> “Cần cải thiện tính năng mời thành viên. Làm cho dễ dùng hơn và kịp đợt ra mắt.”

Nhóm chưa thể suy ra chắc chắn:

- Người gửi lời mời hay người nhận đang gặp khó khăn?
- “Dễ dùng hơn” được nhận biết bằng hành vi nào?
- Phải sửa toàn bộ luồng, giao diện gửi lời mời hay độ tin cậy của email?
- Đợt ra mắt là buổi trình diễn nội bộ, thử nghiệm giới hạn hay mở cho mọi khách hàng?
- Ngày được nhắc đến là ràng buộc thực hay mong muốn?

Nếu bỏ qua các câu hỏi này, mỗi thành viên có thể ước lượng một phạm vi khác nhau. Cộng các con số lại không làm kế hoạch đáng tin hơn.

Một kết quả làm rõ tốt có ba đặc điểm:

1. **Cùng cách hiểu:** nhóm diễn đạt được vấn đề và kết quả mong đợi bằng lời của mình.
2. **Có ranh giới:** nhóm biết trường hợp nào cần xử lý, trường hợp nào chưa làm và vì sao.
3. **Thấy rõ bất định:** điều chưa biết có người tìm hiểu và có cách xử lý trước khi nó biến thành cam kết.

Bản mô tả có thể chỉ dài một trang kèm sơ đồ luồng. Độ dài không quyết định mức sẵn sàng. Một tài liệu dài nhưng che giấu giả định vẫn là đầu vào yếu.

## 2. Phân biệt mục tiêu, phạm vi và bối cảnh

Ba thành phần trả lời ba nhóm câu hỏi khác nhau, nhưng phải nhất quán với nhau.

| Thành phần | Câu hỏi cốt lõi | Ví dụ trong luồng mời thành viên |
| --- | --- | --- |
| Mục tiêu | Kết quả nào cần thay đổi, cho ai, và nhận biết bằng cách nào? | Nhiều không gian làm việc mới có thêm đồng nghiệp tham gia trong bảy ngày đầu |
| Phạm vi | Những hành trình, hành vi và trường hợp nào thuộc lần thay đổi này? | Quản trị viên mời bằng email, xem trạng thái, gửi lại; người nhận dùng liên kết hợp lệ để tham gia |
| Bối cảnh | Vì sao làm lúc này và điều kiện nào ảnh hưởng tới phương án? | Nhóm hỗ trợ ghi nhận khó khăn với trạng thái lời mời; có cơ chế phân quyền sẵn; hệ thống email do nhóm khác quản lý |

**Mục tiêu không phải danh sách tính năng.** “Thêm nút gửi lại” là đầu ra có thể bàn giao, chưa phải lợi ích đã được chứng minh. Nút đó chỉ đáng làm nếu có cơ sở cho rằng nó giúp giải quyết vấn đề quan trọng.

**Phạm vi không chỉ là danh sách màn hình.** Một thay đổi có thể chỉ đụng một màn hình nhưng vẫn cần xử lý quyền truy cập, trạng thái dữ liệu, lỗi, sự kiện đo lường và hoạt động hỗ trợ.

**Bối cảnh không phải kho thông tin nền vô hạn.** Chỉ nên đưa vào những thông tin có thể thay đổi cách nhóm hiểu vấn đề, chọn giải pháp, ước lượng, thử nghiệm hoặc ra mắt.

Một cách kiểm tra nhanh là hỏi: “Nếu thông tin này thay đổi, nhóm có thể chọn một kế hoạch khác không?” Nếu có, thông tin đó nhiều khả năng cần xuất hiện trong cuộc trao đổi trước lập kế hoạch.

## 3. Biến yêu cầu thành mục tiêu có thể kiểm tra

### 3.1. Bắt đầu từ người dùng và công việc đang dang dở

Mô tả vấn đề theo cấu trúc:

> Khi **[nhóm người dùng]** đang **[làm công việc trong tình huống cụ thể]**, họ gặp **[trở ngại quan sát được]**, dẫn đến **[hệ quả]**. Hiện có **[bằng chứng]**, còn chưa rõ **[giả định quan trọng]**.

Ví dụ:

> Khi quản trị viên của một không gian làm việc mới mời đồng nghiệp, một số người không biết lời mời đã được gửi hay chưa. Họ liên hệ hỗ trợ hoặc gửi lại nhiều lần. Các cuộc trao đổi hỗ trợ cho thấy khó khăn này tồn tại, nhưng chưa chứng minh đây là nguyên nhân chính khiến đồng nghiệp không tham gia.

Câu cuối rất quan trọng. Bằng chứng có vấn đề không tự động chứng minh nguyên nhân, quy mô ảnh hưởng hay hiệu quả của giải pháp được đề xuất.

Người quản lý sản phẩm nên tách:

- **Quan sát:** người dùng hỏi trạng thái gửi lời mời.
- **Diễn giải:** trạng thái hiện tại có thể khó hiểu.
- **Giả thuyết:** làm rõ trạng thái và bước tiếp theo có thể giúp nhiều lời mời được chấp nhận hơn.
- **Phương án:** thêm trạng thái, hướng dẫn và thao tác gửi lại khi phù hợp.

Nếu ghi cả bốn điều như sự thật, nhóm dễ bỏ qua những cách giải quyết tốt hơn.

### 3.2. Nêu kết quả mong đợi, không hứa tác động của tính năng

Một mục tiêu hữu ích thường có:

- Đối tượng đủ cụ thể.
- Hành vi hoặc kết quả cần thay đổi.
- Điểm xuất phát, nếu đã đo được.
- Mức kỳ vọng và thời gian quan sát.
- Định nghĩa đo lường để các bên không tính khác nhau.

Ví dụ mục tiêu định hướng:

> Với các không gian làm việc mới thuộc nhóm thử nghiệm, tăng tỷ lệ có ít nhất một đồng nghiệp chấp nhận lời mời trong bảy ngày đầu từ mức tham chiếu 45% lên khoảng 60%. Đánh giá sau khi nhóm thử nghiệm đã có đủ cửa sổ quan sát; đồng thời không làm suy giảm an toàn phân quyền.

Đây là **mục tiêu để kiểm chứng**, không phải kết quả chắc chắn đạt được khi phát hành. Nếu chưa có số liệu ban đầu, hãy ghi rõ “chưa có mức tham chiếu; cần xác minh bằng dữ liệu hiện có hoặc bổ sung đo lường”, thay vì đặt một con số để tài liệu trông đầy đủ.

### 3.3. Chốt định nghĩa chỉ số và giới hạn an toàn

Với chỉ số “tỷ lệ không gian làm việc mới có đồng nghiệp tham gia trong bảy ngày”, cần thống nhất:

- Tử số: số không gian đủ điều kiện có ít nhất một người khác người tạo chấp nhận lời mời hợp lệ trong cửa sổ bảy ngày.
- Mẫu số: toàn bộ không gian đủ điều kiện của cùng nhóm đăng ký đã đủ bảy ngày quan sát, không chỉ những nơi đã gửi lời mời.
- Loại trừ: tài khoản kiểm thử hoặc nội bộ theo quy tắc đã thống nhất; không loại các trường hợp thất bại chỉ để làm đẹp kết quả.
- Mốc bắt đầu: thời điểm tạo không gian làm việc, dùng nhất quán trong phân tích.
- Nguồn dữ liệu và người kiểm tra: ai xác minh sự kiện, định danh và độ đầy đủ của dữ liệu.

Chỉ số chính nên đi cùng **chỉ số bảo vệ**, tức các tín hiệu giúp nhận ra tác động phụ không chấp nhận được. Trong ví dụ này có thể là lỗi phân quyền hoặc số yêu cầu hỗ trợ liên quan đến lời mời trên mỗi 100 không gian mới. Ngưỡng cụ thể cần dựa vào mức hiện tại và quy định thực của sản phẩm, không tự đặt thành chuẩn chung.

Phân biệt hai loại tiêu chí:

| Loại | Dùng lúc nào? | Ví dụ |
| --- | --- | --- |
| Điều kiện nghiệm thu hành vi | Kiểm tra sản phẩm có hoạt động như đã thống nhất không | Người không có quyền không thể gửi lời mời; liên kết hết hạn không tạo thành viên mới |
| Tiêu chí thành công sản phẩm | Sau khi người dùng có cơ hội sử dụng | Tỷ lệ không gian có đồng nghiệp tham gia tiến gần mục tiêu, không xuất hiện tác động phụ vượt ngưỡng |

Đạt nghiệm thu chưa có nghĩa là đạt mục tiêu sản phẩm. Nhóm vẫn cần quan sát và điều chỉnh sau ra mắt.

## 4. Làm rõ phạm vi bằng hành trình và ranh giới

### 4.1. Mô tả lát cắt có thể dùng được

Thay vì chỉ viết “màn hình mời thành viên”, hãy đi theo công việc của người dùng:

```mermaid
flowchart TD
    A["Quản trị viên chọn mời"] --> B["Kiểm tra quyền gửi và quyền được cấp"]
    B -->|Hợp lệ| C["Nhập email và gửi yêu cầu"]
    B -->|Không hợp lệ| D["Từ chối và giải thích giới hạn quyền"]
    C --> E["Nhận phản hồi từ dịch vụ email"]
    E -->|Đã tiếp nhận| F["Hiển thị đúng trạng thái và bước tiếp theo"]
    E -->|Thất bại hoặc chưa xác định| G["Hướng dẫn xử lý mà không khẳng định đã phát thư"]
    F --> H["Người nhận mở liên kết lời mời"]
    H --> I["Kiểm tra hiệu lực lời mời và quyền hiện tại"]
    I -->|Còn hợp lệ| J["Tham gia đúng không gian với quyền được phép"]
    I -->|Hết hạn hoặc bị thu hồi| K["Không tạo thành viên và hướng dẫn xin lời mời mới"]
    G --> L["Gửi lại khi được phép hoặc nhờ hỗ trợ"]
```

Sơ đồ này không quyết định kiến trúc. Nó giúp nhóm thấy ranh giới đầu-cuối và tránh giao diện hoàn tất nhưng hành trình chưa dùng được.

Trong từng bước, hỏi thêm:

- Nếu thành công, người dùng thấy gì và có thể làm gì tiếp?
- Nếu dữ liệu không hợp lệ, thao tác lặp hoặc dịch vụ phụ thuộc không phản hồi thì sao?
- Ai được phép thực hiện? Dữ liệu nào được phép nhìn thấy?
- Có trạng thái đang xử lý, hết hạn, bị thu hồi hoặc đã hoàn thành không?
- Cần đo hoặc hỗ trợ điều gì để biết hành trình có vận hành tốt?

Không phải mọi biến thể đều phải làm trong lần đầu. Nhưng những biến thể có thể gây mất dữ liệu, lộ thông tin, sai quyền hoặc khiến luồng cốt lõi không hoàn thành cần được nhận diện rõ, không để ngầm ngoài phạm vi.

### 4.2. Dùng bảng trong phạm vi và ngoài phạm vi

| Trong phạm vi đang xem xét | Ngoài phạm vi lần này | Lý do hoặc cách xử lý |
| --- | --- | --- |
| Mời bằng email theo cơ chế hiện có | Nhập hàng loạt danh sách thành viên | Chưa có bằng chứng đây là trở ngại chính của nhóm mục tiêu |
| Hiển thị trạng thái và thao tác tiếp theo phù hợp | Thiết kế lại toàn bộ khu vực quản trị | Không cần để kiểm chứng giả thuyết về lời mời |
| Xử lý lời mời hết hạn, đã dùng, không hợp lệ | Thay hệ thống đăng nhập | Tận dụng cơ chế hiện có nếu kỹ thuật xác nhận phù hợp |
| Kiểm tra quyền, đo các bước chính, chuẩn bị hướng dẫn hỗ trợ | Mời qua liên kết công khai | Phát sinh mô hình truy cập khác, cần đánh giá riêng |

“Ngoài phạm vi” phải có nghĩa rõ: hoãn, không phù hợp với mục tiêu hay sẽ do một nhóm khác xử lý. Nó không phải lời hứa làm ở phiên bản sau.

Một yêu cầu bảo vệ quyền truy cập không được loại bỏ chỉ vì không nằm trong giả thuyết tăng trưởng. Phạm vi tối thiểu vẫn phải đủ an toàn và đáp ứng các yêu cầu bắt buộc áp dụng cho sản phẩm.

### 4.3. Tách điều bắt buộc khỏi phương án mở

Một bản mô tả tốt phân biệt:

- **Kết quả cần bảo đảm:** người dùng hiểu trạng thái lời mời và có bước tiếp theo phù hợp.
- **Ràng buộc cần giữ:** không cấp quyền cao hơn quyền mà người gửi được phép cấp.
- **Phương án còn mở:** trạng thái được trình bày ở danh sách, trang chi tiết hay thông báo trong luồng.

Nếu chỉ định sớm từng nút, màn hình và cách triển khai khi chưa có lý do, nhóm mất cơ hội chọn giải pháp đơn giản hơn. Ngược lại, “nhóm tự quyết hết” mà thiếu ranh giới cũng đẩy các quyết định sản phẩm sang người triển khai một cách vô thức.

## 5. Cung cấp bối cảnh có ảnh hưởng tới kế hoạch

### 5.1. Phân loại thông tin theo mức độ chắc chắn

| Loại thông tin | Cách ghi | Tác dụng đối với kế hoạch |
| --- | --- | --- |
| Dữ kiện đã kiểm tra | Nguồn, thời điểm, nhóm người dùng liên quan | Là cơ sở hiện tại, vẫn cần xét độ mới và giới hạn |
| Giả định chưa kiểm chứng | Nội dung giả định và điều xảy ra nếu sai | Cho biết cần tìm hiểu trước hoặc thiết kế để dễ điều chỉnh |
| Quyết định đã thống nhất | Người có trách nhiệm, lý do, ngày quyết định | Tránh tranh luận lại mà không có thông tin mới |
| Ràng buộc | Điều bắt buộc và căn cứ của nó | Giới hạn các phương án khả thi |
| Mong muốn | Điều ưu tiên nhưng có thể thương lượng | Giúp nhóm đề xuất đánh đổi thay vì xem mọi thứ là cố định |

Ví dụ, “phải có trong hai tuần” chưa đủ rõ. Cần biết ngày đó gắn với nghĩa vụ nào, cần bản trình diễn hay sản phẩm dùng thật, ai có quyền thương lượng và nếu trễ thì hệ quả là gì. Không biến một mong muốn thành hạn chót cứng chỉ vì nó được nhắc nhiều lần.

### 5.2. Các nhóm bối cảnh cần kiểm tra

**Người dùng và hoạt động kinh doanh:** phân khúc nào được ưu tiên, tác động của vấn đề, cách người dùng đang tự xoay xở, vì sao cơ hội này quan trọng lúc này.

**Sản phẩm hiện tại:** hành trình và quy tắc đang tồn tại, tương tác với tính năng khác, trường hợp cũ cần tiếp tục hoạt động. Chỉ nói “không ảnh hưởng phần khác” là chưa đủ để lập kế hoạch.

**Kỹ thuật và dữ liệu:** hệ thống phụ thuộc, hợp đồng giao tiếp hiện có, khả năng đo lường, dữ liệu cũ cần chuyển đổi, giới hạn vận hành. Người quản lý sản phẩm nêu nhu cầu và tác động; kỹ thuật xác minh giới hạn, không phải suy đoán kiến trúc thay nhóm.

**An toàn và chất lượng:** quyền truy cập, bảo vệ thông tin, khả năng tiếp cận, độ tin cậy và yêu cầu bắt buộc liên quan. Nêu tiêu chí đủ cụ thể để nhóm đánh giá, đồng thời phân công người có chuyên môn xác nhận nếu chưa rõ.

**Ra mắt và hỗ trợ:** đối tượng mở đầu, điều kiện mở rộng, cách tắt hoặc quay lại hành vi cũ khi cần, hướng dẫn cho hỗ trợ, bên nào theo dõi sau phát hành. Đây là công việc thực, không phải phần mặc nhiên có sau khi hoàn tất lập trình.

Không cần trả lời mọi câu hỏi bằng tài liệu mới. Có thể dẫn tới nguồn đã được xác minh và tóm tắt đúng phần ảnh hưởng đến quyết định. Nếu nguồn cũ, thiếu hoặc mâu thuẫn, ghi thành điểm chưa biết thay vì chọn thông tin thuận tiện nhất.

### 5.3. Biến điểm chưa biết thành việc có thể giải quyết

Danh sách “cần làm rõ” chỉ hữu ích khi gắn với quyết định và người chịu trách nhiệm.

| Điểm chưa biết | Nếu giả định sai thì sao? | Cách làm rõ | Người phụ trách và mốc kiểm tra |
| --- | --- | --- | --- |
| Dịch vụ email có phân biệt yêu cầu gửi được tiếp nhận và thư được phát tới hộp thư không? | Giao diện có thể hiển thị trạng thái gây hiểu lầm | Kỹ thuật kiểm tra khả năng quan sát và phản hồi của dịch vụ | Đại diện kỹ thuật, trước khi chốt tên trạng thái |
| Khó hiểu trạng thái có thực sự cản trở người dùng không? | Chỉnh giao diện nhưng tỷ lệ tham gia không đổi | Thiết kế và sản phẩm kiểm tra với một số người thuộc nhóm mục tiêu | Người phụ trách nghiên cứu, trước khi khóa phương án chính |
| Nhóm hỗ trợ cần xử lý lời mời gửi sai thế nào? | Quy trình sau ra mắt thiếu bước giải quyết | Trao đổi về tình huống và quyền xử lý hiện có | Người phụ trách sản phẩm và hỗ trợ, trước khi mở thử nghiệm |

Ưu tiên làm rõ bất định có hậu quả lớn và khó đảo ngược. Những chi tiết ít ảnh hưởng, dễ thay đổi có thể để mở nếu đã ghi ai sẽ quyết định và giới hạn quyết định đó.

## 6. Tạo cách hiểu chung cùng nhóm

### 6.1. Chuẩn bị một bản mô tả ngắn trước cuộc trao đổi

Người quản lý sản phẩm tổng hợp vấn đề, bằng chứng, mục tiêu và ranh giới dự kiến. Đây là đầu vào để cùng làm rõ, không phải đặc tả được đóng dấu rồi bàn giao một chiều.

Các vai trò có đóng góp khác nhau:

- **Sản phẩm:** giải thích giá trị, đối tượng, ưu tiên và đánh đổi; phối hợp với người có quyền quyết định phạm vi kinh doanh.
- **Thiết kế hoặc nghiên cứu:** kiểm tra hiểu biết về người dùng, toàn bộ hành trình và khả năng hiểu, sử dụng phương án.
- **Kỹ thuật:** kiểm tra tính khả thi, phụ thuộc, dữ liệu, vận hành và những rủi ro cần khảo sát trước.
- **Kiểm thử hoặc người phụ trách chất lượng:** chỉ ra điều kiện kiểm chứng, trường hợp biên và nguy cơ hồi quy.
- **Dữ liệu, hỗ trợ, vận hành hoặc chuyên gia liên quan:** tham gia khi câu hỏi chạm tới trách nhiệm của họ.

Không nhất thiết mời mọi người vào mọi cuộc họp. Tuy nhiên, một người đại diện không nên tự xác nhận khả năng hoặc cam kết nguồn lực của nhóm khác khi chưa trao đổi với nhóm đó.

### 6.2. Dẫn dắt cuộc trao đổi theo thứ tự quyết định

Một buổi làm rõ có thể đi theo trình tự:

1. **Nhắc lại vấn đề:** bằng chứng nào đáng tin, điều gì mới chỉ là suy đoán?
2. **Chốt kết quả:** thay đổi nào đáng đạt được, cách nhận biết và giới hạn an toàn là gì?
3. **Đi qua hành trình:** bắt đầu ở đâu, kết thúc ở đâu, ai làm gì và trường hợp lỗi quan trọng nào cần xử lý?
4. **Đặt ranh giới:** phần cần có, phần hoãn, phần phương án còn mở.
5. **Thử thách bằng bối cảnh:** phụ thuộc, thời điểm, dữ liệu, chất lượng hoặc ra mắt có làm đổi lựa chọn không?
6. **Kết thúc bằng quyết định:** điểm nào đã thống nhất, điểm nào cần làm rõ, ai phụ trách và khi nào xem lại?

Có thể giới hạn thời gian buổi trao đổi, nhưng không dùng thời gian hết như lý do ép chốt giả định có rủi ro lớn. Nếu tranh luận xoay vòng vì thiếu dữ kiện, chuyển sang một việc tìm hiểu nhỏ có câu hỏi và kết quả đầu ra rõ.

### 6.3. Kiểm tra bằng cách diễn đạt lại

Đừng chỉ hỏi “mọi người hiểu chưa?”. Hãy nhờ từng góc nhìn diễn đạt ngắn:

- Thiết kế mô tả người dùng cần hoàn thành điều gì.
- Kỹ thuật mô tả ranh giới hệ thống và bất định lớn nhất.
- Kiểm thử mô tả một tình huống thành công và một tình huống không được phép xảy ra.
- Sản phẩm nhắc lại điều chưa làm và vì sao.

Nếu những lời diễn đạt này mâu thuẫn, cần giải quyết trước khi cộng ước lượng. Ví dụ, “đã gửi” có thể được sản phẩm hiểu là thư tới hộp thư, còn kỹ thuật hiểu là dịch vụ tiếp nhận yêu cầu. Hai cách hiểu khác nhau dẫn đến phạm vi và lời hứa khác nhau với người dùng.

### 6.4. Chọn bước tiếp theo theo mức rủi ro

| Trạng thái | Dấu hiệu | Bước tiếp theo phù hợp |
| --- | --- | --- |
| Đủ rõ để lập kế hoạch | Mục tiêu, ranh giới và rủi ro chính đã có cách xử lý | Nhóm đề xuất giải pháp, chia việc, ước lượng và sắp thứ tự |
| Đủ rõ cho một lát cắt | Phần cốt lõi rõ, một nhánh tách biệt còn chưa biết | Lập kế hoạch phần độc lập; giữ nhánh chưa rõ ngoài cam kết và ghi rõ điều kiện mở lại |
| Cần tìm hiểu trước | Chưa biết nguyên nhân chính, phụ thuộc sống còn hoặc điều kiện an toàn | Lập kế hoạch nghiên cứu, khảo sát kỹ thuật hoặc xác minh quy định, chưa cam kết triển khai toàn bộ |

Đây là cách ra quyết định theo tình huống, không phải một cổng phê duyệt hình thức bắt mọi bài toán đều qua cùng số tài liệu.

Sau khi lập kế hoạch, thông tin mới vẫn có thể làm đổi phạm vi. Khi đó cần ghi thay đổi, lý do, tác động đến mục tiêu, công sức, chất lượng hoặc thời gian; rồi cùng người có trách nhiệm quyết định đánh đổi. Không lặng lẽ thêm việc mà giữ nguyên mọi cam kết cũ.

## 7. Sản phẩm mẫu: làm rõ luồng mời đồng nghiệp

Toàn bộ số liệu và tình huống trong phần này là **giả lập để học**, không phải dữ liệu của một sản phẩm thực.

### 7.1. Đầu vào ban đầu

Nhóm có 120 không gian làm việc mới ở một giai đoạn tham chiếu; tất cả đã đủ bảy ngày quan sát. Trong đó, 54 không gian có ít nhất một đồng nghiệp chấp nhận lời mời trong bảy ngày đầu. Nhóm hỗ trợ đã trao đổi với 30 trong số 66 không gian chưa đạt hành vi đó; 18 cuộc trao đổi có nhắc tới việc không rõ trạng thái lời mời.

Bộ phận kinh doanh mong có cải thiện để trình diễn sau hai tuần. Chưa có cam kết mở cho toàn bộ khách hàng vào thời điểm đó. Hệ thống hiện đã có mời bằng email và phân quyền thành viên, nhưng chưa xác minh đầy đủ trạng thái nào từ dịch vụ email có thể hiển thị một cách đáng tin cậy.

Các kết luận có thể rút ra ngay:

- Mức tham chiếu của chỉ số chính là `54 / 120 = 45%`.
- `18 / 30 = 60%` chỉ mô tả những cuộc trao đổi hỗ trợ này. Không được suy ra 60% toàn bộ người dùng gặp cùng vấn đề, vì nhóm được trao đổi không đại diện ngẫu nhiên cho mọi không gian mới.
- Khó hiểu trạng thái là giả thuyết đáng kiểm tra, chưa phải nguyên nhân đã xác nhận của toàn bộ 66 trường hợp còn lại.
- Mốc hai tuần hiện là mong muốn cho buổi trình diễn, chưa phải hạn bắt buộc để mở đại trà.

### 7.2. Bản mô tả sau khi làm rõ

| Nội dung | Kết quả thống nhất trong tình huống giả lập |
| --- | --- |
| Người dùng ưu tiên | Quản trị viên của không gian làm việc mới và đồng nghiệp được họ mời |
| Vấn đề | Một số quản trị viên không hiểu trạng thái lời mời và không biết bước xử lý tiếp theo; mức đóng góp của vấn đề này vào tỷ lệ tham gia còn cần kiểm chứng |
| Mục tiêu | Hướng tới tỷ lệ có đồng nghiệp tham gia trong bảy ngày khoảng 60%, so với mức tham chiếu 45%, trong nhóm thử nghiệm đủ điều kiện |
| Giả thuyết | Trạng thái dễ hiểu và thao tác phục hồi phù hợp giúp giảm việc bị mắc kẹt trong luồng mời |
| Trong phạm vi | Làm rõ trạng thái có thể xác minh, hướng dẫn tiếp theo, gửi lại theo quy tắc cho phép, xử lý lời mời không hợp lệ và đo các bước chính |
| Ngoài phạm vi | Nhập danh sách hàng loạt, liên kết mời công khai, thay hệ thống đăng nhập, thiết kế lại khu quản trị |
| Điều bắt buộc | Không tạo thành viên sai không gian hoặc cấp quyền vượt thẩm quyền; không hiển thị “đã tới hộp thư” nếu hệ thống chỉ biết yêu cầu gửi được tiếp nhận |
| Phương án còn mở | Cách bố trí trạng thái, nội dung hướng dẫn và phương án triển khai phù hợp với khả năng hệ thống |
| Điểm cần giải quyết trước cam kết | Kỹ thuật xác minh dữ liệu trạng thái; thiết kế và sản phẩm kiểm tra cách hiểu trạng thái với người dùng mục tiêu |
| Kỳ vọng về thời điểm | Nhóm xem xét một bản trình diễn trong hai tuần; lịch triển khai thực được lập sau khi đánh giá giải pháp và phụ thuộc |
| Ra mắt và đo lường | Thử nghiệm giới hạn khi đủ điều kiện; có người theo dõi lỗi, hỗ trợ và dữ liệu, cùng cách dừng mở rộng nếu vi phạm điều kiện an toàn |

Nếu có cùng mẫu số 120 thì 60% tương đương 72 không gian, tăng 18 so với mức 54. Chênh lệch từ 45% lên 60% là **15 điểm phần trăm**, không phải tăng tương đối 15%. Trong thử nghiệm thật, mẫu số có thể khác nên cần giữ định nghĩa chỉ số, không áp đặt số lượng 72 cho mọi nhóm.

### 7.3. Những gì nhóm chưa nên hứa

Nhóm chưa nên hứa rằng thêm trạng thái sẽ chắc chắn tăng chỉ số lên 60%. Một phép so sánh trước và sau còn có thể chịu ảnh hưởng của nguồn người dùng, mùa vụ hoặc các thay đổi khác. Nếu cần kết luận nhân quả, phải thiết kế cách đánh giá thích hợp và xem có đủ dữ liệu hay không.

Nhóm cũng chưa nên hứa thời gian triển khai toàn bộ khi phụ thuộc về trạng thái email chưa rõ. Có thể lập kế hoạch một việc khảo sát kỹ thuật ngắn với đầu ra là: trạng thái nào quan sát được, giới hạn của từng trạng thái và tác động lên trải nghiệm dự kiến.

Nếu đánh giá vào cuối tuần thứ tư sau mở thử nghiệm và chỉ số cần bảy ngày quan sát, cần tách những không gian chưa đủ bảy ngày. Có thể dùng các nhóm đăng ký đã trưởng thành về cửa sổ đo để đánh giá; những nhóm còn lại tiếp tục được theo dõi. Không ghi nhận người dùng mới một ngày là thất bại của chỉ số bảy ngày.

Ví dụ cho thấy bản làm rõ không thay nhóm lập kế hoạch. Nó tạo đủ thông tin để nhóm lập một kế hoạch trung thực, gồm cả tìm hiểu, triển khai, kiểm tra và quan sát sau phát hành.

### 7.4. Gói bàn giao để nhóm lập kế hoạch

**Sản phẩm đầu ra:** bảng mô tả ở mục 7.2, định nghĩa chỉ số ở mục 3.3, cùng bộ điều kiện nghiệm thu và sổ quyết định dưới đây tạo thành một bản làm rõ đầu-cuối. Đây là phương án mẫu cho tình huống giả lập, chưa phải tuyên bố hệ thống hiện tại đã đáp ứng các điều kiện.

| Mã | Given (điều kiện ban đầu) | When (hành động) | Then (kết quả cần kiểm chứng) |
| --- | --- | --- | --- |
| AC-01 | Quản trị viên có quyền mời vào không gian A và chỉ được cấp quyền thành viên | Gửi lời mời hợp lệ với quyền thành viên | Hệ thống tiếp nhận theo cơ chế hiện có, gắn đúng không gian A và chỉ cấp quyền được phép khi người nhận tham gia |
| AC-02 | Một tài khoản không có quyền mời vào A | Thử gửi lời mời vào A | Hệ thống từ chối, không tạo lời mời có hiệu lực và không lộ danh sách thành viên của A |
| AC-03 | Dịch vụ chỉ xác nhận đã tiếp nhận yêu cầu gửi, chưa cung cấp bằng chứng phát thư | Quản trị viên xem trạng thái | Hiển thị nội dung tương ứng với việc tiếp nhận, không dùng lời khẳng định thư đã tới hộp thư |
| AC-04 | Lời mời đã hết hạn hoặc bị thu hồi | Người nhận mở liên kết | Không tạo thành viên; thông báo liên kết không còn dùng được và hướng dẫn xin lời mời mới theo cơ chế cho phép |
| AC-05 | Người nhận đã tham gia bằng lời mời hợp lệ | Mở lại chính liên kết đó | Không tạo thành viên trùng hay tăng quyền; hướng về không gian chỉ sau khi xác thực đúng tài khoản và kiểm tra quyền truy cập hiện tại |

**Quyết định và điều kiện mở lại:**

| Nội dung | Người phụ trách | Đầu ra và mốc kiểm tra | Tác động tới cam kết |
| --- | --- | --- | --- |
| Khả năng quan sát trạng thái email | Đại diện kỹ thuật, phối hợp bên sở hữu dịch vụ | Danh sách trạng thái có bằng chứng, giới hạn và phương án khi không rõ, trước khi chốt nội dung trạng thái | Chưa cam kết hiển thị trạng thái phát thư nếu chưa có bằng chứng |
| Cách hiểu trạng thái và bước tiếp theo | Thiết kế cùng sản phẩm | Kết quả kiểm tra với người dùng mục tiêu, trước khi khóa phương án trải nghiệm | Điều chỉnh nội dung hoặc luồng nếu người dùng vẫn hiểu sai |
| Chất lượng đo lường và mở thử nghiệm | Dữ liệu cùng người phụ trách chất lượng, sản phẩm quyết định mở | Kiểm tra tử số/mẫu số, dữ liệu và AC-01 đến AC-05 trước mở; xác định người theo dõi lỗi phân quyền và hỗ trợ | Chưa mở thử nghiệm nếu kiểm tra quyền thất bại; khi phát hiện cấp sai quyền thì dừng mở rộng và chặn luồng gây lỗi để xử lý |
| Bản trình diễn sau hai tuần | Sản phẩm trao đổi với kinh doanh và nhóm phát triển | Xác nhận nội dung có thể trình diễn sau khi nhóm đánh giá khảo sát và giải pháp | Trình diễn nguyên mẫu phải được ghi rõ; không chuyển thành lời hứa ra mắt đại trà |

Đầu ra buổi làm rõ là **lập kế hoạch các việc xác minh trước**, chưa cam kết toàn bộ triển khai. Sau khi dữ liệu trạng thái và cách hiểu được xác nhận, nhóm cập nhật phạm vi, đề xuất giải pháp rồi mới ước lượng phần triển khai; nếu một lát cắt có giá trị độc lập và đã bảo đảm quyền, có thể xem xét riêng mà không chờ mọi chi tiết.

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ mục tiêu theo không gian mới, không theo số lần bấm gửi lại:** số lần bấm có thể tăng do người dùng bối rối; chỉ số tham gia gắn hơn với giá trị cộng tác. Quy tắc đủ bảy ngày tránh so sánh nhóm chưa có cùng cơ hội hoàn thành.
2. **Chốt hành vi và an toàn, để mở cách bố trí giao diện:** AC-02 và AC-04 phải đạt dù dùng trang chi tiết hay danh sách. Nhóm còn không gian chọn phương án ít công sức hơn mà không cắt bỏ điều kiện quan trọng.
3. **Đặt phụ thuộc trước lời hứa:** tên trạng thái phụ thuộc khả năng quan sát email. Khảo sát có đầu ra cụ thể giúp tránh thiết kế theo dữ liệu không tồn tại và tránh ước lượng sai toàn bộ luồng.

**Nhánh ngoại lệ:** nếu khảo sát xác nhận chỉ biết “dịch vụ đã tiếp nhận”, bản mô tả bỏ lời hứa theo dõi tới hộp thư, giữ trạng thái trung thực và hướng dẫn xử lý phù hợp. Nếu thiếu dữ liệu đó khiến giả thuyết không còn kiểm chứng được, sản phẩm cùng nhóm xem lại lát cắt hoặc chuyển sang cách nghiên cứu khác; không chỉ đổi tên nút rồi tuyên bố mục tiêu đã đạt.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hệ quả | Cách sửa thực tế |
| --- | --- | --- |
| Dùng yêu cầu của một bên như vấn đề đã được chứng minh | Xây đúng điều được yêu cầu nhưng không tạo giá trị | Hỏi người dùng nào gặp khó khăn, bằng chứng gì và giả thuyết nào nối yêu cầu với kết quả |
| Chốt giải pháp chi tiết trước khi giải thích mục tiêu | Nhóm chỉ còn ước lượng, không còn đề xuất phương án | Giữ phần kết quả và ràng buộc rõ; đánh dấu phần giải pháp còn mở |
| Coi mọi mong muốn là bắt buộc | Không còn không gian đánh đổi phạm vi và thời gian | Ghi căn cứ của ràng buộc, hệ quả nếu không đáp ứng và người có quyền thương lượng |
| Chỉ mô tả luồng thành công | Thiếu công việc lỗi, quyền truy cập, hỗ trợ và đo lường | Đi qua một trường hợp thành công, một thất bại quan trọng và một tình huống không được phép xảy ra |
| Đưa chỉ số nhưng không có định nghĩa | Sau ra mắt, các bên đưa ra kết quả trái ngược | Chốt tử số, mẫu số, cửa sổ thời gian, loại trừ và nguồn dữ liệu |
| Xem phụ thuộc như đã được cam kết | Kế hoạch chờ một nhóm không biết mình có trách nhiệm | Xác nhận với bên sở hữu; ghi rõ trạng thái cam kết và phương án nếu chậm |
| Muốn chắc chắn mọi thứ mới cho lập kế hoạch | Phân tích kéo dài, chậm học từ thực tế | Tách bất định lớn cần xử lý trước khỏi chi tiết ít rủi ro có thể quyết định trong triển khai |
| Thêm việc sau cuộc họp nhưng không cập nhật ranh giới | Phạm vi tăng còn kế hoạch giữ nguyên | Ghi thay đổi và đánh giá lại đánh đổi trước khi nhận vào cam kết |

## Bài thực hành

Bốn bài dưới đây là các tình huống giả lập độc lập; không cộng dữ kiện giữa các bài hoặc với sản phẩm mẫu. Độ khó tăng từ phân loại, định nghĩa đo lường, xử lý bất định đến tổng hợp bản làm rõ.

### Bài 1. Tách kết quả khỏi đầu ra và ràng buộc

Một sản phẩm duyệt chi phí có bốn phát biểu: (A) “Thêm nút nhắc duyệt”; (B) “Nhân viên chờ lâu nên chưa biết khi nào được hoàn tiền”; (C) “Giảm thời gian chờ quyết định với các yêu cầu hợp lệ”; (D) “Chỉ quản lý được phân quyền mới được duyệt”. Nhóm chưa có số liệu thời gian chờ; mong muốn của kinh doanh là xem một bản trình diễn sau mười ngày, chưa phải hạn mở cho mọi người.

**Đầu ra:** phân loại A–D; viết lại một mục tiêu kiểm chứng được mà không bịa mức tham chiếu/ngưỡng; ghi rõ cần lấy dữ liệu gì, ai xác minh và một điều ngoài phạm vi. Phân biệt mốc trình diễn với cam kết ra mắt trong một câu.

### Bài 2. Chuẩn hóa mẫu số và cửa sổ quan sát

Một công cụ báo cáo muốn tăng tỷ lệ tài khoản mới tạo được báo cáo đầu tiên trong ba ngày. Có 150 tài khoản đủ ba ngày quan sát, trong đó 60 tài khoản đã tạo báo cáo trong cửa sổ này. Ngoài ra có 50 tài khoản chưa đủ ba ngày, trong đó 20 đã tạo báo cáo. Tất cả tài khoản đều thuộc nhóm mục tiêu, không có tài khoản nội bộ. Nhóm đề xuất mục tiêu 50%.

**Đầu ra:** xác định tử số, mẫu số, mốc bắt đầu và cách xử lý nhóm chưa trưởng thành; tính mức tham chiếu. Nếu giữ mẫu số 150, tính số tài khoản thành công cần có và chênh lệch điểm phần trăm để đạt mục tiêu. Nêu một dữ kiện còn thiếu trước khi so sánh với đợt thử nghiệm sau.

### Bài 3. Xử lý phụ thuộc và yêu cầu sát phạm vi

Nhóm hỗ trợ muốn tự đóng phiếu sau 72 giờ để giảm tồn đọng. Quy định nội bộ của tình huống này yêu cầu không đóng phiếu khi vẫn có phản hồi khách hàng chưa xử lý. Chưa thống nhất 72 giờ là giờ thực hay giờ làm việc; hệ thống tích hợp chưa xác minh thứ tự nhận phản hồi. Kinh doanh mong trình diễn sau một tuần; chưa có cam kết ra mắt. Có đề xuất thêm luôn thao tác xóa phiếu hàng loạt.

**Đầu ra:** lập bảng bốn dòng gồm điểm cần làm rõ, rủi ro, vai trò xác minh, đầu ra và mốc kiểm tra; viết hai điều kiện Given–When–Then ngăn đóng sai. Quyết định phần được lập kế hoạch trước và cách xử lý đề xuất xóa hàng loạt, kèm lý do liên hệ với mục tiêu.

### Bài 4. Tổng hợp đầu vào cho buổi lập kế hoạch

Đây là một tình huống giả lập độc lập với ví dụ lời mời ở trên.

Một sản phẩm đặt lịch học nhận yêu cầu: “Cho phép đổi lịch thật linh hoạt, làm xong trong đợt phát triển tới để giảm hủy buổi.”

Dữ kiện được cung cấp:

- Trong bốn tuần vừa qua có 200 yêu cầu đổi lịch; 80 yêu cầu đã được hỗ trợ xử lý thành công.
- Trong 120 yêu cầu còn lại, dữ liệu chưa cho biết bao nhiêu trường hợp dẫn tới hủy buổi.
- 12 cuộc phỏng vấn với học viên cho thấy 8 người từng không tìm thấy cách yêu cầu đổi lịch. Mẫu này được chọn từ những người đã liên hệ hỗ trợ.
- Hiện hỗ trợ chỉ xử lý yêu cầu nếu còn ít nhất 24 giờ trước giờ học; bên vận hành xác nhận đây là quy tắc hiện hành cho tình huống này.
- Lịch trống của giáo viên do một hệ thống khác cung cấp. Chưa xác minh được khả năng giữ chỗ trong lúc học viên xác nhận.
- Bên kinh doanh mong có bản trình diễn ở cuối đợt phát triển tới; chưa có cam kết mở cho toàn bộ học viên.

Hãy soạn bản mô tả ngắn gồm:

1. Vấn đề của người dùng, bằng chứng và ít nhất hai giả định còn phải kiểm tra.
2. Một mục tiêu dự kiến cùng cách xác định số liệu còn thiếu; tách mục tiêu đó khỏi đầu ra tính năng.
3. Ranh giới lần thay đổi đầu, gồm trong phạm vi, ngoài phạm vi và điều kiện không được vi phạm.
4. Ba câu hỏi cần trả lời trước khi cam kết triển khai, gắn với vai trò phụ trách.
5. Quyết định: đã đủ rõ để lập kế hoạch toàn bộ, chỉ lập kế hoạch một phần hay cần tìm hiểu trước? Giải thích bằng rủi ro cụ thể.

Không cộng dữ liệu bài này với ví dụ lời mời. Không tự coi những yêu cầu chưa thành công là số buổi bị hủy.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án và cách lập luận cho 4 bài thực hành</summary>

#### Bài 1. Tách kết quả khỏi đầu ra và ràng buộc

A là đầu ra/giải pháp, B là mô tả vấn đề cần xác minh, C là hướng kết quả, D là ràng buộc quyền. Một mục tiêu dùng được: “Với nhân viên gửi yêu cầu hợp lệ, giảm thời gian từ lúc gửi đến quyết định duyệt/từ chối; chốt mức tham chiếu, ngưỡng kỳ vọng và kỳ đánh giá sau khi dữ liệu được kiểm tra”. Không tự điền số vì đầu vào chưa cung cấp. Sản phẩm cùng dữ liệu kiểm tra dấu thời gian gửi, quyết định, trạng thái hợp lệ và các yêu cầu chưa có quyết định trước khi chốt ngưỡng; không chỉ tính những yêu cầu đã được duyệt vì có thể che thời gian chờ dài. Có thể để thay hệ thống trả tiền ngoài phạm vi, vì đang làm rõ bước chờ quyết định. Bản trình diễn mười ngày là kỳ vọng cần kiểm tra với nhóm, không phải cam kết mở đại trà.

#### Bài 2. Chuẩn hóa mẫu số và cửa sổ quan sát

Mốc bắt đầu là thời điểm tạo tài khoản; tử số là số tài khoản đủ ba ngày quan sát có báo cáo đầu tiên trong ba ngày đầu; mẫu số là toàn bộ tài khoản đủ điều kiện trong cùng nhóm đã đủ ba ngày. Mức tham chiếu là 60/150 = 40%. Theo dõi riêng 50 tài khoản chưa đủ cửa sổ và chốt khi trưởng thành; không lấy 80/200 làm kết quả cuối, cũng không chỉ thêm 20 thành công sớm vào tử số. Với mẫu số 150, 50% tương ứng 75 tài khoản, thêm 15 so với 60; chênh lệch là 10 điểm phần trăm. Trước so sánh cần biết nhóm thử nghiệm có cùng nguồn/đặc điểm người dùng và cùng cách thu sự kiện hay không, vì khác nhóm hoặc cách đo có thể tạo thay đổi không do tính năng.

#### Bài 3. Xử lý phụ thuộc và yêu cầu sát phạm vi

| Điểm làm rõ | Rủi ro | Vai trò xác minh | Đầu ra và mốc kiểm tra |
| --- | --- | --- | --- |
| Ý nghĩa 72 giờ và mốc tính lại | Đóng sớm hơn lời hứa | Sản phẩm và hỗ trợ | Quy tắc giờ, múi giờ và sự kiện đặt lại bộ đếm trước khi đặc tả hành vi |
| Thứ tự phản hồi và kiểm tra lúc đóng | Bỏ sót phản hồi chưa xử lý | Kỹ thuật cùng bên tích hợp | Bằng chứng về độ trễ/thứ tự, cách kiểm tra an toàn; trước cam kết tự đóng |
| Tồn đọng cần giảm thuộc loại nào | Giảm số hiển thị nhưng bỏ rơi khách | Sản phẩm, hỗ trợ và dữ liệu | Phân loại phiếu, mức tham chiếu và chỉ số mở lại/khiếu nại trước khi chốt mục tiêu |
| Xóa hàng loạt và mốc trình diễn | Tăng phạm vi, mất khả năng truy vết | Sản phẩm trao đổi kinh doanh, hỗ trợ và kỹ thuật | Tách yêu cầu xóa khỏi lần này; xác nhận bản trình diễn phù hợp sau khi khảo sát, trước hứa lịch triển khai |

AC thứ nhất: Given phiếu có phản hồi khách chưa xử lý, When quy trình xét tự đóng, Then giữ phiếu mở và đưa về người xử lý, kể cả đã hết 72 giờ. AC thứ hai: Given không xác minh được đã nhận đủ phản hồi do lỗi tích hợp, When đến hạn tự đóng, Then chưa đóng và chuyển kiểm tra/hẹn đánh giá lại theo quy trình được thống nhất, vì im lặng ở tích hợp không chứng minh khách không phản hồi. Lập kế hoạch khảo sát và xác minh quy tắc trước; chưa hứa tự đóng toàn bộ. Tách xóa hàng loạt ngoài phạm vi vì xóa dữ liệu không đồng nghĩa giải quyết phiếu tồn và có rủi ro riêng.

#### Bài 4. Tổng hợp đầu vào cho buổi lập kế hoạch

**Vấn đề và bằng chứng:** một số học viên gặp khó khăn trong việc tìm cách yêu cầu đổi lịch; có nhiều yêu cầu chưa được xử lý thành công. Chưa biết mức đóng góp của việc khó tìm thao tác so với thiếu chỗ, quy tắc 24 giờ hoặc các nguyên nhân khác. Tỷ lệ `80 / 200 = 40%` là tỷ lệ yêu cầu được xử lý thành công trong dữ liệu đã cho, không phải tỷ lệ học viên đổi lịch thành công hay tỷ lệ hủy buổi. Cần kiểm tra đơn vị phân tích và khả năng một người gửi nhiều yêu cầu.

**Giới hạn của bằng chứng:** `8 / 12` mô tả mẫu phỏng vấn đã chọn, không đại diện cho toàn bộ học viên. Những cuộc phỏng vấn này gợi ý câu hỏi cần nghiên cứu, không đủ để khẳng định chỉ cần thêm nút là giảm được hủy buổi. Hai giả định cần kiểm tra riêng: (1) khó tìm cách yêu cầu là một nguyên nhân quan trọng của đổi lịch không thành công; (2) có thể cung cấp luồng giữ chỗ/xác nhận mà không tạo hai đặt chỗ trùng. Giả định thứ nhất cần dữ liệu nguyên nhân và nghiên cứu người dùng; giả định thứ hai cần khảo sát với bên sở hữu hệ thống lịch trước khi cam kết tự đổi lịch.

**Mục tiêu dự kiến:** cải thiện khả năng hoàn thành đổi lịch hợp lệ và theo dõi tác động đến hủy buổi. Trước khi gắn một ngưỡng giảm hủy, cần nối yêu cầu đổi lịch với kết quả buổi học, thống nhất định nghĩa “hủy” và cửa sổ quan sát. Việc ra mắt một biểu mẫu là đầu ra; giảm các buổi hủy có thể tránh được mới là kết quả sản phẩm đang muốn kiểm chứng.

**Một ranh giới hợp lý để thảo luận:** giúp học viên tìm thấy và gửi yêu cầu đổi lịch còn đủ điều kiện, biết trạng thái và bước tiếp theo, giữ nguyên quy tắc hiện hành. Chưa cam kết đổi lịch tức thời hoặc cho phép đổi sát giờ. Tự động hóa giữ chỗ chưa được đưa vào cam kết trước khi xác minh hệ thống lịch. Nếu chọn bước trung gian gửi yêu cầu, nhóm phải kiểm tra năng lực vận hành để không tạo thêm hàng chờ không xử lý được.

**Câu hỏi cần giải quyết:** sản phẩm và dữ liệu xác minh nguyên nhân, kết quả của 120 yêu cầu còn lại; kỹ thuật cùng bên sở hữu lịch xác minh cách tránh hai người nhận cùng một chỗ; thiết kế và vận hành kiểm tra luồng yêu cầu, phản hồi trạng thái và trách nhiệm xử lý. Các câu hỏi phải có mốc kiểm tra trước quyết định phụ thuộc vào câu trả lời.

**Quyết định có cơ sở:** chưa đủ thông tin để hứa toàn bộ luồng tự đổi lịch. Có thể lập kế hoạch tìm hiểu phụ thuộc giữ chỗ và xác minh dữ liệu kết quả. Một lát cắt giúp gửi yêu cầu rõ ràng hơn chỉ nên được lập kế hoạch triển khai khi nhóm chứng minh nó có giá trị độc lập, đủ năng lực vận hành và không tạo lời hứa xác nhận lịch chưa được bảo đảm. Không cần dừng mọi việc, nhưng cần tách điều đã rõ khỏi điều chưa thể cam kết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “thêm nút gửi lại” chưa phải mục tiêu sản phẩm, dù nhóm có thể nghiệm thu nút đó?
2. Một chỉ số có tử số và mẫu số đã đủ để so sánh hai đợt ra mắt chưa? Vì sao?
3. Mốc trình diễn và hạn ra mắt bắt buộc khác nhau ở những thông tin cần xác minh nào?
4. Khi nào có thể lập kế hoạch một lát cắt trong lúc một nhánh khác còn bất định?
5. Tại sao yêu cầu bảo vệ quyền truy cập không thể tự động đưa ra ngoài phạm vi chỉ để giảm công sức?
6. Nhóm cùng nói “đã gửi” nhưng hiểu khác nghĩa; cần kiểm tra gì thay vì hỏi “mọi người hiểu chưa?”?

<details>
<summary>Xem đáp án 6 câu hỏi tự kiểm tra</summary>

1. Nút là đầu ra, có thể bấm đúng mà người dùng vẫn không mời được đồng nghiệp. Mục tiêu phải nói kết quả/hành vi cần thay đổi và cách kiểm chứng, rồi đánh giá nút có giúp đạt kết quả ấy không.
2. Chưa đủ: cần đơn vị phân tích, nhóm đủ điều kiện, mốc bắt đầu, cửa sổ quan sát, loại trừ và chất lượng dữ liệu nhất quán. Nhóm người dùng khác hoặc nhóm chưa đủ cửa sổ có thể làm chênh lệch dù trải nghiệm không thay đổi.
3. Cần hỏi loại kết quả mong đợi, đối tượng được dùng, căn cứ của ngày, hệ quả nếu trễ và ai thương lượng được. Một nguyên mẫu để trình diễn không chứng minh sản phẩm đủ an toàn để mở đại trà.
4. Khi lát cắt có giá trị độc lập, ranh giới rõ, điều kiện an toàn đã xác minh và không phụ thuộc ngầm vào nhánh chưa rõ. Ghi phần hoãn và điều kiện mở lại để việc chưa biết không trở thành cam kết giấu mặt.
5. Sai quyền có thể gây lộ dữ liệu hoặc cho phép hành động trái phép, làm lát cắt không dùng được an toàn. Có thể giảm đối tượng/hành vi được hỗ trợ hoặc hoãn mở, không bỏ kiểm soát bắt buộc khỏi hành trình vẫn cho sử dụng.
6. Nhờ sản phẩm, thiết kế, kỹ thuật và kiểm thử diễn đạt lại bằng tình huống cụ thể; xác nhận hệ thống thực sự quan sát được tiếp nhận yêu cầu hay phát thư. Thống nhất tên trạng thái, giới hạn lời hứa và điều kiện nghiệm thu dựa trên dữ liệu đó trước khi ước lượng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ nhóm người dùng, công việc đang làm và trở ngại quan sát được, không thay vấn đề bằng tên tính năng.
- [ ] Tách bằng chứng có nguồn/thời điểm khỏi diễn giải và giả thuyết chưa kiểm chứng.
- [ ] Mục tiêu mô tả kết quả; số chưa biết được ghi là cần xác minh, không tự điền để hoàn chỉnh tài liệu.
- [ ] Chỉ số có tử số, mẫu số, mốc bắt đầu, cửa sổ, loại trừ và vai trò kiểm tra dữ liệu; nhóm chưa đủ cửa sổ được tách riêng.
- [ ] Phạm vi có luồng đầu-cuối, ít nhất một nhánh lỗi và một điều kiện không được phép xảy ra.
- [ ] Trong/ngoài phạm vi và phương án còn mở được ghi riêng, có lý do hoãn và điều kiện xem lại khi cần.
- [ ] Kiểm tra quyền và các điều kiện an toàn bắt buộc không bị loại khỏi lát cắt vẫn cho người dùng sử dụng.
- [ ] Mỗi phụ thuộc/bất định lớn có vai trò phụ trách, đầu ra xác minh và mốc trước quyết định chịu ảnh hưởng.
- [ ] Phân biệt bản trình diễn, thử nghiệm giới hạn và ra mắt đại trà; không biến mong muốn về ngày thành cam kết chưa xác nhận.
- [ ] Các vai trò diễn đạt lại cùng mục tiêu, ranh giới, định nghĩa trạng thái và chọn rõ lập kế hoạch toàn bộ, một phần hay tìm hiểu trước.
- [ ] Có người theo dõi sau mở, điều kiện dừng/mở rộng và cách xử lý thay đổi phạm vi mà không giữ mọi cam kết cũ một cách ngầm định.

## Ghi nhớ khi đưa vào công việc

Trước khi nhóm chia việc và bàn thời gian, hãy kiểm tra bốn câu:

- Chúng ta đang giúp ai hoàn thành việc gì, dựa trên bằng chứng nào?
- Kết quả cần thay đổi và cách đo đã đủ rõ chưa?
- Ranh giới, điều kiện bắt buộc và phần còn mở có được hiểu giống nhau không?
- Điểm chưa biết nào có thể làm đổi kế hoạch, ai sẽ giải quyết và trước quyết định nào?

Khi bốn câu này có câu trả lời dùng được, cuộc lập kế hoạch mới có nền tảng để nói về giải pháp, công sức và thời gian. Nếu chưa, đầu ra tiếp theo nên là một việc làm rõ có mục đích, thay vì một cam kết được xây trên những cách hiểu khác nhau.

## Tài liệu tham khảo

- [The Scrum Guide 2020 — Scrum Guides](https://scrumguides.org/scrum-guide.html)
  - Tra mục Product Owner, Product Backlog, Product Goal và Sprint Planning để phân biệt làm rõ giá trị/mục tiêu với việc nhóm phát triển lựa chọn và lập kế hoạch công việc. Bản làm rõ trong bài là công cụ thực hành, không phải tài liệu bắt buộc mới của Scrum.
- [How the discovery phase works — GOV.UK Service Manual](https://www.gov.uk/service-manual/agile-delivery/how-the-discovery-phase-works)
  - Tra cách chuyển giải pháp được yêu cầu thành vấn đề cần giải, xác định điều ngoài phạm vi, khám phá ràng buộc và ưu tiên giả định rủi ro trước khi cam kết xây dựng. Hướng dẫn thuộc bối cảnh dịch vụ công Anh; không áp đặt nguyên quy trình đó lên mọi sản phẩm.
- [Measuring the success of your service — GOV.UK Service Manual](https://www.gov.uk/service-manual/measuring-success/measuring-the-success-of-your-service)
  - Tra cách chọn đo lường theo câu hỏi cần trả lời, kết hợp dữ liệu định lượng với nghiên cứu người dùng và đánh giá toàn hành trình thay vì chỉ một giao dịch.
