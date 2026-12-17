# Chuẩn bị định vị, trang giới thiệu, demo và tài liệu hỗ trợ

> **Trọng tâm bài học:** Biến cùng một định vị có căn cứ thành trang giới thiệu, demo và tài liệu hỗ trợ nhất quán từ lúc người dùng tìm hiểu đến khi bắt đầu sử dụng. **Nguyên tắc cốt lõi:** Mọi lời hứa phải truy được về khả năng đã xác nhận và điều kiện phát hành; khi phạm vi thay đổi, cập nhật cả hành trình chứ không chỉ sửa một điểm chạm.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Chuyển hiểu biết về vấn đề người dùng và phạm vi phát hành thành một thông điệp định vị có thể kiểm chứng.
- Thiết kế trang giới thiệu giúp đúng nhóm người dùng hiểu giá trị, giới hạn và bước tiếp theo.
- Xây dựng demo kể được một câu chuyện sử dụng, thay vì chỉ đi qua danh sách tính năng.
- Chuẩn bị tài liệu để người dùng bắt đầu, tự xử lý trở ngại và nhận hỗ trợ đúng chỗ.
- Phối hợp duyệt, bàn giao và đo hiệu quả của các tài sản ra mắt mà không tạo lời hứa vượt quá sản phẩm.

Một đợt ra mắt tạo ra chuỗi kỳ vọng: người dùng đọc thông điệp, xem trang giới thiệu, xem thử sản phẩm rồi tự sử dụng. Nếu mỗi điểm chạm kể một câu chuyện khác nhau, tăng lượng truy cập có thể chỉ làm tăng số người thất vọng. Công việc của quản lý sản phẩm là nối bằng chứng về nhu cầu với điều sản phẩm thực sự làm được, rồi giữ mạch đó nhất quán trong toàn bộ bộ tài liệu ra mắt.

## 1. Bốn tài sản, một lời hứa sản phẩm

| Tài sản | Câu hỏi chính cần trả lời | Đầu ra hữu ích |
|---|---|---|
| Định vị | Sản phẩm dành cho ai, trong hoàn cảnh nào, và vì sao họ chọn nó thay cho cách hiện tại? | Bản định vị nội bộ và hệ thống thông điệp |
| Trang giới thiệu | Người này có nên quan tâm và thực hiện bước tiếp theo không? | Trang có thông điệp, bằng chứng, điều kiện sử dụng và lời kêu gọi hành động rõ ràng |
| Demo | Trong một tình huống cụ thể, sản phẩm giúp hoàn thành việc gì và bằng cách nào? | Kịch bản, dữ liệu mẫu, môi trường trình diễn và phương án dự phòng |
| Tài liệu hỗ trợ | Tôi bắt đầu thế nào, làm việc này ra sao, gặp lỗi thì xử lý ở đâu? | Hướng dẫn bắt đầu, bài thao tác, xử lý sự cố, giới hạn và đường liên hệ |

Định vị không phải khẩu hiệu. Khẩu hiệu có thể ngắn và giàu cảm xúc; định vị cần giúp đội ngũ quyết định điều gì nên nói, nói với ai, lấy gì làm bằng chứng và điều gì chưa được hứa.

Trang giới thiệu không thay thế tài liệu hướng dẫn. Demo cũng không thay thế trải nghiệm thực tế. Mỗi tài sản có nhiệm vụ riêng, nhưng phải dùng cùng một cách gọi tính năng, cùng điều kiện cung cấp và cùng giới hạn phát hành.

```mermaid
flowchart TD
    A["Vấn đề và hoàn cảnh sử dụng"] --> B["Định vị và phạm vi đã xác nhận"]
    B --> C["Trang giới thiệu và hành động chính"]
    C --> D["Demo luồng tạo giá trị"]
    D --> E{"Đã có quyền truy cập?"}
    E -->|Có| F["Hướng dẫn bắt đầu sử dụng"]
    E -->|Chưa| G["Giải thích quy trình đăng ký và lời mời"]
    F --> H["Tự trợ giúp hoặc chuyển hỗ trợ"]
    G --> I["Phản hồi và số liệu theo từng bước"]
    H --> I
    I --> B
```

### Tình huống xuyên suốt

Các ví dụ dưới đây sử dụng sản phẩm giả định **Ca Rõ**. Đây là dữ kiện học tập, không phải kết quả nghiên cứu hay cam kết của một sản phẩm có thật.

- Nhóm mục tiêu ban đầu: quản lý nhóm vận hành nhỏ có nhiều ca làm việc.
- Vấn đề: việc cần bàn giao nằm rải rác trong tin nhắn, người nhận không rõ việc nào thuộc trách nhiệm của mình.
- Cách xử lý hiện tại: nhắn trong nhóm chat và ghi thêm vào bảng tính.
- Bản thử nghiệm: dùng trên web bằng tiếng Việt; tạo bảng bàn giao, thêm đầu việc, gán cho thành viên, đặt hạn và cập nhật trạng thái.
- Điều kiện: truy cập Internet; tài khoản được mời vào đợt thử nghiệm và đúng nhóm làm việc.
- Chưa hỗ trợ: làm việc ngoại tuyến, tích hợp hệ thống bán hàng, gửi nhắc việc qua SMS.
- Cách tiếp cận: người quan tâm gửi đăng ký, đội phụ trách xét phù hợp rồi gửi lời mời. Gửi biểu mẫu chưa đồng nghĩa có tài khoản sử dụng ngay.
- Bằng chứng sẵn có: có thể trình diễn luồng bàn giao trên bản thử nghiệm. Chưa có số liệu chứng minh tiết kiệm thời gian hoặc giảm tỷ lệ bỏ sót trong thực tế.

Các giới hạn này phải đi cùng lời hứa của sản phẩm. Không được dùng một bản mẫu có thêm chức năng để làm người xem tưởng rằng bản thử nghiệm đã cung cấp chức năng đó.

## 2. Chốt sự thật trước khi viết thông điệp

### 2.1. Lập bảng đối chiếu lời hứa và bằng chứng

Trước khi viết trang hay quay video, tập hợp thông tin tối thiểu từ các bên chịu trách nhiệm. Một bảng ngắn giúp tránh việc nhóm marketing, bán hàng và hỗ trợ mỗi nơi giữ một bản khác nhau.

| Nội dung cần chốt | Bằng chứng hoặc người xác nhận | Cách xử lý khi chưa rõ |
|---|---|---|
| Người dùng và vấn đề ưu tiên | Kết quả khám phá, phỏng vấn, phản hồi có ngữ cảnh | Ghi rõ giả thuyết, chưa mô tả như sự thật phổ quát |
| Tính năng thực sự được cung cấp | Bản phát hành, điều kiện bật tính năng, xác nhận của đội sản phẩm | Chưa đưa vào lời hứa công khai |
| Ai được truy cập và trên nền tảng nào | Quy tắc phân phối, nhóm người dùng, thiết bị và vùng hỗ trợ | Nêu điều kiện đã chốt; không suy từ bản nội bộ |
| Giá, thời hạn và điều kiện dùng thử | Phương án thương mại đã được người có thẩm quyền duyệt | Không tự điền “miễn phí”, giá hoặc ngày kết thúc |
| Đặc tính bảo mật, dữ liệu, tích hợp | Mô tả đã được đội phụ trách xác nhận | Tránh các từ tuyệt đối như “an toàn hoàn toàn” |
| Kênh và phạm vi hỗ trợ | Người trực, quy trình tiếp nhận, năng lực thực tế | Không tự hứa hỗ trợ liên tục hay thời gian phản hồi |
| Hiệu quả định lượng | Thiết kế đo, mẫu, thời gian và kết quả đủ tin cậy | Dùng mô tả cơ chế, không bịa phần trăm cải thiện |

“Đã có trong mã nguồn” chưa đủ để đưa lên trang ra mắt. Tính năng có thể chưa bật cho nhóm mục tiêu, cần gói trả phí khác hoặc chưa hoạt động trên nền tảng được giới thiệu.

### 2.2. Phân biệt ba loại phát biểu

1. **Sự thật về khả năng:** “Bạn có thể gán đầu việc cho một thành viên.” Có thể kiểm tra bằng thao tác trên bản phát hành.
2. **Lợi ích dự kiến:** “Việc gán người nhận giúp làm rõ trách nhiệm bàn giao.” Đây là lập luận giá trị, cần tiếp tục đối chiếu với trải nghiệm thực tế.
3. **Kết quả đã đo:** “Nhóm thử nghiệm giảm thời gian xử lý bao nhiêu.” Chỉ sử dụng khi có dữ liệu phù hợp và không bỏ mất điều kiện đo.

Với Ca Rõ, câu “Gán người nhận và theo dõi trạng thái từng việc bàn giao” phù hợp với dữ kiện. Câu “Không bao giờ bỏ sót việc” vừa tuyệt đối hóa kết quả vừa vượt quá khả năng sản phẩm.

Nếu có lời nhận xét của khách hàng, cần bảo đảm quyền sử dụng và giữ đúng ngữ cảnh. Không dùng logo, tên khách hàng hoặc dữ liệu riêng chỉ vì chúng đã xuất hiện trong buổi thử nghiệm nội bộ.

## 3. Viết định vị từ hoàn cảnh lựa chọn

### 3.1. Năm thành phần cốt lõi

Một định vị thực dụng thường bao gồm:

- **Nhóm ưu tiên:** ai gặp vấn đề đủ thường xuyên và đủ quan trọng để thay đổi cách làm?
- **Hoàn cảnh hoặc công việc cần hoàn thành:** lúc nào vấn đề xuất hiện, người dùng muốn đạt kết quả gì?
- **Lựa chọn thay thế:** họ đang dùng sản phẩm khác, bảng tính, tin nhắn, nhân sự thủ công hay chấp nhận chưa giải quyết?
- **Giá trị khác biệt:** cơ chế nào của sản phẩm tạo ra lợi ích liên quan đến vấn đề đó?
- **Lý do tin và giới hạn:** bằng chứng nào đang có, và sản phẩm chưa phù hợp với trường hợp nào?

Lựa chọn thay thế rất quan trọng. Người dùng không nhất thiết đang chọn giữa hai phần mềm cùng danh mục. Họ có thể đang chọn giữa việc tiếp tục nhắn trong nhóm chat và dành công sức chuyển cả nhóm sang một quy trình mới.

Mẫu làm việc nội bộ:

```text
Đối với [nhóm ưu tiên] khi [hoàn cảnh],
[sản phẩm] là [khung tham chiếu dễ hiểu]
giúp [kết quả mong muốn] bằng [cơ chế khác biệt].
So với [cách thay thế hiện tại], điểm đáng chọn là [khác biệt liên quan].
Bằng chứng hiện có: [điều có thể xác nhận].
Phạm vi chưa đáp ứng: [giới hạn quan trọng].
```

Không cần ép toàn bộ mẫu này thành một câu dài để công bố. Bản nội bộ giữ đủ logic; câu chữ công khai được rút gọn theo điểm chạm.

### 3.2. Bản định vị mẫu cho Ca Rõ

> Dành cho quản lý nhóm vận hành nhỏ cần bàn giao giữa các ca, Ca Rõ là công cụ bàn giao công việc trên web, gom đầu việc, người nhận, thời hạn và trạng thái vào một bảng chung. So với việc tìm lại tin nhắn để xác định ai xử lý việc gì, sản phẩm giúp nhóm nhìn trực tiếp trách nhiệm của từng đầu việc. Bản thử nghiệm cho phép trình diễn trọn luồng này, nhưng chưa có bằng chứng định lượng về hiệu quả vận hành; chưa hỗ trợ ngoại tuyến hoặc tích hợp hệ thống bán hàng.

Bản này chọn một hoàn cảnh cụ thể thay vì mô tả sản phẩm là “nền tảng tối ưu vận hành cho mọi doanh nghiệp”. Phạm vi hẹp giúp quyết định demo cần có gì, trang cần nói gì và ai chưa nên được mời dùng thử.

### 3.3. Từ tính năng đến thông điệp có căn cứ

| Tính năng | Cơ chế tạo giá trị | Lợi ích muốn kiểm chứng | Bằng chứng phù hợp |
|---|---|---|---|
| Gán đầu việc cho thành viên | Hiển thị người chịu trách nhiệm ở từng việc | Người nhận biết việc mình cần xử lý | Demo gán việc và xem người nhận |
| Đặt thời hạn | Đưa hạn xử lý vào cùng đầu việc | Nhóm nhận ra việc sắp cần xử lý | Ảnh hoặc demo từ bản thực tế |
| Cập nhật trạng thái | Người sau nhìn thấy tiến độ trên cùng bảng | Bớt phải hỏi lại tình hình | Demo đổi trạng thái; nghiên cứu sử dụng để kiểm chứng lợi ích |

Hãy chọn một thông điệp chính và vài thông điệp hỗ trợ. Nếu cần đưa mọi tính năng lên phần đầu trang để người đọc hiểu giá trị, định vị có thể còn quá rộng hoặc chưa xác định được việc quan trọng nhất.

### 3.4. Kiểm tra sự dễ hiểu trước khi đầu tư sản xuất

Cho một số người đúng nhóm mục tiêu đọc bản nháp rồi cất bản nháp đi. Hỏi:

- Bạn nghĩ công cụ này dành cho ai?
- Bạn sẽ dùng nó trong tình huống nào?
- Nó khác cách bạn đang làm ở điểm nào?
- Sau khi bấm nút đăng ký, bạn nghĩ điều gì sẽ xảy ra?
- Bạn thấy điều gì chưa rõ hoặc khó tin?

Đừng giải thích hộ ngay khi họ hiểu sai. Cách họ diễn giải là dữ liệu để sửa thông điệp. Bài kiểm tra này giúp phát hiện sự mơ hồ, nhưng không tự chứng minh nhu cầu thị trường hay ý định mua.

## 4. Biến định vị thành trang giới thiệu

### 4.1. Mỗi trang cần một hành động chính

Chọn hành động theo mức sẵn sàng của sản phẩm và cách phân phối thực tế:

| Trạng thái cung cấp | Hành động chính có thể phù hợp | Điều phải nói rõ |
|---|---|---|
| Chưa mở sản phẩm | Đăng ký nhận tin hoặc vào danh sách quan tâm | Chưa có quyền sử dụng ngay |
| Thử nghiệm có chọn lọc | Gửi đăng ký tham gia thử nghiệm | Có bước xét phù hợp và gửi lời mời |
| Tự phục vụ đã sẵn sàng | Tạo tài khoản hoặc bắt đầu dùng thử | Điều kiện, chi phí và bước tiếp theo |
| Cần tư vấn triển khai | Yêu cầu buổi trao đổi hoặc demo | Đơn vị nào tiếp nhận và quy trình sau khi gửi |

Không đặt “Dùng ngay” nếu sau đó người dùng chỉ được đưa vào danh sách chờ. Tỷ lệ bấm nút cao trong trường hợp này có thể là dấu hiệu hiểu nhầm, không phải thành công của trang.

### 4.2. Cấu trúc trang đề xuất

1. **Phần mở đầu:** người dùng nào, giá trị nào và hành động tiếp theo.
2. **Hoàn cảnh có vấn đề:** mô tả ngắn tình huống quen thuộc, không cường điệu nỗi sợ.
3. **Cách sản phẩm giải quyết:** một luồng sử dụng và vài cơ chế quan trọng.
4. **Bằng chứng:** ảnh, demo hoặc kết quả đã xác nhận, kèm ngữ cảnh.
5. **Điều kiện và giới hạn:** ai phù hợp, nền tảng, quyền truy cập, giới hạn ảnh hưởng đến lựa chọn.
6. **Câu hỏi thường gặp:** trả lời các băn khoăn trước khi đăng ký.
7. **Hành động tiếp theo:** nhắc lại cùng lời kêu gọi, không bất ngờ đổi mục tiêu.
8. **Liên kết cần thiết:** tài liệu, thông tin dữ liệu và đường liên hệ đã được xác nhận.

Trên điện thoại, người dùng vẫn phải đọc được thông điệp chính và tìm thấy nút hành động. Ảnh chụp giao diện quá nhỏ hoặc video bắt buộc bật tiếng làm mất giá trị của bằng chứng.

### 4.3. Phần mở đầu mẫu

**Tiêu đề:** Bàn giao ca rõ việc, rõ người nhận.

**Mô tả:** Ca Rõ gom đầu việc, người nhận, thời hạn và trạng thái vào một bảng chung cho nhóm vận hành nhỏ. Bản thử nghiệm trên web đang nhận đăng ký tham gia.

**Nút chính:** Đăng ký tham gia thử nghiệm.

**Dòng giải thích cạnh nút:** Đội phụ trách sẽ xem xét mức phù hợp rồi gửi lời mời. Gửi đăng ký chưa tạo tài khoản sử dụng.

**Hành động phụ:** Xem demo luồng bàn giao.

**Giới hạn cần dễ tìm:** Cần kết nối Internet. Bản thử nghiệm chưa có chế độ ngoại tuyến, tích hợp hệ thống bán hàng hoặc nhắc việc qua SMS.

Đoạn mở đầu này không hứa thời gian phản hồi, giá hay hiệu quả tiết kiệm vì tình huống chưa có các dữ kiện đó. Trước khi công bố trang thật, các điều kiện thương mại và thông tin sử dụng dữ liệu cần được xác nhận rồi đưa vào vị trí phù hợp.

### 4.4. Biểu mẫu và trạng thái sau khi gửi

Chỉ thu thập dữ liệu cần cho bước tiếp theo. Với một đợt thử nghiệm có chọn lọc, nhóm cần biết vì sao mỗi trường là cần thiết. Không thêm nhiều câu hỏi chỉ vì dữ liệu có thể hữu ích về sau.

Một biểu mẫu cần có:

- Nhãn trường và hướng dẫn ngắn, không chỉ dựa vào chữ gợi ý sẽ biến mất khi nhập.
- Cách giải thích lỗi ở đúng trường, giữ lại nội dung hợp lệ khi gửi thất bại.
- Trạng thái đang gửi để hạn chế thao tác lặp.
- Thông báo thành công chỉ xuất hiện khi hệ thống đã nhận đăng ký, không chỉ khi nút được bấm.
- Nội dung xác nhận đúng bước tiếp theo và không ngầm hứa đã được chọn.
- Thông tin về mục đích dùng dữ liệu, bên tiếp nhận và lựa chọn liên hệ phù hợp với quy trình thực tế.

Nếu có lựa chọn nhận nội dung tiếp thị, đừng đánh đồng lựa chọn đó với việc gửi yêu cầu tham gia. Cách triển khai thông báo và đồng ý cần được người phụ trách dữ liệu hoặc pháp lý xem xét theo bối cảnh áp dụng.

### 4.5. Các chi tiết dễ làm giảm độ tin cậy

- Ảnh chụp dùng thuật ngữ cũ, khác với tên nút trong sản phẩm.
- Dùng dữ liệu thật chưa được phép trong hình hoặc video.
- Đặt giới hạn quan trọng trong chữ nhỏ, xa nút đăng ký.
- Ảnh mô phỏng được trình bày như giao diện đã phát hành.
- Trang nói “mọi thiết bị”, trong khi chưa kiểm tra thiết bị của nhóm mục tiêu.
- Biểu mẫu gửi thành công nhưng không có người tiếp nhận phía sau.

Ngoài nội dung, cần kiểm tra liên kết, tải trang trên kết nối thường dùng, khả năng thao tác bằng bàn phím, độ tương phản, mô tả ảnh có ý nghĩa và phụ đề video. Không tuyên bố đạt một chuẩn tiếp cận hoặc hiệu năng chỉ vì đã kiểm tra vài mục.

## 5. Xây demo quanh một kết quả sử dụng

### 5.1. Chọn một câu chuyện đủ nhỏ

Demo tốt cho người xem thấy mình trong tình huống, hiểu hành động chính và nhận ra kết quả. Không cần giới thiệu toàn bộ menu.

Với Ca Rõ, câu chuyện là: **người cuối ca giao một việc còn dang dở, người ca sau thấy mình nhận việc và cập nhật khi xử lý xong**. Câu chuyện này nối trực tiếp với định vị; màn hình quản trị ít liên quan có thể để phần hỏi đáp.

Đầu vào của kịch bản cần ghi rõ:

- Ai là người xem và họ đã biết gì?
- Một điều người xem nên nhớ sau demo là gì?
- Bản trình diễn là bản phát hành nào, các quyền và tính năng nào đang bật?
- Dữ liệu, tài khoản và trạng thái ban đầu cần chuẩn bị là gì?
- Kết thúc demo, người xem có thể làm bước tiếp theo nào?

### 5.2. Kịch bản demo ngắn mẫu

| Đoạn | Điều người trình bày nói hoặc làm | Điều cần chứng minh |
|---|---|---|
| Mở tình huống | “Một việc chưa xong vào cuối ca thường trôi trong nhóm chat. Ca sau cần biết ai nhận và khi nào xử lý.” | Đúng vấn đề, đúng hoàn cảnh |
| Tạo đầu việc | Mở bảng mẫu, thêm “Kiểm tra lại vật tư khu tiếp khách” | Đầu việc được ghi ở nơi dùng chung |
| Làm rõ trách nhiệm | Gán thành viên mẫu và đặt hạn phù hợp | Người nhận và hạn xuất hiện ngay trên việc |
| Nhìn từ ca sau | Chuyển sang phiên tài khoản mẫu của người nhận, mở cùng bảng | Người nhận có thể thấy đầu việc được giao |
| Khép vòng | Cập nhật trạng thái, quay lại bảng để thấy thay đổi | Hai bên có chung thông tin tiến độ |
| Nêu giới hạn | Nói rõ cần Internet và chưa có nhắc việc qua SMS | Kỳ vọng không vượt quá bản thử nghiệm |
| Kết thúc | Chỉ cách gửi đăng ký và giải thích bước xét phù hợp | Hành động tiếp theo khớp với trang giới thiệu |

Chỉ trình diễn việc chuyển tài khoản nếu môi trường và quyền đã được kiểm tra. Không dựng một màn hình giả để che việc chức năng thật chưa hoạt động.

Người trình bày nên giải thích **vì sao thao tác có ý nghĩa**. “Gán tên này để ca sau biết ai nhận” hữu ích hơn việc liên tục đọc “bấm nút này, bấm nút kia”. Đồng thời phải cho người xem đủ thời gian nhìn thấy kết quả trên màn hình.

### 5.3. Chuẩn bị môi trường và phương án dự phòng

Trước buổi trình diễn:

- Dùng dữ liệu giả lập được gắn nhãn; tên, địa chỉ, tài khoản và đầu việc không tiết lộ thông tin riêng.
- Kiểm tra tài khoản, quyền, kết nối và trạng thái dữ liệu đầu buổi.
- Tắt thông báo cá nhân và tránh hiển thị khóa truy cập hoặc thông tin nội bộ.
- Chuẩn bị cách đặt lại dữ liệu để lần trình diễn sau bắt đầu giống nhau.
- Tập với đúng đường đi, không chỉ kiểm tra từng màn hình riêng lẻ.
- Chuẩn bị ảnh hoặc bản ghi của cùng phiên bản làm phương án dự phòng.

Khi dùng bản ghi dự phòng, nói rõ đó là bản ghi, không giả vờ thao tác trực tiếp. Nếu cần trình bày một ý tưởng tương lai, tách khỏi demo sản phẩm đang có và gắn nhãn “ý tưởng” hoặc “chưa phát hành”. Không để người xem suy rằng phần đó sẽ được cung cấp vào một ngày chưa cam kết.

### 5.4. Chọn hình thức phù hợp

- **Demo trực tiếp:** phù hợp khi người xem cần hỏi sâu theo quy trình của họ; cần người dẫn và phương án xử lý sự cố.
- **Video ngắn:** phù hợp để nhúng vào trang hoặc gửi trước buổi trao đổi; cần phụ đề, lời giải thích dễ theo dõi và thông tin phiên bản.
- **Demo tương tác:** cho người xem tự khám phá trong phạm vi mẫu; phải cho biết điều gì là mô phỏng và điều gì là sản phẩm thật.

Với video, đừng chỉ dựa vào chuyển động con trỏ để truyền đạt ý nghĩa. Có phụ đề và nội dung chữ giúp người không nghe âm thanh vẫn theo dõi được luồng. Tránh quay video dài trong khi giao diện còn thay đổi liên tục; ảnh và hướng dẫn ngắn có thể dễ bảo trì hơn.

## 6. Chuẩn bị tài liệu hỗ trợ theo công việc người dùng

### 6.1. Bộ tài liệu tối thiểu phụ thuộc rủi ro

Không phải đợt ra mắt nào cũng cần một trung tâm trợ giúp lớn. Tuy vậy, người dùng cần hoàn thành được việc cốt lõi và biết tìm trợ giúp khi bị chặn.

| Loại tài liệu | Khi người dùng cần | Nội dung chính |
|---|---|---|
| Bắt đầu nhanh | Lần đầu truy cập | Điều kiện, vài bước để có kết quả đầu tiên, dấu hiệu thành công |
| Hướng dẫn theo nhiệm vụ | Đã biết mục tiêu, chưa biết cách làm | Các bước cho một việc cụ thể và tình huống biên quan trọng |
| Tra cứu | Cần hiểu một khái niệm hoặc giới hạn | Thuật ngữ, trạng thái, quyền và điều kiện đã xác nhận |
| Xử lý sự cố | Thao tác không cho kết quả mong đợi | Triệu chứng, kiểm tra an toàn, bước tiếp theo và nơi liên hệ |
| Ghi chú phát hành | Muốn biết điều gì mới hoặc thay đổi | Khả năng mới, thay đổi ảnh hưởng thao tác, giới hạn còn lại |
| Hướng dẫn nội bộ cho hỗ trợ | Cần trả lời hoặc chuyển xử lý | Câu trả lời đã duyệt, thông tin được phép xin, người tiếp nhận |

Ưu tiên tài liệu cho điểm dễ mắc kẹt, không chỉ cho tính năng có nhiều màn hình. Nếu bản thử nghiệm chỉ mở theo lời mời, câu hỏi “Tại sao tôi chưa vào được?” có thể quan trọng hơn một bài mô tả toàn bộ cài đặt.

### 6.2. Cấu trúc một bài hướng dẫn theo nhiệm vụ

```text
Tiêu đề: [Việc người dùng muốn làm]
Áp dụng cho: [Phiên bản / nền tảng / nhóm truy cập]
Trước khi bắt đầu: [Tài khoản, quyền, dữ liệu cần có]
Các bước: [Mỗi bước có hành động và kết quả quan sát được]
Thành công khi: [Dấu hiệu hoàn thành]
Nếu không được: [Kiểm tra an toàn và đường xử lý tiếp]
Giới hạn liên quan: [Điều người dùng cần biết trước khi phụ thuộc]
Thông tin duy trì: [Người phụ trách và mốc kiểm tra nội bộ]
```

Đặt tên bài theo công việc như “Tạo bảng bàn giao đầu tiên”, thay vì chỉ đặt “Màn hình chính”. Viết theo tên điều khiển thực tế, tránh các từ phụ thuộc vị trí như “nút bên phải” nếu bố cục có thể thay đổi.

### 6.3. Ví dụ hướng dẫn bắt đầu nhanh

**Tạo bảng bàn giao đầu tiên trong Ca Rõ**

**Trước khi bắt đầu:** bạn đã nhận quyền tham gia thử nghiệm, đăng nhập được vào nhóm làm việc và có kết nối Internet. Để gán việc, thành viên nhận việc cần có trong nhóm theo quy trình mời của bản thử nghiệm. Tên điều khiển trong tài liệu thật phải được đối chiếu với bản phát hành.

1. Mở nhóm làm việc mà bạn được mời tham gia.
2. Dùng chức năng tạo bảng, đặt tên gắn với ca hoặc ngày bàn giao. Kiểm tra tên bảng xuất hiện sau khi lưu.
3. Thêm một đầu việc cụ thể, chẳng hạn “Kiểm tra lại vật tư khu tiếp khách”. Viết đủ thông tin để người ca sau hiểu việc cần làm.
4. Chọn thành viên nhận việc và đặt hạn. Kiểm tra người nhận và hạn đã được lưu trên đầu việc.
5. Khi công việc được xử lý, cập nhật trạng thái tương ứng. Mở lại bảng để kiểm tra trạng thái đã thay đổi.

**Thành công khi:** bảng có ít nhất một đầu việc được lưu với người nhận, thời hạn và trạng thái nhìn thấy được. Trong buổi hướng dẫn có hai tài khoản mẫu, người nhận cũng mở được bảng và thấy thông tin đó.

**Lưu ý:** tài liệu không hứa gửi SMS hay sử dụng ngoại tuyến. Nếu cần xác nhận người nhận đã hiểu việc, nhóm vẫn phải thống nhất cách giao tiếp phù hợp; nhìn thấy một tên được gán chưa chứng minh người đó đã đọc.

### 6.4. Ví dụ xử lý sự cố

**Không mở được bảng bàn giao**

- Kiểm tra bạn đang dùng tài khoản đã được mời và mở đúng nhóm làm việc.
- Kiểm tra kết nối Internet. Nếu có nội dung chưa lưu, giữ lại bằng cách an toàn trước khi tải lại trang; đừng đóng trang ngay rồi làm mất dữ liệu đang nhập.
- Nhờ người phụ trách nhóm xác nhận quyền truy cập bằng quy trình được hỗ trợ. Không xin mượn tài khoản người khác để vượt qua quyền truy cập.
- Nếu vẫn gặp lỗi, dùng kênh hỗ trợ được công bố. Gửi thời điểm xảy ra, thao tác đang thực hiện, nội dung lỗi và phiên bản trình duyệt nếu biết.
- Chỉ gửi ảnh đã che thông tin riêng. Không gửi mật khẩu, mã xác thực hoặc toàn bộ dữ liệu vận hành khi chưa cần thiết.

Bài xử lý sự cố cần nói khi nào phải dừng thử và chuyển hỗ trợ. Các bước như xóa toàn bộ dữ liệu trình duyệt, cài lại hoặc thay đổi quyền rộng hơn có thể làm mất thông tin hay tạo rủi ro; không đưa thành lời khuyên mặc định.

### 6.5. Chuẩn bị người tiếp nhận hỗ trợ

Tài liệu công khai chỉ là một phần. Đội tiếp nhận cần biết:

- Ai thuộc nhóm được mở thử nghiệm và cách kiểm tra điều kiện đó.
- Giới hạn nào là chủ ý của phiên bản, trường hợp nào có thể là lỗi.
- Khi nào trả lời bằng hướng dẫn, khi nào chuyển cho đội sản phẩm hoặc kỹ thuật.
- Những dữ liệu tối thiểu cần xin để điều tra; những dữ liệu không được yêu cầu.
- Cách ghi nhận phản hồi theo vấn đề, mức ảnh hưởng và hoàn cảnh, thay vì chỉ đếm số yêu cầu tính năng.

Nếu người dùng hỏi về khả năng chưa phát hành, câu trả lời cần đúng trạng thái. “Bản thử nghiệm hiện chưa có tính năng này” khác với “sắp có”. Không biến yêu cầu của một khách hàng thành cam kết lộ trình.

## 7. Giữ bốn tài sản nhất quán khi bàn giao

### 7.1. Phân vai theo trách nhiệm thực tế

Tên chức danh có thể khác nhau giữa các đội. Điều quan trọng là mỗi việc có người chịu trách nhiệm và một người có thẩm quyền chốt.

| Hạng mục | Người soạn hoặc thực hiện | Bên cần xác nhận | Điều kiện hoàn thành |
|---|---|---|---|
| Định vị và thông điệp | Quản lý sản phẩm phối hợp marketing | Người hiểu nghiên cứu và người chốt phạm vi sản phẩm | Mỗi lời hứa có căn cứ và đúng nhóm ưu tiên |
| Trang giới thiệu | Nội dung, thiết kế, phát triển web | Sản phẩm; bên phụ trách thương mại và dữ liệu khi liên quan | Nội dung đúng, biểu mẫu hoạt động, có người nhận |
| Demo | Sản phẩm hoặc người giới thiệu | Người xác nhận bản phát hành | Luồng chính chạy được, giới hạn được nói rõ |
| Tài liệu hỗ trợ | Sản phẩm phối hợp hỗ trợ | Người vận hành hỗ trợ và chủ tính năng | Người mới làm được việc và có đường xử lý khi bị chặn |
| Cập nhật sau ra mắt | Chủ từng tài sản | Điều phối phát hành | Thay đổi sản phẩm được phản ánh ở các điểm liên quan |

Với đội nhỏ, một người có thể đảm nhiệm nhiều vai. Vẫn cần tách câu hỏi “ai viết?” và “ai xác nhận đúng?”. Người viết một câu không tự có đủ căn cứ để xác nhận mọi cam kết trong câu đó.

### 7.2. Quản lý phiên bản và thay đổi

Gắn bộ tài sản với một mốc phát hành hoặc nhóm thử nghiệm cụ thể. Bản ghi nội bộ nên cho biết vị trí bản chính, chủ sở hữu, mốc cập nhật và tình trạng duyệt.

Ví dụ biểu mẫu, chỉ để minh họa cách tổ chức:

```text
Bộ tài sản: Ca Rõ / Thử nghiệm 01
Phạm vi: Web, tiếng Việt, người dùng được mời
Bản chính: Đường dẫn nội bộ của từng tài sản
Chủ sở hữu: Một người cụ thể cho mỗi tài sản
Xác nhận: Nội dung sản phẩm / thương mại / dữ liệu / hỗ trợ theo phạm vi
Điều kiện mở: Trang và luồng đăng ký hoạt động; demo và tài liệu khớp bản mở
Điều kiện cần sửa: Quyền truy cập, tên thao tác, giới hạn hoặc quy trình hỗ trợ đổi
```

Không đặt nhiều bản “final” ở các nơi rồi gửi cho từng nhóm. Nếu phải xuất bản nhiều định dạng, vẫn cần biết bản nào là nguồn chính và ai cập nhật các bản dẫn xuất.

Một thay đổi nhỏ cũng có thể lan qua nhiều nơi. Nếu đổi từ mở tự phục vụ sang chỉ nhận lời mời, cần sửa nút trên trang, thông báo sau gửi, lời kết demo, bài bắt đầu nhanh và câu trả lời của hỗ trợ. Chỉ sửa trang chính sẽ để lại những kỳ vọng sai ở phần còn lại.

### 7.3. Kiểm tra sẵn sàng theo hành trình

Đi một vòng như người dùng mới, không chỉ duyệt từng tài sản riêng:

1. Tìm thấy trang và diễn giải được sản phẩm dành cho ai.
2. Hiểu điều kiện, bấm hành động chính và gửi biểu mẫu.
3. Nhìn thấy thông báo đúng với việc hệ thống đã ghi nhận.
4. Đăng ký được chuyển đến đúng nơi tiếp nhận.
5. Xem demo và hiểu việc gì sẽ tự làm được khi có quyền truy cập.
6. Nhận quyền theo đúng quy trình rồi hoàn thành hướng dẫn bắt đầu.
7. Tìm được giới hạn và nơi hỗ trợ khi gặp trở ngại.

Một lời hứa sai về phạm vi, biểu mẫu không chuyển yêu cầu, dữ liệu riêng bị lộ hoặc hướng dẫn dẫn đến mất dữ liệu là vấn đề cần xử lý trước khi công bố phần liên quan. Lỗi câu chữ nhỏ có thể xử lý sau nếu không đổi nghĩa và có người nhận việc. Quyết định hoãn hay thu hẹp công bố phải gắn với mức ảnh hưởng, không chỉ với số lỗi đếm được.

## 8. Đo để biết chỗ nào cần điều chỉnh

### 8.1. Đo cả sự hiểu đúng lẫn hành động

| Điểm chạm | Tín hiệu có thể theo dõi | Câu hỏi cần điều tra |
|---|---|---|
| Định vị | Người đúng nhóm giải thích lại vấn đề, lợi ích và điều kiện | Họ có hiểu đúng hay chỉ thấy câu chữ hấp dẫn? |
| Trang giới thiệu | Lượt truy cập hợp lệ, nhấp hành động, đăng ký đã được hệ thống nhận | Khách chưa phù hợp, chưa tin hay biểu mẫu bị lỗi? |
| Demo | Câu hỏi sau xem, điểm khó hiểu, bước tiếp theo của đúng nhóm | Họ hiểu cơ chế giá trị hay chỉ nhớ giao diện? |
| Bắt đầu sử dụng | Người đủ điều kiện hoàn thành công việc cốt lõi | Tài liệu thiếu bước, quyền chưa đúng hay sản phẩm khó dùng? |
| Hỗ trợ | Chủ đề yêu cầu, mức ảnh hưởng, giải quyết được hay phải liên hệ lại | Vấn đề nằm ở kỳ vọng, hướng dẫn hay khả năng sản phẩm? |

Định nghĩa sự kiện trước khi đo. Ví dụ, `pilot_request_received` nên là đăng ký hợp lệ đã được hệ thống tiếp nhận; `pilot_cta_clicked` chỉ là nhấp nút. Hai sự kiện không thay thế cho nhau. Không gửi nội dung tự do, dữ liệu bàn giao hay thông tin riêng không cần thiết vào công cụ đo.

### 8.2. Giữ đúng mẫu số

Ví dụ một chỉ số cho trang:

```text
Tỷ lệ gửi đăng ký =
Số người truy cập duy nhất có ít nhất một đăng ký hợp lệ được nhận
/ Số người truy cập duy nhất hợp lệ trong cùng phạm vi và thời gian
```

Cần thống nhất cách loại lượt nội bộ, tự động và gửi trùng; quy tắc nhận diện người truy cập cũng có giới hạn. Không lấy số biểu mẫu gửi lặp chia cho số người rồi diễn giải như tỷ lệ chuyển đổi của từng người.

Với bản thử nghiệm theo lời mời, cần tách các bước:

```text
Truy cập → Đăng ký được nhận → Được mời → Có quyền truy cập
         → Hoàn thành công việc cốt lõi
```

Người chưa được mời chưa có cơ hội dùng sản phẩm. Khi đánh giá mức kích hoạt sau khi được cấp quyền, không gộp họ vào mẫu số như thể đã có cơ hội đó. Có thể định nghĩa một mốc kích hoạt học tập là “tạo bảng, gán ít nhất một đầu việc và cập nhật trạng thái trong bảy ngày từ khi được cấp quyền”, nhưng đó là giả thuyết đo cần kiểm chứng, không tự động là bằng chứng đã nhận giá trị.

### 8.3. Đọc số liệu cùng ngữ cảnh

- Nhiều người nhấp nhưng ít gửi: kiểm tra biểu mẫu và mức rõ ràng của bước tiếp theo trước khi kết luận thiếu nhu cầu.
- Nhiều đăng ký nhưng ít người phù hợp: xem lại định vị và nguồn đưa khách đến, không chỉ tối ưu thêm số đăng ký.
- Xem demo nhiều nhưng hỏi liên tục về tính năng chưa có: có thể demo hoặc trang tạo kỳ vọng sai.
- Hoàn thành hướng dẫn thấp: quan sát người mới thao tác; vấn đề có thể do quyền hoặc sản phẩm, không chỉ do cách viết.
- Yêu cầu hỗ trợ giảm: kiểm tra người dùng còn sử dụng và có tìm thấy kênh hỗ trợ không; im lặng không nhất thiết là đã tự giải quyết được.

Không khẳng định một lần đổi tiêu đề tạo ra tăng trưởng chỉ từ số liệu trước và sau. Nguồn truy cập, nhóm được mời và thời điểm đều có thể thay đổi. Với mẫu nhỏ, kết hợp quan sát, phỏng vấn ngắn và phản hồi có ngữ cảnh để quyết định bước sửa tiếp theo.

## 9. Sản phẩm mẫu: bộ bàn giao ra mắt Ca Rõ

### Đầu vào và hành trình đầu-cuối

Đội Ca Rõ chuẩn bị **Thử nghiệm 01** cho quản lý nhóm vận hành nhỏ. Dùng đúng phạm vi ở mục 1: web tiếng Việt, cần Internet, chỉ tài khoản được mời và đúng nhóm mới truy cập được. Chưa có bằng chứng về mức giảm bỏ sót, chưa chốt giá và thời gian phản hồi. Mục tiêu của bộ tài sản là giúp người phù hợp hiểu luồng bàn giao và gửi đăng ký với kỳ vọng đúng, không phải tối đa hóa lượt nhấp bằng mọi giá.

Dữ liệu demo hoàn toàn giả lập: nhóm **Ca Mẫu**, người giao **Mai Mẫu**, người nhận **Sơn Mẫu**, việc **Kiểm tra lại vật tư khu tiếp khách**, hạn xử lý trong ca kế tiếp. Hai tài khoản mẫu đã được mời và có quyền trong cùng nhóm. Người trình bày chọn hạn tương lai khi đặt lại dữ liệu, kiểm tra đúng tên trạng thái trong bản phát hành trước khi quay; không tự dựng thêm trạng thái hay thông báo chưa có.

Hành trình cần kiểm chứng: quản lý đọc trang → xem luồng giao và nhận việc → gửi đăng ký được hệ thống tiếp nhận → chờ xét phù hợp → nếu được cấp quyền thì dùng hướng dẫn tạo bảng đầu tiên → tìm được cách xử lý khi sai tài khoản hoặc thiếu quyền. Nhánh không được cấp quyền dừng ở thông tin đăng ký, không bị đưa vào bài hướng dẫn như thể đã dùng được sản phẩm.

### Đầu ra: bộ bản nháp nội dung và tiêu chí nghiệm thu

Đây là bộ bàn giao để đội duyệt và triển khai, không phải tuyên bố đã xuất bản trang hay chạy thử thành công. Các phần dưới là nội dung đã điền, không phải danh sách việc còn để trống.

| Tài sản | Nội dung bàn giao của Thử nghiệm 01 |
|---|---|
| Định vị nội bộ | Dành cho quản lý nhóm vận hành nhỏ bàn giao giữa các ca, Ca Rõ gom đầu việc, người nhận, hạn và trạng thái vào một bảng web dùng chung. Khác với tìm lại tin nhắn và đối chiếu bảng tính, nhóm có thể nhìn trách nhiệm ở từng việc. Bằng chứng hiện có là demo luồng thật; lợi ích vận hành vẫn cần kiểm chứng. Không định vị cho nhu cầu ngoại tuyến, tích hợp bán hàng hoặc nhắc SMS. |
| Phần đầu trang | **Tiêu đề:** Bàn giao ca rõ việc, rõ người nhận. **Mô tả:** Gom đầu việc, người nhận, thời hạn và trạng thái vào một bảng chung cho nhóm vận hành nhỏ. Bản thử nghiệm web tiếng Việt đang nhận đăng ký. **Nút chính:** Đăng ký tham gia thử nghiệm. **Dòng cạnh nút:** Đội phụ trách xem xét mức phù hợp rồi gửi lời mời; gửi đăng ký chưa tạo tài khoản sử dụng. **Hành động phụ:** Xem demo luồng bàn giao. |
| Điều kiện và xác nhận gửi | Hiển thị dễ tìm: cần Internet và lời mời; chưa hỗ trợ ngoại tuyến, tích hợp bán hàng hay SMS. Chỉ khi hệ thống đã nhận đăng ký mới hiện: **“Đã nhận đăng ký tham gia thử nghiệm. Đội phụ trách sẽ xem xét mức phù hợp trước khi gửi lời mời. Bạn chưa có quyền truy cập chỉ từ bước đăng ký này.”** Không thêm giá, ưu đãi hoặc hạn phản hồi chưa duyệt. |
| Demo | **Mở:** việc cuối ca trôi trong tin nhắn. **Thao tác:** Mai Mẫu tạo bảng và đầu việc, gán Sơn Mẫu, đặt hạn; mở phiên Sơn Mẫu để thấy cùng việc; cập nhật trạng thái rồi kiểm tra trên bảng. **Chốt:** người nhận, hạn và tiến độ nằm cùng một nơi; cần Internet, chưa có SMS. **Bước tiếp:** gửi đăng ký để xét tham gia, không hứa dùng ngay. Bản ghi dự phòng phải cùng phiên bản và được giới thiệu rõ là bản ghi. |
| Bắt đầu nhanh | **Điều kiện:** đã được mời, đăng nhập đúng tài khoản và nhóm, có Internet; thành viên nhận việc đã có trong nhóm. **Bước 1:** tạo bảng, kiểm tra tên đã lưu. **Bước 2:** thêm việc cần bàn giao. **Bước 3:** gán thành viên và hạn, kiểm tra lưu đúng. **Bước 4:** sau khi xử lý, cập nhật trạng thái và mở lại để kiểm tra. **Thành công:** bảng giữ được đầu việc với người nhận, hạn và trạng thái; không diễn giải việc gán tên là đã đọc. |
| Trợ giúp khi bị chặn | Với lỗi không mở được bảng: kiểm tra tài khoản được mời, đúng nhóm và kết nối. Nếu vẫn bị chặn, người phụ trách nhóm kiểm tra quyền theo quy trình được hỗ trợ. Khi cần chuyển hỗ trợ, gửi thao tác, thời điểm, nội dung lỗi và ảnh đã che dữ liệu riêng qua kênh đã được đội công bố; không gửi mật khẩu hoặc mã xác thực. |

Các điều kiện thương mại, thông tin xử lý dữ liệu và kênh tiếp nhận cụ thể vẫn phải được người chịu trách nhiệm xác nhận trước khi mở trang thu đăng ký. Không điền thông tin chưa xác nhận để làm bản nháp trông như đã sẵn sàng công bố.

**Bảng nghiệm thu Given–When–Then** dùng chung cho sản phẩm, marketing và hỗ trợ:

| Mã | Given — điều kiện đầu | When — hành động | Then — kết quả bắt buộc |
|---|---|---|---|
| CR-01 | Người chưa có lời mời ở trang giới thiệu | Đọc điều kiện và nút chính | Biết đây là đăng ký xét tham gia, không phải tạo tài khoản ngay; thấy các giới hạn ảnh hưởng lựa chọn. |
| CR-02 | Biểu mẫu hợp lệ, hệ thống và nơi tiếp nhận hoạt động | Người dùng gửi đăng ký | Chỉ hiện thông báo đã nhận sau khi hệ thống xác nhận tiếp nhận; yêu cầu đến nơi tiếp nhận được kiểm tra, không tự chuyển trạng thái thành đã cấp quyền. |
| CR-03 | Gửi biểu mẫu bị lỗi hoặc chưa biết kết quả | Người dùng chờ phản hồi | Không báo thành công giả; giữ nội dung hợp lệ, nêu tình trạng và bước xử lý đã được kiểm thử, không khuyến khích gửi liên tục. |
| CR-04 | Hai tài khoản mẫu cùng nhóm và đủ quyền | Chạy demo từ giao đến cập nhật việc | Người xem thấy đầu việc, người nhận, hạn và trạng thái trên bản thật; không thấy màn hình SMS mô phỏng như tính năng đã có. |
| CR-05 | Người đã được cấp quyền đọc hướng dẫn | Thực hiện các bước bắt đầu nhanh | Tạo được bảng có đầu việc đã lưu; nếu thiếu quyền, chuyển sang kiểm tra quyền thay vì mượn tài khoản hoặc xóa dữ liệu. |
| CR-06 | Bộ tài sản chuẩn bị công bố | Người chốt phát hành duyệt | Có chủ sở hữu, nơi nhận đăng ký, thông tin dữ liệu và điều kiện thương mại đã được xác nhận; điểm nào chưa rõ thì chưa mở phần liên quan. |

**Bàn giao và học sau ra mắt:** quản lý sản phẩm xác nhận phạm vi, marketing quản lý trang, người phụ trách hỗ trợ duyệt bài bắt đầu và nhận phản hồi, kỹ thuật kiểm chứng gửi biểu mẫu và quyền. Đo `pilot_request_received` tại lúc hệ thống nhận đăng ký hợp lệ; đo hoàn thành luồng cốt lõi riêng trong nhóm đã có quyền và đủ thời gian quan sát. Không dùng số đăng ký làm bằng chứng đã nhận giá trị. Khi phát hiện hiểu nhầm “dùng ngay”, sửa dòng cạnh nút, thông báo sau gửi, lời kết demo và tài liệu trước khi tăng lượng người xem.

### Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Một cơ chế giá trị xuyên suốt:** định vị nói rõ trách nhiệm bàn giao, demo chứng minh gán và cập nhật việc, tài liệu giúp lặp lại luồng đó. Không cần thêm màn hình không liên quan để làm sản phẩm có vẻ lớn hơn.
2. **Tách đăng ký khỏi quyền sử dụng:** nút và thông báo dùng cùng tên bước; nghiệm thu kiểm tra cả nơi nhận yêu cầu. Nhờ vậy, lượt nhấp và đăng ký không bị hiểu nhầm thành kích hoạt.
3. **Giới hạn nằm gần quyết định:** điều kiện Internet và lời mời xuất hiện trước khi người dùng phụ thuộc vào sản phẩm. Giá chưa chốt không bị biến thành “miễn phí”; thiếu thông tin cần thiết là lý do giữ bản nháp, không phải lý do đoán.
4. **Có đường lùi trung thực:** nếu demo mất kết nối, chuyển sang bản ghi cùng phiên bản và nói rõ, hoặc dừng phần thao tác nếu không có bản ghi phù hợp. Nếu người xem chưa được mời, hướng dẫn đăng ký và chờ xét thay vì yêu cầu thử đăng nhập nhiều lần. Cả hai nhánh đều giữ nguyên giới hạn, không biến trục trặc thành lời hứa tính năng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Bắt đầu bằng một danh sách tính năng | Người đọc không biết tính năng liên quan gì đến mình | Mở bằng nhóm người dùng, tình huống và kết quả mong muốn |
| Hứa “tự động hoàn toàn” khi luồng còn thao tác tay | Đăng ký tăng nhưng kỳ vọng sai | Nói đúng phần được hỗ trợ và phần người dùng vẫn thực hiện |
| Dùng lộ trình làm bằng chứng hiện có | Người xem hiểu nhầm khả năng và thời điểm cung cấp | Tách tương lai khỏi phạm vi hiện tại; không hứa ngày chưa duyệt |
| Quay demo trên môi trường nội bộ có thêm quyền | Người dùng thật không tái hiện được | Dùng điều kiện tương đương nhóm phát hành |
| Viết tài liệu ở cuối, khi đã công bố | Người dùng đầu tiên gặp ngõ cụt | Viết hướng dẫn trong lúc chốt luồng, thử bằng người chưa biết sản phẩm |
| Sao chép cùng một nội dung vào mọi tài sản | Trang quá dài, demo thiếu nhịp, trợ giúp khó tra | Giữ cùng sự thật nhưng biên tập theo nhiệm vụ của từng tài sản |
| Không có chủ sở hữu sau ra mắt | Nội dung nhanh lỗi thời | Giao chủ trang và chủ tài liệu; khi đổi quy trình cấp quyền, bắt buộc họ duyệt lại nút, lời kết demo và bài bắt đầu |
| Chỉ tối ưu lượt nhấp | Có thể thu hút người không phù hợp | Tách sự kiện nhấp, đăng ký được nhận và sử dụng sau cấp quyền; hỏi người đúng nhóm diễn giải bước sau khi nhấp |

## Bài thực hành

Các bài độc lập, tăng từ phân loại nội dung đến xử lý ngoại lệ, đọc số liệu và tổng hợp bộ tài sản. Không cần lấy kết quả bài trước làm dữ kiện cho bài sau. Số liệu ở bài 3 là giả định riêng để luyện tính, không phải kết quả thực tế của Ca Rõ.

### Bài 1. Đặt nội dung vào đúng tài sản

**Đầu vào:** dùng bối cảnh Ca Rõ ở mục 1, bạn nhận sáu mẩu nội dung rời: (a) nhóm ưu tiên và cách thay thế bằng chat; (b) nút đăng ký xét tham gia; (c) thao tác gán việc rồi cho người nhận xem; (d) điều kiện đã được mời và bước tạo bảng; (e) kiểm tra đúng tài khoản khi không mở được bảng; (f) lợi ích dự kiến và bằng chứng hiện có. Chỉ có bốn tài sản: định vị nội bộ, trang giới thiệu, demo, tài liệu hỗ trợ.

**Đầu ra:** lập bảng sáu dòng, chọn một nơi trình bày chính cho mỗi mẩu và giải thích mục đích. Chọn thêm hai thông tin cần được nhắc nhất quán ở nhiều tài sản, nhưng nêu cách đổi cách trình bày thay vì sao chép nguyên đoạn.

### Bài 2. Không báo thành công khi chưa biết kết quả

**Đầu vào:** trang Ca Rõ chỉ nhận đăng ký xét tham gia. Ba lần kiểm thử độc lập cho kết quả: (A) hệ thống xác nhận nhận yêu cầu hợp lệ; (B) hệ thống từ chối vì thiếu thông tin bắt buộc; (C) chờ quá lâu nhưng không biết yêu cầu đã được nhận hay chưa. Việc gửi lại sau trạng thái C chưa có cơ chế chống trùng được xác nhận.

**Đầu ra:** lập bảng A/B/C gồm trạng thái hiển thị, nội dung thông báo, cách giữ dữ liệu và hành động tiếp theo. Nêu điều kiện cần bổ sung trước khi cho gửi lại an toàn ở C và một tiêu chí nghiệm thu để không đếm sai đăng ký. Không tự giả định hệ thống đã cấp tài khoản.

### Bài 3. Chọn đúng mẫu số khi đọc hiệu quả ra mắt

**Đầu vào:** trong một kỳ quan sát giả định, đã loại lượt nội bộ, tự động và trùng: 300 người truy cập duy nhất hợp lệ, trong đó 90 người nhấp nút; trong 90 người có 45 người có đăng ký hợp lệ được nhận; trong 45 người có 30 người được mời; trong 30 người có 24 người đã có quyền và đều đã đủ bảy ngày quan sát. Trong 24 người đó, 12 người hoàn thành mốc tạo bảng, gán việc và cập nhật trạng thái trong bảy ngày từ lúc có quyền. Người chưa được mời chưa có quyền. Sau kỳ này đội đổi tiêu đề nhưng chưa có thêm dữ liệu.

**Đầu ra:** tính tỷ lệ nhấp trên truy cập, đăng ký được nhận trên truy cập, kích hoạt theo mốc trên nhóm có quyền đủ thời gian. Giải thích vì sao không dùng 12/45 để kết luận mức kích hoạt sau cấp quyền; đề xuất một bước kiểm tra định tính và nêu một kết luận nhân quả chưa được phép rút ra.

### Bài 4. Tổng hợp bộ bản nháp ra mắt

Tiếp tục dùng dữ kiện giả định của Ca Rõ ở đầu bài. Đội ra mắt đưa ra ba đề xuất:

1. Tiêu đề trang: “Tự động hóa hoàn toàn bàn giao ca, không bao giờ bỏ sót việc”.
2. Nút chính: “Dùng ngay miễn phí”, nhưng biểu mẫu chỉ nhận đăng ký để xét tham gia; dữ kiện chưa xác nhận giá.
3. Demo kết thúc bằng một màn hình nhắc việc SMS do nhà thiết kế vẽ, chưa có trong sản phẩm.

Bạn cần chuẩn bị một bộ bản nháp nhất quán cho bản thử nghiệm, không bổ sung tính năng hay giả định kết quả kinh doanh mới.

**Đầu ra cần bàn giao:**

- Viết một bản định vị nội bộ gồm nhóm ưu tiên, hoàn cảnh, cách thay thế, khác biệt, bằng chứng và giới hạn.
- Viết phần mở đầu trang gồm tiêu đề, mô tả, nút chính và thông báo sau khi gửi đăng ký.
- Lập kịch bản demo khoảng ba phút, từ tình huống đến kết quả; ghi dữ liệu mẫu và phương án khi môi trường lỗi.
- Viết khung hướng dẫn bắt đầu cùng một mục xử lý sự cố về quyền truy cập.
- Lập bảng những phát biểu cần sửa hoặc cần xác nhận, người có trách nhiệm xác nhận và tài sản bị ảnh hưởng.
- Chọn hai tín hiệu để kiểm tra sự hiểu đúng hoặc hành động; nêu cách tính hoặc cách quan sát và giới hạn diễn giải.

Đặt phần tự làm riêng trước khi đọc gợi ý bên dưới.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

**Bài 1. Phân bổ nội dung**

| Mẩu | Nơi trình bày chính | Vì sao |
|---|---|---|
| a | Định vị nội bộ | Nhóm ưu tiên và cách thay thế là cơ sở chọn thông điệp, không phải một bước thao tác. |
| b | Trang giới thiệu | Nút giúp người phù hợp thực hiện hành động tiếp theo ngay trên trang. |
| c | Demo | Cần nhìn luồng thật để kiểm tra cơ chế gán việc và khả năng người nhận thấy việc. |
| d | Tài liệu hỗ trợ, bài bắt đầu nhanh | Người mới cần điều kiện đầu vào và trình tự để tự lặp lại. |
| e | Tài liệu hỗ trợ, bài xử lý sự cố | Người bị chặn cần kiểm tra an toàn và đường chuyển xử lý, không cần nghe lại quảng bá. |
| f | Định vị nội bộ | Phân biệt lợi ích giả thuyết với bằng chứng giúp đội không biến mong muốn thành cam kết. |

Hai thông tin phải nhất quán là **điều kiện lời mời** và **chưa có SMS**. Trang nêu ngắn cạnh hành động và trong giới hạn; demo nói rõ khi chốt luồng; bài bắt đầu đưa lời mời thành điều kiện trước thao tác; bài trợ giúp phân biệt chưa có tính năng với lỗi. Cùng sự thật nhưng khác nhiệm vụ, nên không sao chép một đoạn dài vào mọi nơi.

**Bài 2. Phản hồi biểu mẫu**

| Ca | Trạng thái và thông báo gợi ý | Dữ liệu và bước tiếp theo |
|---|---|---|
| A | Thành công: “Đã nhận đăng ký. Đội phụ trách sẽ xem xét mức phù hợp trước khi gửi lời mời. Đăng ký chưa tạo quyền truy cập.” | Không yêu cầu gửi lại; không hiển thị lại thông tin riêng không cần thiết. Chỉ ghi sự kiện đăng ký được nhận sau xác nhận của hệ thống. |
| B | Lỗi nhập liệu: chỉ đúng trường thiếu và cách bổ sung, không báo đã nhận. | Giữ các trường hợp lệ, đưa người dùng đến lỗi, cho sửa và gửi lại sau kiểm tra. Không xóa toàn bộ biểu mẫu. |
| C | Chưa xác định: “Chưa xác nhận được kết quả gửi. Đừng gửi lại liên tục.” | Giữ nội dung trên phiên hiện tại, không báo thành công và không đếm đăng ký từ lần nhấp. Cần có cách kiểm tra yêu cầu đã tồn tại hoặc cơ chế gửi lại không tạo trùng trước khi mở hành động gửi lại; nếu chưa có thì chuyển qua kênh trợ giúp đã công bố. |

Tiêu chí nghiệm thu: cùng một đăng ký hợp lệ được hệ thống nhận chỉ tính một lần, kể cả người dùng nhấp lặp hoặc nhận phản hồi chậm. Vì C thiếu xác nhận, không được gộp nó vào thành công hoặc kết luận chắc chắn thất bại; đối chiếu nơi tiếp nhận trước khi quyết định gửi lại.

**Bài 3. Tính và diễn giải**

- Tỷ lệ nhấp = 90/300 = **30%**; đây là quan tâm đến bước tiếp, chưa phải đã gửi thành công.
- Tỷ lệ đăng ký được nhận = 45/300 = **15%**; dùng người duy nhất để không bị phóng đại bởi gửi lặp.
- Tỷ lệ hoàn thành mốc sau cấp quyền = 12/24 = **50%**, vì cả 24 đã có cơ hội sử dụng và đủ bảy ngày quan sát.
- 12/45 ≈ **26,7%** có thể mô tả phần người đăng ký đi đến mốc nếu đã định nghĩa cùng nhóm và kỳ, nhưng trộn cả quy trình tuyển chọn/cấp quyền, không phải chỉ số kích hoạt sau cấp quyền. Không được quy toàn bộ phần thiếu cho tài liệu hoặc sản phẩm.
- Quan sát một số người đã có quyền nhưng chưa hoàn thành luồng, hỏi họ bị chặn ở bước nào rồi đối chiếu quyền, hướng dẫn và thao tác thực tế. Chưa thể nói tiêu đề mới làm tăng chuyển đổi vì chưa có dữ liệu sau thay đổi, càng chưa có đối chứng; ngay cả tỷ lệ hoàn thành mốc cũng chưa tự chứng minh giá trị vận hành.

**Bài 4. Bộ bản nháp phù hợp**

1. **Định vị:** quản lý nhóm vận hành nhỏ bàn giao giữa các ca, đang dùng chat và bảng tính; Ca Rõ đưa đầu việc, người nhận, hạn và trạng thái lên một bảng web chung. Khác biệt là nhìn trách nhiệm ngay ở từng việc. Bằng chứng là demo luồng hiện có; chưa có số liệu hiệu quả, cần Internet và lời mời, chưa có ngoại tuyến, tích hợp bán hàng hay SMS. Chọn phạm vi này vì đúng dữ kiện, không hứa giải quyết mọi vấn đề vận hành.
2. **Phần mở đầu trang:** “Bàn giao ca rõ việc, rõ người nhận.” Mô tả: “Ca Rõ gom đầu việc, người nhận, hạn và trạng thái vào một bảng chung cho nhóm vận hành nhỏ. Bản thử nghiệm web đang nhận đăng ký.” Nút: “Đăng ký tham gia thử nghiệm.” Sau xác nhận tiếp nhận: “Đã nhận đăng ký. Đội phụ trách xem xét mức phù hợp trước khi gửi lời mời; bạn chưa có quyền truy cập từ bước này.” Bỏ “miễn phí” vì chưa xác nhận giá; nếu thông tin thương mại hoặc dữ liệu cần công bố chưa chốt thì chưa mở trang thu đăng ký.
3. **Demo khoảng ba phút:** 30 giây nêu việc cuối ca trôi trong chat; 70 giây tạo việc, gán thành viên mẫu và đặt hạn; 40 giây mở phiên người nhận rồi cập nhật và kiểm tra trạng thái; 40 giây còn lại nói điều kiện, giới hạn và bước đăng ký. Dùng hai tài khoản giả lập cùng nhóm, một đầu việc mẫu, không dùng dữ liệu khách hàng. Khi môi trường lỗi, dùng bản ghi cùng phiên bản có nhãn, nếu không có bản phù hợp thì dừng phần thao tác; không dùng màn hình SMS để che lỗi. Thời lượng là phân bổ kịch bản, không phải cam kết tốc độ sản phẩm.
4. **Bắt đầu và sự cố:** điều kiện là có lời mời, Internet và đúng nhóm; tạo bảng → thêm việc → gán người và hạn → cập nhật trạng thái → kiểm tra đã lưu. Nếu không mở được bảng, kiểm tra tài khoản/nhóm/kết nối; nhờ người phụ trách xác nhận quyền rồi chuyển hỗ trợ bằng thông tin lỗi tối thiểu nếu vẫn bị chặn. Không mượn tài khoản hoặc gửi mật khẩu, vì việc vượt quyền không giải quyết đúng nguyên nhân.
5. **Bảng sửa và duyệt:** dùng ba dòng sau để bàn giao thay đổi, không chỉ sửa trên trang.

| Phát biểu | Quyết định và bên xác nhận | Tài sản bị ảnh hưởng |
|---|---|---|
| “Tự động hóa hoàn toàn, không bao giờ bỏ sót” | Đổi thành mô tả gán việc và theo dõi trạng thái; sản phẩm xác nhận cơ chế, bên nghiên cứu xác nhận mức bằng chứng | Định vị, trang, lời dẫn demo và câu trả lời hỗ trợ |
| “Dùng ngay miễn phí” | Đổi thành đăng ký xét tham gia; sản phẩm xác nhận quyền, người chốt thương mại xác nhận điều kiện giá trước công bố | Nút, dòng cạnh nút, thông báo sau gửi và hướng dẫn bắt đầu |
| Màn hình SMS chưa có | Bỏ khỏi demo hiện tại; chủ tính năng xác nhận giới hạn; chỉ đưa vào nghiên cứu ý tưởng có nhãn nếu có mục đích riêng | Demo, ảnh trên trang, mục giới hạn và bài trợ giúp |

6. **Hai tín hiệu:** (a) cho người đúng nhóm đọc rồi hỏi bước sau khi bấm nút, ghi nhận họ có nói đúng “xét phù hợp rồi mời” và lý do hiểu sai; đây là kiểm tra thông điệp, không suy thành nhu cầu thị trường. (b) số người duy nhất có đăng ký hợp lệ được nhận chia người truy cập duy nhất hợp lệ cùng kỳ, loại nội bộ/tự động/trùng; tỷ lệ này cho biết hành động đăng ký chứ chưa phải sử dụng hay giá trị đã nhận.

**Tiêu chí tự đối chiếu thêm cho bài 4**

Một lời giải phù hợp cần nhận ra:

- “Tự động hóa hoàn toàn” không khớp luồng cần tạo, gán và cập nhật bằng thao tác của người dùng. “Không bao giờ bỏ sót” là cam kết kết quả chưa có bằng chứng.
- “Dùng ngay” sai quy trình nhận lời mời. “Miễn phí” chưa được xác nhận nên phải bỏ khỏi bản nháp, không tự suy rằng thử nghiệm luôn miễn phí.
- Màn hình SMS không thuộc demo sản phẩm hiện có. Nếu có nhu cầu khảo sát ý tưởng này, cần một phần nghiên cứu riêng có nhãn rõ ràng, không dùng làm bằng chứng ra mắt.
- Bản định vị nên nhấn vào việc thấy đầu việc, người nhận, hạn và trạng thái ở cùng nơi; chưa được tự thêm số liệu giảm thời gian.
- Demo phải khép vòng từ giao việc đến cập nhật trạng thái. Tài liệu phải bắt đầu từ điều kiện có quyền truy cập, không bắt người chưa được mời thử đi thử lại.
- Thông báo sau gửi chỉ xác nhận đã nhận đăng ký và giải thích bước xét phù hợp. Không thông báo đã cấp tài khoản hoặc hứa thời gian phản hồi chưa có căn cứ.
- Chỉ số cần tách gửi đăng ký, được mời và sử dụng sau cấp quyền. Câu trả lời hiểu đúng từ người dùng giúp bổ sung ý nghĩa cho các con số.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao định vị nội bộ không nên chỉ là một khẩu hiệu hấp dẫn?
2. Có demo chạy được luồng gán việc thì đã được hứa “giảm bỏ sót 50%” chưa? Vì sao?
3. Khi nào “Đăng ký tham gia” và “Dùng ngay” tạo ra kỳ vọng khác nhau?
4. Điều gì làm một bản ghi demo dự phòng trở thành bằng chứng gây hiểu nhầm?
5. Vì sao hướng dẫn bắt đầu nhanh cần khác với bài xử lý sự cố, dù cùng nói về một tính năng?
6. Khi lượt nhấp tăng nhưng đăng ký hợp lệ không tăng, nên kiểm tra điều gì trước khi kết luận định vị tốt hơn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Định vị là cơ sở lựa chọn:** cần nhóm ưu tiên, hoàn cảnh, cách thay thế, khác biệt và bằng chứng/giới hạn để quyết định viết và demo điều gì. Khẩu hiệu ngắn không đủ giải thích vì sao người này nên đổi cách làm.
2. **Chưa:** demo chứng minh khả năng trong điều kiện trình diễn, không đo kết quả vận hành thực tế. Muốn nêu mức cải thiện phải có phép đo phù hợp, mẫu, kỳ và giới hạn diễn giải; không suy một tỷ lệ từ việc tính năng hoạt động.
3. **Khi có bước xét hoặc chờ cấp quyền:** đăng ký mới thể hiện yêu cầu, còn dùng ngay hàm ý tiếp cận sản phẩm sau hành động. Với thử nghiệm có lời mời, dùng sai nút có thể tăng nhấp nhưng thu hút kỳ vọng không đáp ứng được.
4. **Khi che giấu trạng thái hoặc phạm vi:** gọi bản ghi là thao tác trực tiếp, dùng phiên bản có quyền/tính năng khác, hoặc chèn ý tưởng chưa phát hành làm người xem đánh đồng với sản phẩm đang cung cấp. Cần công bố là bản ghi và giữ cùng phạm vi phát hành.
5. **Vì trạng thái người đọc khác nhau:** người mới cần điều kiện và đường đến kết quả đầu tiên; người gặp lỗi cần nhận diện triệu chứng, kiểm tra an toàn và biết khi nào chuyển hỗ trợ. Gộp mọi nhánh vào một luồng dài làm cả hai khó dùng.
6. **Kiểm tra cả hiểu đúng lẫn luồng gửi:** đối chiếu nút có hứa quá mức không, lỗi biểu mẫu, nơi tiếp nhận, định nghĩa sự kiện và nguồn khách. Nhấp không chứng minh gửi thành công; thay đổi cơ cấu người xem cũng có thể làm tỷ lệ biến động mà không do định vị.

</details>

## Checklist trước khi xuất bản

- [ ] Bản định vị nêu rõ nhóm ưu tiên, hoàn cảnh lựa chọn, cách thay thế, cơ chế khác biệt và giới hạn hiện tại.
- [ ] Mỗi lời hứa về khả năng có bản phát hành và người xác nhận; không dùng lộ trình làm bằng chứng hiện có.
- [ ] Nút chính, dòng giải thích và thông báo sau gửi đều phân biệt đăng ký xét tham gia với quyền truy cập.
- [ ] Giá, điều kiện dùng thử, thông tin xử lý dữ liệu và kênh liên hệ cần công bố đã được người có trách nhiệm xác nhận; không còn cam kết tự điền.
- [ ] Biểu mẫu được thử đầu-cuối tới nơi tiếp nhận; lỗi nhập liệu giữ nội dung hợp lệ, kết quả chưa rõ không bị báo thành công, quy tắc chống trùng đã kiểm tra.
- [ ] Demo dùng đúng phiên bản, quyền và dữ liệu giả lập; chứng minh trọn luồng giao việc đến cập nhật, không có tính năng chưa phát hành bị trình bày như đã có.
- [ ] Có phương án demo lỗi được thử trước; bản ghi cùng phiên bản được gắn nhãn rõ và không tiết lộ dữ liệu riêng.
- [ ] Người chưa biết sản phẩm đã thử hướng dẫn bằng tài khoản đủ điều kiện; mỗi bước có kết quả kiểm tra được và dùng đúng tên thao tác.
- [ ] Bài xử lý sự cố có nhánh sai tài khoản/thiếu quyền, điểm chuyển hỗ trợ và dữ liệu tối thiểu; không hướng dẫn mượn tài khoản hoặc xóa dữ liệu mặc định.
- [ ] Trang, hình và video được kiểm tra trên thiết bị mục tiêu, bằng bàn phím, với nhãn trường, lỗi dễ nhận biết và phụ đề phù hợp; chưa kiểm chứng toàn chuẩn thì không tuyên bố đạt chuẩn.
- [ ] Sự kiện nhấp, đăng ký được nhận và hoàn thành luồng sau cấp quyền được định nghĩa riêng; mẫu số, kỳ quan sát và loại trùng được ghi rõ, không gửi nội dung riêng không cần thiết vào công cụ đo.
- [ ] Mỗi tài sản có chủ sở hữu, bản chính và điều kiện cập nhật; thay đổi quyền truy cập hoặc giới hạn kích hoạt rà soát cả trang, demo, tài liệu và câu trả lời hỗ trợ.

## Kết luận

Chuẩn bị bộ tài sản ra mắt bắt đầu từ một lời hứa có căn cứ: đúng người dùng, đúng vấn đề, đúng phạm vi sản phẩm. Định vị làm rõ lý do lựa chọn; trang giới thiệu giúp người phù hợp quyết định; demo cho thấy cơ chế tạo giá trị; tài liệu giúp họ tự đạt kết quả và tìm hỗ trợ khi cần. Giữ bốn phần nhất quán, có chủ sở hữu và được điều chỉnh bằng phản hồi sẽ giúp đợt ra mắt tạo ra việc sử dụng có chất lượng, thay vì chỉ tạo thêm sự chú ý.

## Tài liệu tham khảo

- [Strategyzer — Value Proposition](https://www.strategyzer.com/value-proposition): Tra cứu cách liên kết giá trị sản phẩm với công việc, khó khăn và kết quả mong muốn của nhóm khách hàng; dùng khi làm rõ định vị, không coi biểu mẫu là bằng chứng đã kiểm chứng nhu cầu.
- [W3C WAI — User Notification, Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/notifications/): Tra cứu thông báo thành công, lỗi và phản hồi giúp người dùng hoàn tất biểu mẫu trên trang giới thiệu; dùng để rà soát trạng thái gửi và khả năng tiếp cận.
- [Microsoft Writing Style Guide — Writing step-by-step instructions](https://learn.microsoft.com/en-us/style-guide/procedures-instructions/writing-step-by-step-instructions/): Tra cứu cách viết trình tự thao tác rõ ràng, nhất quán và có giới hạn độ dài; dùng để biên tập hướng dẫn bắt đầu và bài hỗ trợ theo nhiệm vụ.
