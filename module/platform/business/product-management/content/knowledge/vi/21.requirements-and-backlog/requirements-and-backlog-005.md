# Sử dụng story mapping để giữ góc nhìn hành trình tổng thể

> **Trọng tâm bài học:** Tổ chức yêu cầu theo công việc người dùng từ điểm bắt đầu đến kết quả thực tế, thay vì chỉ xếp một danh sách tính năng. **Nguyên tắc cốt lõi:** Lát cắt nhỏ phải giữ được đường đi đầu-cuối cùng các phụ thuộc vận hành và ngoại lệ quan trọng; hoàn thành nhiều thẻ không đồng nghĩa người dùng đã đạt mục tiêu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt story map với journey map, product backlog và roadmap bằng mục đích sử dụng của từng công cụ.
- Thiết kế xương sống tối thiểu năm bước theo một vai trò, bối cảnh và kết quả người dùng cụ thể.
- Chọn lát cắt phát hành đầu-cuối, giải thích việc giữ hoặc hoãn từng nhóm câu chuyện bằng mục tiêu và phụ thuộc.
- Chuyển một thẻ bản đồ thành mục backlog có tiêu chí chấp nhận cho luồng chính và ít nhất một ngoại lệ.
- Rà soát mức sẵn sàng của lát cắt bằng kiểm thử bàn giao vận hành và chỉ số kết quả có mẫu số rõ ràng.

## Vì sao một backlog dài vẫn có thể bỏ sót trải nghiệm?

Một backlog có thể chứa hàng trăm mục đã được mô tả rõ: tìm kiếm, bộ lọc, đăng nhập, thanh toán, thông báo, báo cáo. Tuy vậy, khi nhóm hỏi “Người dùng có hoàn thành được việc họ cần sau bản phát hành này không?”, câu trả lời vẫn có thể là chưa. Nhóm đã làm xong nhiều bộ phận nhưng chưa nối được chúng thành một hành trình sử dụng được.

Ví dụ, người dùng chọn được món ăn và tạo đơn, nhưng không biết đơn đã được ghi nhận hay phải đưa thông tin gì khi nhận món. Từng tính năng riêng có vẻ hoàn chỉnh; trải nghiệm đặt và nhận một bữa trưa thì chưa hoàn chỉnh.

**Story mapping** là cách tổ chức câu chuyện công việc của người dùng trên một bản đồ chung, rồi đặt những phần việc sản phẩm cần hỗ trợ bên dưới từng bước. Bản đồ giúp nhóm cùng nhìn thấy:

- Người dùng đang cố đạt kết quả gì, trong bối cảnh nào.
- Các bước cần đi qua và mối liên hệ giữa chúng.
- Chỗ nào còn thiếu, nhiều rủi ro hoặc chưa được kiểm chứng.
- Phạm vi nhỏ nhất nhưng liền mạch có thể đưa vào thử nghiệm hoặc phát hành.

Trong quản lý sản phẩm, giá trị của story mapping không chỉ là sắp xếp yêu cầu. Nó nối vấn đề người dùng với quyết định ưu tiên, lộ trình và cách đo kết quả sau khi ra mắt.

> Bản đồ trả lời “Người dùng đi hết công việc như thế nào?”. Backlog giúp nhóm quản lý những việc cụ thể cần làm tiếp theo. Hai công cụ bổ sung cho nhau, không thay thế nhau.

## 1. Cấu trúc của một story map

### 1.1. Đi từ kết quả đến hoạt động, bước và câu chuyện chi tiết

Một cấu trúc dễ sử dụng gồm bốn lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ với việc đặt bữa trưa |
|---|---|---|
| Kết quả người dùng | Sau cùng, họ muốn đạt điều gì? | Có bữa trưa đã đặt trước và nhận đúng món tại nơi làm việc |
| Hoạt động lớn | Những cụm công việc nào tạo nên hành trình? | Chọn bữa → Đặt suất → Chuẩn bị nhận → Nhận và xử lý vấn đề |
| Bước người dùng | Họ thực sự cần làm gì trong mỗi hoạt động? | Xem món hôm nay, chọn số suất, kiểm tra đơn, lấy mã nhận |
| Câu chuyện hoặc lựa chọn chi tiết | Sản phẩm cần hỗ trợ những biến thể, mức độ hoặc cách thực hiện nào? | Xem giá và thành phần; đặt một suất; đặt lại món cũ; lọc món theo sở thích |

Tên gọi giữa các nhóm có thể khác nhau. Có nhóm gọi cả dải hoạt động và bước ở trên là **backbone**, tức xương sống của bản đồ. Điều quan trọng là thống nhất cách đọc, không phải tranh luận một tấm thẻ phải mang đúng tên nào.

Ở mức bản đồ, một tấm thẻ có thể chỉ là cụm động từ ngắn như “Kiểm tra giờ nhận”. Nó chưa nhất thiết là một user story đã sẵn sàng triển khai. Gần thời điểm phát triển, nhóm mới làm rõ thẻ bằng bối cảnh, quy tắc nghiệp vụ, tiêu chí chấp nhận và ví dụ kiểm thử.

### 1.2. Đọc hai chiều, nhưng đừng biến chúng thành luật cứng

**Chiều ngang** thường thể hiện dòng công việc: điều gì xảy ra trước, điều gì xảy ra sau. Đó là trình tự có ý nghĩa đối với người dùng, không phải thứ tự lập trình frontend, backend rồi cơ sở dữ liệu.

**Chiều dọc** thể hiện các lựa chọn và mức ưu tiên trong từng bước. Các câu chuyện cần cho lát cắt đầu nằm cao hơn; phần mở rộng hoặc phục vụ tình huống ít gặp có thể nằm thấp hơn. Những đường phân cách ngang dùng để gom câu chuyện vào các lát cắt thử nghiệm hoặc bản phát hành.

Không nên diễn giải rằng mọi thẻ ở hàng trên đều có ưu tiên cao hơn mọi thẻ ở hàng dưới trên toàn bản đồ. Một câu chuyện ở bước cuối hành trình có thể bắt buộc cho bản đầu, dù nhóm đang dành phần lớn cuộc thảo luận cho bước đầu.

```text
Kết quả: người dùng đặt trước và nhận được bữa trưa

Hoạt động       CHỌN BỮA         ĐẶT SUẤT          CHUẨN BỊ NHẬN        NHẬN BỮA
Bước            Xem món          Gửi yêu cầu        Xem xác nhận         Đối chiếu đơn
                Chọn món         Kiểm tra đơn       Xem giờ, nơi nhận    Nhận đúng món

Lát cắt đầu     Danh sách cơ bản  Đặt một suất       Mã + trạng thái      Mã nhận + danh sách quầy
--------------- ranh giới một lát cắt hoàn chỉnh theo mục tiêu -----------------------
Mở rộng         Lọc món           Đặt nhiều suất     Nhắc giờ nhận        Gửi phản hồi
                Món yêu thích     Đặt lại đơn cũ     Theo dõi chi tiết    Xử lý đổi món nâng cao
```

Sơ đồ trên chỉ minh họa cấu trúc. Nó chưa đủ để giao triển khai: nhóm còn phải làm rõ giới hạn, quy tắc hết suất, cơ chế đối chiếu và cách xử lý khi không nhận được món.

Sơ đồ Mermaid sau dùng để **đi bộ qua lát cắt đầu**, đối chiếu các bước ở hàng ngang với công việc hỗ trợ và nhánh lỗi. Nó bổ sung, không thay thế bố cục hai chiều thể hiện các lựa chọn phát hành ở bản đồ trên.

```mermaid
flowchart LR
    A["Xem món, giá và số suất"] --> B["Chọn một suất"]
    B --> C["Gửi yêu cầu đặt"]
    C -->|"Được chấp nhận"| D["Xem mã, giờ và điểm nhận"]
    D --> E["Đưa mã tại quầy"]
    E --> F["Nhận đúng bữa và trả tiền"]
    C -->|"Hết suất hoặc hết giờ"| G["Biết chưa tạo đơn và chọn bước tiếp"]
    C -->|"Chưa thấy kết quả"| H["Tra cứu yêu cầu, không tạo đơn lặp"]
    H -->|"Đã có đơn"| D
    H -->|"Xác định chưa có đơn"| G
    G -->|"Còn thời gian và món khác"| B
    E -->|"Không thấy đơn hoặc sai món"| I["Nhận hỗ trợ từ đầu mối tại quầy"]
    I -->|"Khắc phục thành công"| F
    I -->|"Không thể phục vụ"| J["Biết kết quả xử lý và ghi nhận sự cố"]
    K["Nhân viên nhập thực đơn và số suất"] -.-> A
    L["Quầy nhận danh sách đơn đã chấp nhận"] -.-> E
```

Mũi tên liền diễn tả việc người dùng có thể làm tiếp; mũi tên nét đứt chỉ phụ thuộc hậu trường. Nhánh hỗ trợ có thể kết thúc bằng một sự cố chưa phục vụ được, không được tính nhầm là nhận bữa thành công.

### 1.3. Phân biệt với các công cụ lân cận

| Công cụ | Trọng tâm | Quan hệ với story map |
|---|---|---|
| Journey map | Trải nghiệm hiện tại hoặc mong muốn, gồm điểm chạm, cảm xúc, khó khăn | Cung cấp hiểu biết về hành trình và điểm đau để xây bản đồ yêu cầu |
| Service blueprint | Những phần phía trước và phía sau dịch vụ, vai trò và phối hợp vận hành | Giúp phát hiện hệ thống, con người và quy trình hậu trường mà hành trình phụ thuộc |
| Story map | Công việc người dùng và các câu chuyện được tổ chức thành phạm vi có ý nghĩa | Nối hành trình với lựa chọn phạm vi và lát cắt phát hành |
| Product backlog | Tập hợp có thứ tự các công việc cần làm cho sản phẩm | Chứa các mục thực thi được dẫn xuất, liên kết với bản đồ |
| Roadmap | Hướng phát triển, kết quả mong đợi, thứ tự hoặc khung thời gian dự kiến | Dùng các lựa chọn từ bản đồ, nhưng không cần sao chép toàn bộ thẻ |

Story mapping có thể tận dụng dữ liệu từ journey map, nhưng không yêu cầu nhóm phải có một sơ đồ hành trình cầu kỳ trước khi bắt đầu. Điều không được bỏ qua là hiểu biết thật về công việc người dùng.

## 2. Chốt khung trước khi mở bảng thẻ

Nếu thiếu khung chung, một buổi story mapping dễ trở thành cuộc họp gom mọi tính năng mà mọi người từng nghĩ tới. Trước khi viết thẻ, hãy chốt năm điểm.

### Người dùng chính là ai?

Chọn một vai trò và bối cảnh đủ rõ. “Mọi khách hàng” quá rộng. “Nhân viên văn phòng muốn đặt một suất trưa để nhận tại quầy trong tòa nhà” rõ hơn nhiều.

Nếu sản phẩm có nhiều vai trò, đừng ép tất cả vào một tuyến duy nhất. Người đặt món, nhân viên chuẩn bị và người giao món có mục tiêu khác nhau. Có thể lập các bản đồ riêng, hoặc thêm các làn phối hợp và đánh dấu điểm bàn giao. Cách nào cũng phải cho thấy trải nghiệm chính phụ thuộc vào công việc của ai.

### Công việc bắt đầu và kết thúc ở đâu?

Điểm bắt đầu có thể là “biết mình cần một bữa trưa”, không phải “mở ứng dụng”. Điểm kết thúc nên là kết quả đạt được, không chỉ một thao tác nội bộ như “nhấn nút xác nhận”.

Không nhất thiết đưa mọi hoạt động ngoài sản phẩm vào phạm vi phát triển. Tuy nhiên, nên nhận diện chúng nếu chúng quyết định việc người dùng có thành công hay không.

### Nhóm đang giải quyết vấn đề nào?

Viết một câu vấn đề có thể kiểm tra được, chẳng hạn:

> Người làm việc tại tòa nhà mất thời gian tìm bữa trưa và không chắc món còn hay không; nhóm muốn kiểm chứng liệu đặt trước với điểm nhận cố định có giúp họ nhận được bữa ăn thuận tiện hơn.

Câu vấn đề này ngăn bản đồ trôi sang mục tiêu khác như xây chương trình khách hàng thân thiết khi nhu cầu đặt trước chưa được xác nhận.

### Bằng chứng và giả định nằm ở đâu?

Có thể gắn nhãn lên thẻ:

- **Đã quan sát:** một nhóm người dùng phải hỏi lại quầy để biết còn suất hay không.
- **Giả định:** người dùng chấp nhận trả tiền khi nhận thay vì trả trực tuyến.
- **Cần quyết định:** đơn có thể được hủy đến thời điểm nào?

Một thẻ được nhiều người đồng ý vẫn có thể chỉ là một giả định. Story map tạo hiểu biết chung, không tự tạo bằng chứng về nhu cầu.

### Ràng buộc nào thực sự bắt buộc?

Ghi rõ giới hạn vận hành, thời gian, năng lực và yêu cầu bảo vệ người dùng. Phân biệt ràng buộc thực với sở thích triển khai. “Quầy chỉ phục vụ tại một điểm nhận” là giới hạn của thử nghiệm; “mọi thông báo phải dùng một công nghệ cụ thể” có thể chỉ là lựa chọn kỹ thuật cần thảo luận.

## 3. Cách xây bản đồ trong một buổi làm việc

### Bước 1: Kể lại một tình huống cụ thể

Mời người hiểu công việc người dùng kể từ đầu đến cuối: họ có nhu cầu lúc nào, biết những gì, phải lựa chọn gì, khi nào còn lo lắng và thế nào là xong. Dùng kết quả phỏng vấn, quan sát hoặc dữ liệu hiện có. Nếu phải giả lập tình huống vì chưa có bằng chứng, ghi rõ đó là giả định cần kiểm chứng.

Tránh bắt đầu bằng danh sách màn hình. Người dùng không có mục tiêu “đi qua màn hình chi tiết”; họ muốn biết món có phù hợp và còn đủ suất hay không.

### Bước 2: Viết xương sống bằng ngôn ngữ công việc

Dùng động từ và đối tượng: “Tìm món phù hợp”, “Kiểm tra tổng tiền”, “Nhận bằng chứng đặt thành công”. Giữ mức chi tiết tương đối đồng đều.

Không đặt cạnh nhau “Quản lý bữa ăn” và “Nhập chữ số cuối của số điện thoại”: một thẻ quá rộng, một thẻ quá hẹp. Nhóm cần chỉnh lại mức phân rã để đọc liền mạch.

### Bước 3: Đi bộ qua bản đồ từ trái sang phải

Một người kể lại hành trình, các thành viên khác hỏi:

- Trước bước này, người dùng đã biết đủ để quyết định chưa?
- Sau bước này, họ biết việc vừa làm đã thành công bằng cách nào?
- Có bước nào chỉ diễn ra ngoài ứng dụng nhưng vẫn cần phối hợp không?
- Khi dữ liệu thiếu, kết nối lỗi hoặc người dùng đổi ý, họ tiếp tục ra sao?

Bổ sung chỗ đứt mạch trước khi mở rộng các tính năng tiện lợi.

### Bước 4: Thêm biến thể bên dưới từng bước

Viết các cách thực hiện đơn giản đến nâng cao; các nhu cầu chính và những ngoại lệ có ý nghĩa. Chưa cần mọi câu chuyện đều chi tiết như nhau.

Ví dụ, bên dưới “Chọn món” có thể có “Xem danh sách còn suất”, “Xem giá”, “Xem thông tin thành phần”, “Lưu món yêu thích”. Ba mục đầu có thể hỗ trợ quyết định ngay; mục cuối chủ yếu giúp người dùng quay lại nhanh hơn.

Nếu có quy tắc cắt ngang nhiều bước, như khả năng tiếp cận hoặc bảo vệ thông tin liên hệ, hãy ghi thành ràng buộc chung và liên kết tới những câu chuyện liên quan. Đừng để chúng thành một thẻ nằm ở đáy bản đồ rồi vô tình bị hoãn hết.

### Bước 5: Đánh dấu chỗ chưa biết và phụ thuộc

Dùng ký hiệu hoặc nhãn rõ ràng, không chỉ dùng màu. Ví dụ:

- `[?]`: cần nghiên cứu hoặc thử nghiệm.
- `[OPS]`: phụ thuộc vận hành.
- `[TECH]`: cần làm rõ giải pháp kỹ thuật.
- `[RISK]`: có hậu quả đáng kể nếu làm sai.

Phần triển khai kỹ thuật như lưu đơn, kiểm soát số suất hoặc ghi nhận lỗi không nhất thiết trở thành một bước giả trong hành trình. Có thể đưa chúng vào làn hỗ trợ và liên kết với câu chuyện mà chúng phục vụ.

### Bước 6: Cắt phạm vi theo mục tiêu, rồi kiểm tra lại câu chuyện

Chọn một mục tiêu cho lát cắt, kéo những câu chuyện cần thiết lên phía trên đường phân cách, sau đó kể lại hành trình chỉ với những thẻ được chọn. Nếu phải nói “đến đây người dùng đợi bản sau mới làm tiếp được”, lát cắt chưa hoàn chỉnh với mục tiêu đã nêu.

Người quản lý sản phẩm không nên tự làm toàn bộ bản đồ rồi chỉ gửi đội phát triển để ước lượng. Nên có người đại diện sản phẩm, thiết kế, kỹ thuật, kiểm thử và vận hành khi cần. Mỗi góc nhìn phát hiện một kiểu thiếu sót khác nhau.

## 4. Sản phẩm mẫu: story map đầu-cuối cho BếpTrưa

**Toàn bộ dữ kiện dưới đây là tình huống minh họa, không phải kết quả nghiên cứu thị trường.**

BếpTrưa muốn kiểm chứng dịch vụ đặt trước bữa trưa tại một tòa nhà văn phòng. Bản thử nghiệm chỉ có một quầy nhận, một khung nhận từ 11:30 đến 12:30 và thực đơn trong ngày do nhân viên nhập. Đơn chốt trước 10:00. Người dùng trả tiền tại quầy; thanh toán trực tuyến chưa nằm trong phạm vi.

Mục tiêu của người dùng là đặt được một suất còn bán và nhận đúng suất tại quầy. Mục tiêu học hỏi của nhóm là biết luồng đặt trước có thực sự dẫn tới các lượt nhận thành công hay chỉ tạo ra nhiều đơn bị bỏ quên.

### 4.1. Bản đồ cấp câu chuyện

| Lớp / lát cắt | Xem lựa chọn | Chọn suất | Gửi yêu cầu đặt | Theo dõi đơn | Nhận bữa và xử lý vấn đề |
|---|---|---|---|---|---|
| Câu hỏi của người dùng | Hôm nay có gì, giá bao nhiêu, còn không? | Món nào phù hợp với mình? | Mình đã đặt đúng và được ghi nhận chưa? | Khi nào, ở đâu, cần đưa gì? | Quầy có đúng đơn không; nếu sai thì làm gì? |
| Lát cắt thử nghiệm đầu | Xem thực đơn, giá và tình trạng còn suất | Xem thông tin món; chọn một suất | Kiểm tra món, giá, giờ nhận; gửi thông tin liên hệ tối thiểu; nhận kết quả xác định | Xem mã đơn, món, trạng thái, giờ và điểm nhận | Đưa mã để quầy đối chiếu; xem cách liên hệ khi không có hoặc sai món |
| Phương án mở rộng cần kiểm chứng | Lọc theo sở thích | Lưu món yêu thích; chọn nhiều suất | Đặt lại đơn trước; thanh toán trực tuyến | Nhắc giờ nhận; thêm nhiều khung nhận | Đánh giá món; tự phục vụ một số yêu cầu sau nhận |

Bản đồ này không khẳng định toàn bộ “phương án mở rộng” phải được làm. Chúng là lựa chọn để so sánh sau khi có thêm dữ liệu.

### 4.2. Những phần dễ bị bỏ sót khi chỉ nhìn tính năng

**Còn suất ở thời điểm xem không có nghĩa là đặt thành công.** Hai người có thể cùng chọn suất cuối. Khi xác nhận, hệ thống cần kiểm tra lại điều kiện nhận đơn. Nếu hết suất hoặc đã qua giờ chốt, phải báo rõ chưa tạo đơn và đưa đường quay lại phù hợp.

**Gửi lại sau khi lỗi không được vô tình tạo hai đơn.** Người dùng có thể nhấn lại khi chưa thấy kết quả. Nhóm cần làm rõ cơ chế xử lý yêu cầu lặp và cách tra cứu kết quả. Chi tiết kỹ thuật do nhóm thiết kế, nhưng kết quả mong đợi phải được ghi rõ trong yêu cầu.

**Mã đơn chỉ có ích nếu quầy sử dụng được.** Phải có danh sách hoặc công cụ đối chiếu cho nhân viên. Đó là phụ thuộc bắt buộc của lát cắt, dù người đặt món không nhìn thấy phần này.

**Một luồng hỗ trợ tối thiểu vẫn cần có.** Chưa làm công cụ đổi món tự động không có nghĩa là có thể bỏ mặc người nhận sai món. Bản đầu có thể dùng một kênh hỗ trợ thủ công rõ ràng, với người phụ trách, cách xử lý và thông tin cần cung cấp.

**Thông tin cá nhân không phải chi tiết phụ.** Chỉ thu thập dữ liệu cần cho đơn, giới hạn người xem và làm rõ thời hạn lưu giữ phù hợp. Không dùng story map để mặc định rằng càng thu thập nhiều thì càng tốt.

### 4.3. Một làn hỗ trợ cho vận hành

| Điểm trong hành trình | Việc hậu trường cần có | Vì sao không thể bỏ qua |
|---|---|---|
| Xem thực đơn | Nhập món, giá, số suất và thông tin hiển thị chính xác | Sai thông tin khiến người dùng ra quyết định sai |
| Gửi đơn | Kiểm tra giờ chốt và khả năng nhận thêm đơn | Tránh xác nhận điều quầy không thể thực hiện |
| Chuẩn bị nhận | Tổng hợp danh sách đã chốt cho quầy | Có đơn trong ứng dụng nhưng không có ở quầy là trải nghiệm thất bại |
| Nhận bữa | Đối chiếu mã, ghi nhận đã nhận, thu tiền tại quầy | Nối kết quả số với việc nhận bữa thực tế |
| Có sự cố | Một đầu mối chịu trách nhiệm xử lý | Người dùng biết phải làm gì thay vì tự tìm người hỗ trợ |

Bản đồ người mua và làn hỗ trợ cần được xem cùng nhau khi quyết định phát hành. Không nhất thiết tự động hóa toàn bộ hậu trường ngay, nhưng quy trình thủ công phải khả thi và được kiểm tra với người thực hiện.

### 4.4. Hồ sơ lát cắt hoàn chỉnh để rà soát

Đây là đầu ra mẫu của buổi mapping, không phải số liệu hay chính sách của dịch vụ có thật. Trong phạm vi minh họa, nhóm chốt thêm: thời điểm tiếp nhận do hệ thống ghi nhận theo giờ địa phương của quầy; yêu cầu mới phải đến **trước 10:00**, đúng 10:00 không được nhận. Tra cứu một yêu cầu đã được chấp nhận trước giờ chốt không phải đặt đơn mới.

**Tên lát cắt:** Đặt và nhận một suất tại một quầy. **Giả thuyết:** Người đặt trước đi hết hành trình đến nhận đúng bữa, không chỉ hoàn tất thao tác tạo đơn. **Ngoài phạm vi:** nhiều tòa nhà, nhiều suất mỗi đơn, thanh toán trực tuyến, món yêu thích và đánh giá sao. Không có luồng hủy tự phục vụ; yêu cầu đổi/hủy trong thử nghiệm được chuyển đến đầu mối quầy và ghi nhận kết quả, không tự ý hoàn suất lại để nhận đơn khác.

| Mã thẻ mẫu | Vị trí trên bản đồ và phần việc trong lát cắt | Điều kiện chấp nhận kiểm chứng được |
|---|---|---|
| BT-01 | Xem lựa chọn: món, giá, tình trạng và thành phần đã được quầy xác nhận | Với thực đơn hôm nay đã nhập, người dùng đọc được thông tin từng món và phân biệt món hết suất; không tự gắn nhãn bảo đảm chế độ ăn khi chưa có thông tin |
| BT-02 | Chọn suất: chọn đúng một món và xem lại | Trước khi gửi, người dùng thấy một suất, giá và khung nhận 11:30–12:30 tại quầy duy nhất; có thể quay lại sửa |
| BT-07 | Gửi và biết kết quả: xét điều kiện, xác nhận hoặc giải thích chưa nhận đơn | Khi còn suất và trước 10:00, một yêu cầu hợp lệ chỉ tạo một đơn; xác nhận có mã, món, giá, giờ, điểm nhận và trả tiền tại quầy |
| BT-08 | Theo dõi: mở lại kết quả của yêu cầu đã gửi | Nếu phản hồi bị gián đoạn, tra cứu hoặc gửi lại cùng yêu cầu trả về đơn cũ khi đã có; khi chưa xác định được phải nói rõ đang kiểm tra, không báo chắc thất bại |
| BT-09 | Nhận bữa: đưa mã và đối chiếu | Với đơn được chấp nhận có trong danh sách quầy, nhân viên đối chiếu đúng món, giao một suất, thu tiền và ghi nhận đã nhận một lần; mã đã nhận không dùng nhận thêm |
| BT-10 | Xử lý vấn đề: không thấy đơn, sai món hoặc cần đổi/hủy | Người dùng thấy đầu mối tại quầy; nhân viên kiểm tra mã hoặc thông tin tra cứu tối thiểu, ghi nhận cách xử lý. Chỉ ghi nhận thành công khi thực sự giao đúng món; không thể phục vụ thì ghi sự cố |
| OPS-01 | Làn hỗ trợ: công bố thực đơn và chuyển danh sách | Trước mở đặt có người kiểm tra thực đơn; trước khung nhận, quầy có danh sách đơn được chấp nhận và có cách tra soát đơn thiếu; không công khai danh sách thông tin liên hệ cho khách khác |

Các điều kiện về khả năng tiếp cận và quyền xem dữ liệu áp dụng xuyên các thẻ: nội dung xác nhận không chỉ truyền đạt bằng màu; nhân viên chỉ xem thông tin cần cho phần việc của mình. Bản mẫu dùng mã đơn và thông tin liên hệ tối thiểu để hỗ trợ tra cứu, không yêu cầu danh bạ hay giấy tờ tùy thân.

**Bảng quyết định cho điểm dễ đứt hành trình:** ưu tiên kiểm tra yêu cầu đã có kết quả trước khi xét điều kiện tạo mới, vì một lần gửi lại có thể đến sau giờ chốt.

| Tình huống đầu vào | Kết quả với đơn | Thông tin/lối thoát cho người dùng |
|---|---|---|
| Cùng yêu cầu đã được chấp nhận, gửi lại kể cả sau 10:00 | Trả lại mã cũ; không trừ thêm suất | Hiện lại thông tin nhận bữa, không báo hết giờ như thể chưa có đơn |
| Chưa biết yêu cầu trước đã tạo đơn hay chưa | Không khuyến khích tạo yêu cầu mới; tiếp tục tra soát | Nêu trạng thái chưa xác định, cách tra cứu và đầu mối hỗ trợ |
| Yêu cầu mới hợp lệ, trước 10:00, còn suất | Chấp nhận một đơn, giảm số suất khả dụng tương ứng | Hiện xác nhận đầy đủ |
| Yêu cầu mới đến đúng hoặc sau 10:00 | Không tạo đơn | Báo đã chốt đơn, không hứa chắc có suất tại quầy |
| Yêu cầu mới trước 10:00 nhưng suất cuối đã được người khác giữ thành công | Không tạo đơn và không xác nhận khống | Báo hết suất; cho chọn món khác còn bán trong thời gian cho phép |

**Kịch bản đi bộ từ đầu đến cuối:** Trong một ngày thử nghiệm giả định, lúc 09:45 món cơm rau còn suất và giá hiển thị 45.000 đồng. Người đặt xem thông tin, chọn một suất, kiểm tra khung nhận rồi gửi; hệ thống chấp nhận và trả mã minh họa BT-A01. Người đặt mở lại mã; trước khung nhận, danh sách quầy có đúng một đơn BT-A01. Lúc 11:45 người đặt đưa mã, nhân viên đối chiếu cơm rau, giao đúng suất, thu 45.000 đồng và đánh dấu đã nhận. Đơn này góp một đơn vào mẫu số “được chấp nhận” và một đơn vào tử số “nhận đúng”; việc chỉ hiển thị mã chưa được tính là nhận thành công.

**Nhánh ngoại lệ cần chạy cùng kịch bản:** Nếu mất phản hồi sau khi BT-A01 đã được tạo, lần gửi lại cùng yêu cầu trả BT-A01, không phát sinh mã mới. Nếu quầy không tìm thấy BT-A01, nhân viên tra soát qua đầu mối đã phân công, không tự giao một đơn mới rồi ghi nhận hai lần; nếu không thể giao, ghi nhận sự cố và không cộng vào tử số nhận đúng.

Ba quyết định thiết kế đáng giữ khi giảm phạm vi:

1. **Giảm số điểm nhận, không bỏ bước nhận:** một tòa nhà giảm độ rộng, nhưng giữ BT-09 và OPS-01 mới chứng minh được kết quả ngoài ứng dụng.
2. **Đơn giản hóa thanh toán, không bỏ tính xác định của đơn:** trả tại quầy thay được thanh toán trực tuyến; không thay được việc tra cứu kết quả và ngăn đơn lặp của BT-07/08.
3. **Giữ hỗ trợ và quyền riêng tư như điều kiện chung:** vận hành thủ công vẫn cần đầu mối, dữ liệu vừa đủ và bản ghi sự cố. Nếu đẩy hết xuống hàng “sau này”, lát cắt đầu sẽ che giấu cả thất bại phục vụ lẫn rủi ro lộ thông tin.

Đầu ra của buổi rà soát là bản đồ ở mục 4.1, các thẻ và tiêu chí trên, danh sách ngoài phạm vi và kịch bản nghiệm thu. Nhóm chỉ cho nhận đơn thật sau khi kiểm tra cả quầy, hỗ trợ và các nhánh lỗi, không chỉ vì đã chọn đủ thẻ trên bảng.

## 5. Cắt một bản phát hành mỏng nhưng đi được từ đầu đến cuối

### 5.1. Cắt dọc theo hành trình, không cắt theo phòng ban

Một cách cắt sai là:

- Bản 1: toàn bộ danh sách món và bộ lọc.
- Bản 2: giỏ hàng và tạo đơn.
- Bản 3: xác nhận và hỗ trợ nhận món.

Bản 1 có thể giúp thử khả năng tìm món, nhưng không phải bản sản phẩm dùng được để đặt và nhận bữa. Nếu gọi nó là bản phát hành hoàn chỉnh cho mục tiêu đặt trước, nhóm sẽ đánh giá sai mức độ sẵn sàng.

Cách cắt phù hợp hơn cho BếpTrưa:

> Một người dùng tại một tòa nhà đặt một suất trong thực đơn hôm nay, trước giờ chốt, nhận được xác nhận rõ ràng và dùng mã để nhận đúng suất tại quầy; có đường xử lý cơ bản nếu việc đặt hoặc nhận không thành công.

Nhóm giảm **độ rộng** bằng một tòa nhà, một quầy và một suất mỗi đơn. Nhóm giảm **độ tinh vi** bằng trả tiền tại quầy và hỗ trợ thủ công. Nhóm không cắt mất bước xác nhận hoặc đối chiếu khi nhận, vì các bước đó quyết định việc hoàn tất mục tiêu.

### 5.2. Đặt câu hỏi trước khi kéo một thẻ xuống bản sau

1. Bỏ thẻ này thì người dùng còn đạt được mục tiêu của lát cắt không?
2. Nếu lỗi hoặc ngoại lệ xảy ra, còn lối thoát dễ hiểu và chấp nhận được không?
3. Có cách đơn giản hoặc thủ công nào đạt cùng kết quả không?
4. Việc bỏ thẻ làm phát sinh rủi ro gì về vận hành, độ tin cậy, quyền riêng tư hoặc khả năng tiếp cận?
5. Những phụ thuộc cần cho thẻ còn lại đã được tính vào phạm vi chưa?

Một tính năng không cần cho đa số người dùng vẫn có thể bắt buộc với nhóm đang phục vụ hoặc với mức chất lượng tối thiểu. Vì vậy, “ít người dùng” không đủ để kết luận “để sau”.

### 5.3. Phân biệt lát cắt học hỏi với lát cắt vận hành thật

Có ít nhất ba kết quả khác nhau mà nhóm có thể tạo ra:

- **Nguyên mẫu để nghiên cứu:** mô phỏng luồng để quan sát cách hiểu và thao tác; chưa nhận đơn thật.
- **Thử nghiệm dịch vụ có người hỗ trợ:** người dùng thật đạt mục tiêu, nhưng một số bước hậu trường làm thủ công.
- **Bản phát hành vận hành:** đủ khả năng phục vụ trong phạm vi công bố, có hỗ trợ, theo dõi và xử lý lỗi tương ứng.

Đừng dùng kết quả kiểm thử nguyên mẫu để kết luận rằng hệ thống đã xử lý tốt việc hết suất, hoặc rằng vận hành có thể đáp ứng số đơn thật. Mỗi lát cắt cần ghi rõ nó cho phép học điều gì và chưa chứng minh điều gì.

## 6. Từ story map đến yêu cầu có thể triển khai

Một thẻ trên bản đồ là điểm bắt đầu cho cuộc trao đổi, không phải hợp đồng đầy đủ. Khi một câu chuyện sắp được làm, chuyển nó thành mục backlog có liên kết về vị trí và mục tiêu trên bản đồ.

Ví dụ với thẻ “Nhận kết quả đặt rõ ràng”:

```text
Mã minh họa: BT-07
Vị trí: Gửi yêu cầu đặt → Nhận kết quả
Lát cắt: Thử nghiệm đặt trước tại một tòa nhà

Nhu cầu:
Là người đặt bữa trưa,
tôi muốn biết chắc yêu cầu của mình đã được ghi nhận hay chưa,
để không đặt trùng và biết có thể đến quầy nhận món hay không.

Phạm vi:
- Một suất mỗi đơn; đơn trong ngày; trước giờ chốt 10:00.
- Trả tiền tại quầy, không có thanh toán trực tuyến.
- Khi nhận đơn thành công, có mã, món, giá, giờ và điểm nhận.

Ví dụ tiêu chí chấp nhận:
1. Còn suất và trước giờ chốt:
   việc gửi hợp lệ tạo một đơn; kết quả hiển thị đủ thông tin xác nhận.
2. Hết suất trước khi xác nhận:
   không xác nhận đơn; thông báo hết suất và cho phép quay lại chọn món.
3. Đã qua giờ chốt:
   không nhận đơn mới; thông báo lý do và bước tiếp theo phù hợp.
4. Người dùng gửi lại cùng một yêu cầu sau khi chưa thấy kết quả:
   không tạo thêm đơn ngoài ý định; có cách xác định đơn đã tạo hay chưa.

Cần làm rõ cùng nhóm:
- Quy ước giờ hệ thống và ranh giới nhận đơn tại 10:00.
- Cách khôi phục, tra cứu khi phản hồi mạng bị gián đoạn.
- Thông tin liên hệ tối thiểu và quyền truy cập danh sách đơn.

Phụ thuộc:
Kiểm tra số suất; tạo mã; danh sách cho quầy; hướng dẫn hỗ trợ.
```

Đây là bản khởi đầu cho refinement, chưa phải đặc tả cuối cùng. Các câu hỏi còn mở phải được giải quyết trước khi nhóm coi mục này đủ rõ để cam kết triển khai; hồ sơ ở mục 4.4 minh họa cách chốt một số câu trả lời cho chính lát cắt mẫu, không phải quy tắc áp dụng sẵn cho mọi dịch vụ.

### Giữ một nguồn quản lý công việc rõ ràng

Bản đồ có thể giữ các câu chuyện ở mức tổng quan; công cụ backlog giữ trạng thái chi tiết và công việc kỹ thuật. Dùng mã hoặc liên kết để nối hai nơi. Tránh quản lý hai bản mô tả dài độc lập rồi để chúng mâu thuẫn.

Không ép mỗi thẻ bản đồ tương ứng đúng một ticket. Một thẻ lớn có thể tách thành nhiều mục; nhiều thẻ nhỏ đôi khi được triển khai cùng một thay đổi. Điều cần bảo toàn là khả năng truy ngược: mục này phục vụ bước nào, lát cắt nào và kết quả nào.

Các yêu cầu cắt ngang như đọc được bằng công nghệ hỗ trợ, bảo vệ thông tin đơn, theo dõi lỗi hay xử lý mất kết nối phải được phản ánh trong tiêu chí chất lượng và các mục công việc liên quan. Không coi “đã tô màu xong trên bản đồ” là bằng chứng sản phẩm đã đạt các yêu cầu đó.

## 7. Dùng bản đồ để ưu tiên mà không bỏ qua bằng chứng

Story mapping cho thấy **vị trí và tính hoàn chỉnh** của yêu cầu. Nó không tự tính ra thứ tự ưu tiên tối ưu. Khi chọn giữa các câu chuyện, vẫn cần xét:

- Giá trị và mức độ ảnh hưởng đến kết quả người dùng.
- Bằng chứng về nhu cầu, tần suất và mức độ nghiêm trọng của vấn đề.
- Khả năng giảm rủi ro hoặc kiểm chứng giả định quan trọng.
- Công sức, phụ thuộc và khả năng vận hành.
- Phạm vi người dùng mà lát cắt đang cam kết phục vụ.

Ví dụ, “Lưu món yêu thích” có thể giúp giảm thao tác ở lần sau. Nhưng nếu đơn thường không được nhận vì người dùng không hiểu xác nhận, cải thiện thông tin nhận món có thể quan trọng hơn. Ngược lại, nếu chưa có dữ liệu, nhóm không nên trình bày nhận định này như sự thật đã được xác nhận.

Một quyết định ưu tiên tốt có thể được ghi ngắn gọn:

> Chưa đưa món yêu thích vào lát cắt đầu. Giả định cần kiểm chứng trước là người dùng có hoàn tất việc nhận đơn hay không. Món yêu thích không bắt buộc cho lượt đặt đầu; sẽ xem lại khi có bằng chứng về nhu cầu đặt lặp lại và các điểm nghẽn của hành trình.

Cách ghi này lưu lại lý do, giúp nhóm thay đổi quyết định khi bằng chứng thay đổi mà không biến cuộc thảo luận thành tranh luận về cam kết cũ.

## 8. Đưa bản đồ vào lộ trình, ra mắt và đo lường

### 8.1. Diễn đạt lộ trình bằng năng lực và kết quả

Thay vì đưa toàn bộ hàng thẻ vào một lịch cố định, nhóm có thể mô tả các bước phát triển như:

- Kiểm chứng khả năng đặt và nhận một suất tại một điểm nhận.
- Giảm những nguyên nhân bỏ nhận có bằng chứng từ thử nghiệm.
- Mở rộng phạm vi phục vụ khi quy trình nhận đơn và chuẩn bị đã đáp ứng được.

Các bước sau không mặc nhiên là cam kết tính năng hoặc ngày giao. Chúng cần được xem lại theo dữ liệu và năng lực. Story map giúp thấy lựa chọn mở rộng; roadmap giúp truyền đạt thứ tự giải quyết các kết quả quan trọng.

### 8.2. Đi qua hành trình trong buổi rà soát trước ra mắt

Không chỉ trình diễn từng tính năng độc lập. Hãy chạy trọn một kịch bản:

1. Người dùng vào xem món và chọn một suất.
2. Gửi đơn hợp lệ rồi mở lại xác nhận.
3. Nhân viên quầy tìm được đúng đơn trong danh sách.
4. Người dùng đưa mã, nhận món và được ghi nhận đã nhận.
5. Nhóm thử thêm tình huống hết suất, qua giờ chốt và không thấy kết quả sau khi gửi.

Rà soát cả nội dung hướng dẫn, đầu mối hỗ trợ, năng lực chuẩn bị và cách nhận biết sự cố. Lát cắt nhỏ vẫn cần được kiểm tra đầu cuối trong phạm vi mà nhóm tuyên bố phục vụ.

### 8.3. Gắn đo lường với bước, nhưng kết luận bằng kết quả

Với BếpTrưa, nhóm có thể theo dõi:

| Cần hiểu gì? | Dữ liệu gợi ý | Điều cần thận trọng |
|---|---|---|
| Người xem món có đi tiếp không? | Lượt xem, lượt bắt đầu đặt, lượt tạo đơn hợp lệ | Nhiều lượt xem không tự chứng minh nhu cầu trả tiền |
| Người đặt có nhận được bữa không? | Đơn được chấp nhận, đơn được quầy ghi nhận đã nhận | Cần đối chiếu cả thao tác quầy bị quên ghi nhận |
| Bước xác nhận có gây bối rối không? | Lỗi xác nhận, yêu cầu gửi lại, câu hỏi hỗ trợ, quan sát người dùng | Một chỉ số tổng hợp không nói đủ nguyên nhân |
| Phạm vi thử nghiệm có vận hành ổn không? | Sai món, đơn không tìm thấy, thời gian chờ, khối lượng hỗ trợ | Tỷ lệ nhận cao vẫn có thể che giấu chi phí vận hành quá lớn |

Ví dụ chỉ số kết quả:

**Tỷ lệ nhận thành công = Số đơn được nhận đúng theo định nghĩa đã thống nhất / Số đơn được chấp nhận thuộc cùng nhóm theo dõi.**

Trước khi dùng chỉ số, nhóm cần chốt “nhận đúng” nghĩa là gì, đo trong khoảng thời gian nào, xử lý đơn hủy ra sao và lấy bằng chứng từ đâu. Không thay mẫu số giữa các lần so sánh mà không ghi nhận. Mọi ngưỡng thành công phải được chọn theo bối cảnh thử nghiệm; không có một con số phổ quát áp dụng cho mọi sản phẩm.

Thu thập vừa đủ dữ liệu để kiểm tra giả thuyết, ưu tiên dữ liệu tổng hợp khi có thể. Sau đó đưa phát hiện trở lại bản đồ: bước nào đang cản trở kết quả, giả định nào sai, và lát cắt tiếp theo cần thay đổi gì.

## 9. Giữ bản đồ sống mà không biến nó thành công việc hành chính

Story map hữu ích khi được dùng để quyết định, không phải khi có thật nhiều thẻ. Những thời điểm đáng xem lại gồm:

- Sau nghiên cứu phát hiện cách làm việc khác với giả định ban đầu.
- Trước khi chốt một lát cắt hoặc thay đổi phạm vi.
- Khi phát hiện phụ thuộc có thể làm đứt hành trình.
- Sau bản ra mắt có kết quả khác mong đợi.

Một lần cập nhật có thể chỉ gồm đổi tên bước, gỡ giả định sai, thêm nhánh lỗi hoặc chuyển một câu chuyện giữa các lát cắt. Ghi lại quyết định đáng kể và lý do; không cần lưu nhật ký cho mọi thao tác kéo thẻ.

Nếu bản đồ quá lớn để kể lại, hãy giữ một bản cấp cao và tách các phần có độ phức tạp riêng. Khi tách, giữ rõ điểm vào, điểm ra và kết quả để các bản đồ con không trở thành những danh sách tính năng rời rạc mới.

## Lỗi thường gặp và cách sửa

| Sai lầm và biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng sơ đồ chức năng làm story map: hàng ngang là tài khoản, thông báo, báo cáo, cơ sở dữ liệu | Bắt đầu từ cấu trúc hệ thống nên không thấy người dùng có hoàn tất công việc không | Kể lại công việc thực tế; đổi “cơ sở dữ liệu” thành phụ thuộc hỗ trợ “Gửi và biết kết quả đặt” |
| Chỉ vẽ luồng thuận lợi: thiếu hết hàng, thiếu dữ liệu, gửi lỗi, đổi ý | Kịch bản trình diễn thành công che khuất người dùng bị kẹt khi vận hành thật | Thêm nhánh hết suất và mất phản hồi; ghi rõ có tạo đơn không và người dùng làm gì tiếp |
| Làm thật sâu bước đầu, để trống bước cuối: tìm kiếm tốt nhưng chưa có xác nhận hoặc nhận kết quả | Tối ưu từng phần khiến bản đầu không tạo được giá trị đã công bố | Bỏ lọc nâng cao, giữ xem món cơ bản và dành nguồn lực cho mã nhận cùng đối chiếu quầy |
| Coi bản đồ là bằng chứng nhu cầu: “mọi người trong workshop đều thích nên chắc khách hàng cần” | Đồng thuận nội bộ thay cho bằng chứng; nhóm đầu tư vào giả định chưa kiểm chứng | Gắn nhãn giả định “chấp nhận trả tại quầy”; đặt thử nghiệm quan sát hành vi trước khi mở rộng |
| Lẫn người mua và người vận hành: một tuyến liên tục đổi chủ thể | Không rõ ai nhận bàn giao; đơn được tạo nhưng quầy không chuẩn bị | Tách làn người đặt và quầy, nối BT-07 với OPS-01, chỉ định người kiểm tra danh sách trước khung nhận |
| Hoãn mọi việc không nhìn thấy trên giao diện: thiếu đối chiếu quầy, bảo vệ dữ liệu hoặc theo dõi lỗi | Cắt theo độ nổi bật thay vì mức cần thiết; có thể phục vụ sai hoặc lộ danh sách đơn | Liên kết công việc hỗ trợ với thẻ người dùng; đặt quyền xem và ghi nhận sự cố thành điều kiện chung của lát cắt |
| Coi hàng dưới là cam kết tương lai: mọi ý tưởng đều phải có trên roadmap | Người liên quan hiểu lựa chọn như lời hứa; nhóm mất khả năng đổi hướng theo dữ liệu | Đánh dấu “lựa chọn cần kiểm chứng” và ghi lý do xem lại; chỉ chuyển thành phạm vi khi có quyết định rõ |
| Bản đồ lệch khỏi backlog: ticket xong nhưng không chỉ ra đường đi nào dùng được | Hai bản mô tả độc lập làm mất liên kết giữa tiến độ và kết quả | Gắn mã thẻ vào ticket, rà soát lại lúc đổi phạm vi và demo một hành trình hoàn chỉnh thay vì đếm thẻ hoàn thành |

## Bài thực hành

Các bài độc lập; dữ kiện mỗi bài đủ để tự giải và không dùng kết quả của bài trước. Dữ liệu đều là giả định phục vụ học tập.

### Bài 1. Cơ bản: tìm lại công việc thay cho cấu trúc chức năng

**Đầu vào:** Nhân viên cần xin nghỉ một ngày và biết quyết định trước khi sắp xếp công việc. Danh sách hiện tại gồm “tài khoản, biểu mẫu, cơ sở dữ liệu, thông báo”. Nhóm đã xác định công việc là: kiểm tra số ngày còn lại; chọn ngày; gửi đề nghị; theo dõi phản hồi; xác nhận lịch bàn giao sau khi được duyệt. Trưởng nhóm là người duyệt và phân công người nhận bàn giao.

**Đầu ra:** Viết xương sống năm bước bằng động từ, đặt hai công việc của trưởng nhóm vào làn hỗ trợ và chỉ ra vì sao “thông báo” không đủ làm điểm kết thúc. Không cần thiết kế các màn hình.

### Bài 2. Xử lý biên: giữ đường đi khi không còn chỗ

**Đầu vào:** Dịch vụ đặt chỗ hội thảo chỉ còn một ghế. Hai người cùng thấy “còn ghế”; chỉ người được hệ thống chấp nhận mới có chỗ. Hành trình hiện có: xem chương trình → chọn chỗ → gửi đăng ký → nhận mã → check-in tại cửa. Người thứ hai có thể hết chỗ trước khi xác nhận; người thứ nhất có thể mất phản hồi sau khi đăng ký đã được chấp nhận. Không có danh sách chờ trong thử nghiệm.

**Đầu ra:** Với mỗi ngoại lệ, ghi điểm rẽ trên bản đồ, điều không được xảy ra và lối thoát cho người dùng. Viết một tiêu chí Given–When–Then cho từng ngoại lệ và nêu một kiểm tra ở cửa vào để bảo đảm đầu-cuối.

### Bài 3. Thiết kế liên kết từ bản đồ xuống backlog

**Đầu vào:** Một thư viện cho đặt giữ một cuốn sách trong một ngày. Xương sống là tìm sách → gửi yêu cầu giữ → biết kết quả → đến quầy → nhận sách. Thẻ TV-04 “Biết kết quả giữ sách” chưa có mô tả; nhân viên phải có danh sách giữ sách để trao đúng cuốn. Khi hết bản trước lúc xác nhận thì không nhận giữ; khi đã giữ thành công mà mất phản hồi thì gửi lại cùng yêu cầu phải trả kết quả cũ. Không có thanh toán, giao tận nhà hay gia hạn trong phạm vi.

**Đầu ra:** Viết mục backlog cho TV-04 gồm vai trò/nhu cầu/lợi ích, vị trí trên bản đồ, phạm vi, ba tiêu chí chấp nhận cho thành công và hai ngoại lệ đã nêu, cùng một phụ thuộc vận hành. Giải thích vì sao không thêm “giao tận nhà” để làm thẻ này hoàn chỉnh.

### Bài 4. Tổng hợp: chọn lát cắt cho BếpTrưa

Sử dụng đúng tình huống minh họa: một tòa nhà, một quầy, nhận từ 11:30 đến 12:30, chốt đơn trước 10:00, mỗi đơn một suất, trả tiền tại quầy. Mục tiêu lát cắt là kiểm chứng người dùng có đặt trước và nhận được bữa trưa hay không.

Bạn có các thẻ sau, chưa được sắp xếp:

1. Xem món, giá và tình trạng còn suất.
2. Chọn một suất và xem lại lựa chọn.
3. Kiểm tra giờ chốt và số suất khi xác nhận.
4. Nhận mã cùng thông tin món, giờ và điểm nhận.
5. Nhân viên quầy có danh sách để đối chiếu và ghi nhận đã nhận.
6. Xem cách liên hệ hỗ trợ khi không thấy đơn hoặc nhận sai món.
7. Lưu món yêu thích.
8. Thanh toán trực tuyến.
9. Chọn một trong nhiều tòa nhà nhận món.
10. Biết kết quả của yêu cầu đã gửi khi phản hồi bị gián đoạn, không vô tình đặt trùng.
11. Nhân viên nhập thực đơn và số suất trong ngày.
12. Đánh giá món bằng sao.

Hãy thực hiện bốn việc:

- Vẽ xương sống gồm các bước của người đặt món; đưa thẻ hậu trường vào làn hỗ trợ phù hợp.
- Chọn những thẻ cần cho lát cắt đầu và giải thích vì sao những thẻ còn lại chưa cần.
- Viết hai tình huống ngoại lệ phải kiểm tra trước khi nhận đơn thật.
- Chọn một chỉ số kết quả và một chỉ số giúp bảo vệ chất lượng trải nghiệm. Nêu rõ cách hiểu, không cần đặt ngưỡng số tùy ý.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

#### Bài 1

Xương sống: **Kiểm tra số ngày nghỉ → Chọn ngày → Gửi đề nghị → Theo dõi quyết định → Chốt lịch bàn giao đã được duyệt**. Làn hỗ trợ gồm trưởng nhóm duyệt/từ chối gắn với bước theo dõi và trưởng nhóm phân công người nhận gắn với bước bàn giao. “Thông báo” chỉ là phương tiện chuyển tin: một thông báo gửi đi không chứng minh nhân viên biết quyết định hay có thể sắp xếp công việc. Kết quả cần là biết quyết định và, nếu được duyệt, chốt được bàn giao; nếu bị từ chối, biết lý do và cách chọn ngày khác.

#### Bài 2

- **Hết ghế ở bước gửi đăng ký:** không xác nhận vượt số ghế; thông báo hết chỗ và cho quay lại xem lựa chọn hoặc kết thúc, không hứa có danh sách chờ. Given ghế cuối đã được người khác giữ thành công, When yêu cầu mới được xử lý, Then không tạo đăng ký được chấp nhận và người dùng thấy rõ chưa có chỗ. Điều này ngăn hai mã hợp lệ cho một ghế.
- **Mất phản hồi ở bước nhận mã:** không coi im lặng là thất bại chắc chắn và không tạo mã thứ hai. Given đăng ký đã được chấp nhận nhưng phản hồi bị mất, When người dùng tra cứu hoặc gửi lại cùng yêu cầu, Then trả lại mã ban đầu, không chiếm thêm ghế. Trong lúc chưa xác định được kết quả, hướng dẫn tiếp tục tra cứu thay vì đăng ký mới.
- **Kiểm tra tại cửa:** mã đã xác nhận phải có trong danh sách check-in; nhân viên đối chiếu, đánh dấu đã vào một lần, mã dùng lại không cho vào lần hai. Đây là bằng chứng bàn giao thực tế mà chỉ tạo mã trên ứng dụng chưa chứng minh được.

#### Bài 3

**TV-04 — Biết kết quả giữ sách**, vị trí “Gửi yêu cầu giữ → Biết kết quả”, lát cắt một thư viện/một cuốn/một ngày. Là bạn đọc, tôi muốn biết yêu cầu đã được nhận hay chưa để chỉ đến quầy khi có sách được giữ cho mình. Phạm vi gồm xác nhận hoặc từ chối giữ, mã tra cứu và hướng dẫn nhận trong ngày; không gồm giao tận nhà, thanh toán hoặc gia hạn.

1. Given còn một bản khả dụng và yêu cầu hợp lệ, When thư viện chấp nhận, Then tạo đúng một lượt giữ, hiện mã, tên sách, quầy và hạn nhận trong ngày.
2. Given bản cuối không còn khả dụng trước khi xác nhận, When xử lý yêu cầu mới, Then không nhận giữ, báo rõ hết bản và cho quay lại tìm sách khác. Không hứa giữ sách khi chưa có.
3. Given lượt giữ đã thành công nhưng mất phản hồi, When tra cứu hoặc gửi lại cùng yêu cầu, Then trả lại mã cũ, không giữ thêm bản. Đây là điều kiện về kết quả, chưa ép công nghệ triển khai.

Phụ thuộc: nhân viên quầy truy cập danh sách lượt giữ được chấp nhận và ghi nhận đã trao đúng sách. “Giao tận nhà” mở rộng kết quả và vận hành; không cần cho mục tiêu đến quầy nhận sách nên không phải điều kiện làm TV-04 rõ hơn.

#### Bài 4

Một cách chia hợp lý là: **xem lựa chọn → chọn suất → gửi và biết kết quả → chuẩn bị nhận → nhận và xử lý sự cố**. Thẻ 5 và 11 thuộc làn hỗ trợ, nhưng không vì thế mà nằm ngoài phạm vi bắt buộc.

Các thẻ **1, 2, 3, 4, 5, 6, 10 và 11** hỗ trợ trực tiếp một hành trình có thể vận hành trong phạm vi đã nêu. Thẻ 7 và 12 là khả năng mở rộng chưa cần để chứng minh lượt đặt đầu tiên thành công. Thẻ 8 có phương án thay thế đã xác định là trả tại quầy. Thẻ 9 mở rộng sang nhiều tòa nhà, trái với giới hạn của lát cắt hiện tại.

Danh sách được chọn chưa đủ để khẳng định sẵn sàng ra mắt. Nhóm vẫn phải làm rõ các quy tắc nghiệp vụ, thông tin cần thu thập, cách bảo vệ dữ liệu, khả năng tiếp cận, thao tác tại quầy và trách nhiệm hỗ trợ.

Hai ngoại lệ nên kiểm tra là **hết suất ngay trước lúc xác nhận** và **gửi lại sau khi mất phản hồi**. Trường hợp đầu không được xác nhận khống, phải báo hết suất và cho chọn lại khi còn giờ; trường hợp sau phải tra cứu kết quả cũ, không tạo đơn lặp. Cũng có thể chọn đặt sau giờ chốt hoặc không tìm thấy đơn tại quầy, miễn giải thích được mức rủi ro và lối thoát.

Chỉ số kết quả: **số đơn nhận đúng / tổng đơn được chấp nhận trong cùng ngày thử nghiệm**, đối chiếu danh sách quầy; đơn không thể phục vụ không tính vào tử số. Chỉ số bảo vệ chất lượng: **số đơn giao sai / tổng đơn thực tế đã giao cùng ngày**, ghi nhận qua quầy và hỗ trợ rồi loại ghi trùng theo mã đơn. Có thể dùng thời gian chờ từ lúc đưa mã đến lúc nhận thay thế, nhưng phải định nghĩa cách ghi. Không chỉ đo số đơn tạo ra rồi kết luận trải nghiệm đầu-cuối đã tốt; cần theo dõi riêng các yêu cầu đổi/hủy để giải thích kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Chiều ngang và chiều dọc của story map thể hiện điều gì khác nhau?
2. Một thẻ chỉ ghi “Xem xác nhận” đã đủ thay thế mục backlog sẵn sàng triển khai chưa? Vì sao?
3. Nếu lát cắt có nhiều màn hình hoàn chỉnh nhưng chưa có người nhận bàn giao vận hành, có thể kết luận nó đầu-cuối không?
4. Khi nào việc chọn một quầy nhận thay vì nhiều quầy là giảm phạm vi hợp lý, và khác gì với bỏ bước nhận bữa?
5. Vì sao một thẻ được cả workshop đồng ý vẫn cần gắn nhãn giả định?
6. Nếu tỷ lệ tạo đơn tăng nhưng tỷ lệ nhận đúng giảm, nên dùng story map để quyết định bước tiếp theo thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chiều ngang kể công việc theo trình tự có ý nghĩa với người dùng; chiều dọc chứa lựa chọn chi tiết, mức độ tinh vi và các lát cắt. Nó không phải kế hoạch frontend trước, backend sau và không tự cho thứ hạng tuyệt đối giữa mọi thẻ.
2. Chưa đủ. Thẻ là lời nhắc trao đổi; mục gần triển khai cần vai trò, kết quả, phạm vi, tiêu chí chấp nhận và ngoại lệ như gửi lại sau mất phản hồi. Nếu thiếu chúng, mỗi thành viên có thể hiểu “xác nhận” khác nhau.
3. Không, nếu kết quả đã hứa phụ thuộc vào bàn giao đó. Một đơn được ghi nhận nhưng quầy không biết để giao món là hành trình bị đứt; chỉ có thể gọi là nguyên mẫu kiểm chứng phần giao diện nếu công bố rõ giới hạn.
4. Một quầy giảm độ rộng trong khi người dùng thuộc nhóm phục vụ vẫn nhận được bữa. Bỏ nhận bữa cắt mất kết quả cuối; chỉ phù hợp nếu đổi mục tiêu thành nghiên cứu một phần luồng, không còn tuyên bố kiểm chứng dịch vụ đặt-và-nhận.
5. Vì đồng thuận nội bộ không thay thế quan sát hay thử nghiệm với người dùng. Gắn nhãn giúp tách điều đang tin với điều có bằng chứng, từ đó chọn việc cần kiểm chứng trước khi đầu tư sâu.
6. Kiểm tra định nghĩa và chất lượng dữ liệu trước, rồi lần theo bước xác nhận, chuẩn bị, bàn giao và hỗ trợ để tìm điểm rơi rụng. Có thể cần sửa bước nhận thay vì thêm tính năng thu hút đặt; bản đồ định vị chỗ cần tìm bằng chứng, không tự chứng minh nguyên nhân.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ một vai trò chính, bối cảnh, điểm bắt đầu và kết quả kết thúc của hành trình.
- [ ] Xương sống đọc được như công việc người dùng, không là danh sách phòng ban hay thành phần kỹ thuật.
- [ ] Tách các vai trò hỗ trợ và đánh dấu người nhận bàn giao ở mỗi phụ thuộc vận hành.
- [ ] Chỉ dùng các thẻ đã chọn vẫn kể được đường đi từ nhu cầu đến kết quả của lát cắt.
- [ ] Mỗi nhóm thẻ giữ/hoãn có lý do gắn với mục tiêu, giới hạn và phương án thay thế cụ thể.
- [ ] Phân biệt được bằng nhãn chữ giữa quan sát, giả định cần kiểm chứng và quyết định phạm vi.
- [ ] Có kịch bản kiểm tra hết khả năng phục vụ, ranh giới giờ chốt và phản hồi chưa xác định; từng kịch bản chỉ rõ có tạo đơn không.
- [ ] Các thẻ sắp triển khai có mã liên kết về bản đồ và tiêu chí chấp nhận; không duy trì hai mô tả dài mâu thuẫn nhau.
- [ ] Người phụ trách đã thử được việc tra cứu, bàn giao và xử lý sai sót, kể cả phần thủ công ngoài ứng dụng.
- [ ] Dữ liệu thu thập vừa đủ; kiểm tra quyền xem danh sách và nội dung lỗi/xác nhận không phụ thuộc riêng vào màu sắc.
- [ ] Chỉ số kết quả có tử số, mẫu số, nhóm theo dõi, nguồn đối chiếu và quy tắc xử lý đổi/hủy; có ít nhất một chỉ số bảo vệ chất lượng.
- [ ] Công bố rõ lát cắt là nguyên mẫu, thử nghiệm có hỗ trợ hay vận hành thật; có mốc xem lại bản đồ theo bằng chứng mới.

## 10. Tóm tắt để áp dụng

Một story map tốt giúp cả nhóm kể cùng một câu chuyện về công việc của người dùng. Chiều ngang giữ mạch hành trình; chiều dọc giúp thảo luận các lựa chọn; những lát cắt cho thấy phạm vi nào có thể tạo ra kết quả hoặc học hỏi có ý nghĩa.

Khi dùng vào công việc, hãy bắt đầu bằng một người dùng, một bối cảnh và một kết quả cụ thể. Đi qua hành trình trước khi đi sâu vào tính năng. Chọn lát cắt nhỏ nhưng liền mạch, làm rõ công việc hỗ trợ và ngoại lệ quan trọng, rồi liên kết xuống backlog để triển khai. Sau khi ra mắt, dùng bằng chứng để sửa bản đồ và quyết định bước tiếp theo.

**Câu hỏi quan trọng nhất không phải “Chúng ta đã hoàn thành bao nhiêu thẻ?”, mà là “Với những gì đã chọn, người dùng có thực sự đi hết công việc cần làm không?”.**

## Tài liệu tham khảo

1. [Jeff Patton — The New User Story Backlog is a Map](https://jpattonassociates.com/the-new-backlog/). Bài gốc của người phát triển thực hành story mapping, dùng để tra cách giữ cấu trúc công việc người dùng khi chuyển từ danh sách backlog phẳng sang bản đồ.
2. [Agile Alliance — Story Mapping](https://agilealliance.org/glossary/story-mapping/). Tra định nghĩa hai chiều sắp xếp câu chuyện và cách các lát cắt giúp giữ đường đi khả dụng xuyên hệ thống.
3. [Atlassian Agile Coach — What is Story Mapping?](https://www.atlassian.com/agile/product-management/story-mapping). Tra thành phần bản đồ, vai trò phối hợp của nhóm và cách gắn hành trình với lựa chọn phạm vi sản phẩm.
