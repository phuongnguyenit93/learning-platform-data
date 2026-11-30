# Kế hoạch cải tiến theo giai đoạn

## 1. Từ danh sách thiếu sót đến một lộ trình có thể thực hiện

Một tổ chức có thể nhận ra đồng thời nhiều vấn đề về quyền riêng tư: chưa biết hết nơi lưu dữ liệu, thông báo chưa rõ, lựa chọn chưa được thực thi ở mọi đích, yêu cầu của chủ thể được xử lý thủ công và dữ liệu được giữ quá lâu. Nếu đưa tất cả vào một danh sách “cần cải thiện privacy”, chương trình rất dễ dừng ở tài liệu hoặc các việc nhỏ dễ hoàn thành.

**Kế hoạch cải tiến theo giai đoạn** chia công việc thành những phần có kết quả cụ thể, quan hệ phụ thuộc và điều kiện xác minh. Mục đích là giảm rủi ro đối với người có dữ liệu trong khi xây dựng khả năng kiểm soát lâu dài, từ xác định mục đích, giảm thu thập, sử dụng và chia sẻ đến lưu giữ, xóa và thực hiện các quyền liên quan.

Một giai đoạn không chỉ được xác định bằng thời gian. Nó cần trả lời:

- Phạm vi hoạt động và người chịu ảnh hưởng là gì?
- Vấn đề nào được giảm hoặc khả năng nào được tạo ra?
- Ai có trách nhiệm, quyền quyết định và nguồn lực?
- Phụ thuộc nào phải được giải quyết trước?
- Bằng chứng nào cho thấy kết quả đã đạt?
- Phần chưa giải quyết được quản lý thế nào?

Bài học sử dụng ví dụ một nền tảng học tập. Các mốc thời gian minh họa là lựa chọn lập kế hoạch nội bộ, không phải thời hạn pháp lý. Nghĩa vụ, thời hạn và điều kiện xử lý cụ thể cần được xác định theo hoạt động và phạm vi áp dụng thực tế.

## 2. Nguyên tắc tổ chức lộ trình

### 2.1. Lấy hoạt động xử lý làm đơn vị thực hiện

Thay vì đặt mục tiêu chung “hoàn thiện toàn bộ privacy”, hãy chọn phạm vi như:

> “Lịch sử học được dùng để gợi ý bài học cho tài khoản cá nhân, bao gồm sự kiện từ ứng dụng, dịch vụ gợi ý, kho phân tích và các bản xuất liên quan.”

Đơn vị này giúp gắn mục đích với dữ liệu, người sở hữu, bên nhận, lựa chọn và cơ chế kết thúc lưu giữ. Từ một luồng thí điểm có thể mở rộng sang những hoạt động có đặc điểm tương tự.

### 2.2. Giảm tác động đang xảy ra trước khi hoàn thiện hình thức

Nếu phát hiện dữ liệu đang truyền tới một bên ngoài phạm vi đã xác định, cần đánh giá và hạn chế tác động ngay khi thích hợp. Không chờ lập xong danh mục toàn tổ chức rồi mới xem xét luồng đó.

Tương tự, một yêu cầu có thời hạn áp dụng không được trì hoãn chỉ vì lộ trình nội bộ chưa đến giai đoạn xây quy trình tương ứng. Kế hoạch cải tiến phải chạy cùng hoạt động đáp ứng nghĩa vụ hiện tại.

### 2.3. Xây dựng bằng chứng từ sớm

Không đợi cuối chương trình mới hỏi “làm sao biết đã tốt hơn?”. Ngay khi lập việc cần xác định tình huống kiểm tra, phạm vi bằng chứng và người chấp nhận kết quả.

“Đã ban hành chính sách lưu giữ” là một đầu ra. “Dữ liệu đủ điều kiện trong các kho đã xác định được xử lý đúng, trường hợp lỗi được theo dõi” là một kết quả có thể kiểm chứng. Lộ trình cần cả hai nhưng không được đánh đồng chúng.

### 2.4. Cho phép các luồng tiến độ khác nhau

Một tổ chức có thể đã vận hành tốt quyền truy cập dữ liệu nhưng chưa kiểm soát chia sẻ với nhà cung cấp. Không cần coi toàn bộ tổ chức chỉ ở một “mức trưởng thành” duy nhất.

Các giai đoạn dưới đây là cấu trúc tham khảo. Mỗi hoạt động có thể tiến khác nhau, miễn các rủi ro liên quan được quản lý và quyết định được giải thích rõ.

## 3. Chuẩn bị: xác lập phạm vi, người sở hữu và điều kiện thành công

Trước khi chia giai đoạn, chuẩn bị một bản mô tả chương trình ngắn. Không cần một bộ hồ sơ lớn nhưng phải đủ để điều phối.

| Nội dung | Ví dụ trên nền tảng học tập |
|---|---|
| Phạm vi ban đầu | Dữ liệu tài khoản, lịch sử học và tính năng gợi ý |
| Đối tượng chịu ảnh hưởng | Người học cá nhân; xác định riêng vai trò quản trị nếu có |
| Mục tiêu | Giảm dữ liệu thu không cần thiết; thực thi lựa chọn; xử lý lưu giữ rõ ràng |
| Ranh giới | Nêu rõ hệ thống, kênh và bên nhận đang xét; ghi các phần chưa bao phủ |
| Người bảo trợ | Người có quyền ưu tiên nguồn lực và giải quyết xung đột giữa nhóm |
| Người điều phối | Theo dõi phụ thuộc, bằng chứng và quyết định; không thay mọi chủ hệ thống |
| Nhóm thực thi | Sản phẩm, thiết kế, kỹ thuật, vận hành, hỗ trợ và phụ trách quyền riêng tư |
| Tiêu chí thành công | Các kết quả quan sát được theo luồng, không chỉ số tài liệu hoàn thành |
| Điều kiện xem xét lại | Thêm mục đích, dữ liệu, bên nhận, sự cố hoặc thay đổi lớn về sản phẩm |

Cần ghi nhận cả năng lực thực tế: nguồn lực kỹ thuật, công cụ, quyền truy cập cần thiết và những hoạt động đang thuê ngoài. Một kế hoạch yêu cầu xóa ở kho của nhà cung cấp nhưng không có cơ chế liên hệ hoặc quyền thao tác là kế hoạch thiếu phụ thuộc.

## 4. Chuyển phát hiện thành danh sách công việc có thể ưu tiên

### 4.1. Mỗi việc phải gắn với một rủi ro hoặc một khả năng cần xây dựng

Một mục công việc tốt có cấu trúc như sau:

```yaml
id: PRIV-LEARNING-017
scope: Luồng gợi ý bài học
problem: Tác vụ đã xếp hàng chưa xét trạng thái tắt tại thời điểm thực thi
impact: Có thể tiếp tục dùng lịch sử học ngoài phạm vi lựa chọn có hiệu lực
owner: Nhóm dịch vụ gợi ý
change: Bổ sung cơ chế kiểm tra trạng thái và xử lý tác vụ chờ
acceptance:
  - Tình huống tắt trước khi tác vụ chạy được xử lý đúng
  - Tình huống không đọc được trạng thái có hành vi đã xác định
  - Có bằng chứng kiểm tra các đích nằm trong phạm vi
```

Mẫu này chỉ minh họa cách ghi nhận. Tên nhóm, mã công việc và tiêu chí cụ thể phải được thay theo hệ thống thực tế.

Các mục như “nâng cao nhận thức” hoặc “làm đúng privacy” cần được phân rã. Ví dụ, có thể đổi thành “nhóm hỗ trợ thực hiện được tác vụ tìm và chuyển yêu cầu xóa theo quy trình, không gửi dữ liệu cho người chưa được xác minh phù hợp”.

### 4.2. Ưu tiên theo tác động, mức phơi lộ và tính cấp thiết

Xem xét tối thiểu các chiều:

- Mức nghiêm trọng của tác động đối với người có dữ liệu.
- Khả năng xảy ra và việc tác động đã xảy ra hay chưa.
- Số lượng, nhóm người và hoàn cảnh có thể làm tăng tác động.
- Loại dữ liệu, khả năng liên kết và phạm vi chia sẻ.
- Thời gian vấn đề còn tiếp diễn nếu chưa sửa.
- Nghĩa vụ, cam kết và thời hạn áp dụng đã xác định.
- Phụ thuộc kỹ thuật và khả năng giảm tác động tạm thời.

Có thể dùng thang mức định tính để giúp thảo luận nhất quán. Không nên coi một phép cộng điểm đơn giản là công cụ tự động chấp nhận mọi rủi ro. Một vấn đề có tác động nghiêm trọng không nhất thiết trở thành ưu tiên thấp chỉ vì ít người bị ảnh hưởng hoặc sửa tốn công.

Chi phí và độ khó giúp sắp lịch thực hiện sau khi đã hiểu rủi ro. Chúng không phải lý do duy nhất để gạt bỏ vấn đề nghiêm trọng.

### 4.3. Phân biệt ba loại việc

| Loại việc | Ví dụ | Vai trò trong kế hoạch |
|---|---|---|
| Hạn chế tác động hiện tại | Ngừng gửi một trường không cần thiết sang công cụ phân tích | Giảm mức phơi lộ trong lúc điều tra và sửa triệt để |
| Khắc phục nguyên nhân | Sửa cấu hình SDK, hợp đồng dữ liệu và quy trình thay đổi | Tránh cùng lỗi tái xuất hiện |
| Xây dựng nền tảng | Bản đồ dữ liệu, nguồn trạng thái lựa chọn, cơ chế xóa dùng chung | Giúp các hoạt động khác được kiểm soát với chi phí hợp lý |

Cần cả ba loại. Chỉ làm việc nền tảng có thể kéo dài tác động đang xảy ra; chỉ xử lý tình huống đơn lẻ sẽ khiến tổ chức lặp lại cùng một lỗi.

## 5. Giai đoạn 0: xác định và hạn chế các vấn đề cấp thiết

### Mục tiêu

Biết những tác động cần xử lý ngay, có người điều phối và có biện pháp hạn chế phù hợp. Giai đoạn này không yêu cầu hiểu hoàn hảo mọi dữ liệu trước khi hành động.

### Công việc chính

1. Tập hợp các sự cố, phản hồi, yêu cầu đang chờ và phát hiện có sẵn.
2. Xác định các luồng đang xử lý ngoài mục đích hoặc phạm vi đã biết, lỗi thực thi lựa chọn và các điểm tiết lộ đáng lo ngại.
3. Đánh giá nhu cầu kích hoạt quy trình xử lý sự cố và nghĩa vụ liên quan theo bối cảnh.
4. Áp dụng biện pháp giảm tác động có mục tiêu: hạn chế luồng xuất, loại trường không cần thiết, giới hạn truy cập hoặc dừng chức năng cụ thể khi thích hợp.
5. Ghi nhận phần chưa biết, người phụ trách điều tra và thời điểm xem xét tiếp theo.

### Đầu ra tối thiểu

- Danh sách vấn đề cấp thiết cùng phạm vi đã biết.
- Quyết định xử lý và người có trách nhiệm.
- Biện pháp tạm thời, giới hạn của biện pháp và điều kiện thay thế hoặc gỡ bỏ.
- Đường chuyển tiếp từ xử lý cấp thiết sang khắc phục nguyên nhân.

### Điều kiện xác minh

Không kết luận “đã an toàn” chỉ từ việc một công tắc đã tắt. Cần kiểm tra luồng thực tế đã thay đổi ở phạm vi dự kiến. Nếu vẫn chưa rõ một bên nhận hoặc một loại bản sao, phần đó phải được theo dõi riêng.

Ví dụ, sau khi loại nội dung bài làm khỏi sự kiện phân tích, kiểm tra cả đường gửi thành công, báo lỗi và gửi lại. Nếu dữ liệu cũ đã được chuyển trước đó, cần đánh giá và xử lý theo phạm vi thích hợp; sửa luồng tương lai chưa tự giải quyết dữ liệu tồn tại.

## 6. Giai đoạn 1: làm rõ dữ liệu, mục đích và trách nhiệm

### Mục tiêu

Có bức tranh đủ đáng tin cậy để ra quyết định cho phạm vi thí điểm, đồng thời biết rõ các điểm chưa bao phủ.

### Công việc chính

**Lập bản đồ theo luồng.** Bắt đầu từ nơi thu thập và theo dấu qua API, cơ sở dữ liệu, dịch vụ xử lý, hàng đợi, kho phân tích, bản xuất và bên nhận. Bao gồm dữ liệu vận hành quan trọng như log, vé hỗ trợ và bản sao thử nghiệm nếu chúng có dữ liệu cá nhân liên quan.

**Xác định mục đích và mức cần thiết.** Với mỗi nhóm dữ liệu, ghi lý do sử dụng. Đánh dấu trường thu vì mặc định công cụ hoặc “có thể cần sau này”. Cân nhắc giảm độ chi tiết, tần suất, thời gian lưu hoặc không thu.

**Làm rõ cơ chế xử lý và các yêu cầu áp dụng.** Không mặc định mọi hoạt động đều dựa vào một ô đồng ý chung. Ghi những vấn đề cần đánh giá thêm và người chịu trách nhiệm giải quyết.

**Chỉ định chủ sở hữu.** Mỗi kho, luồng và mục đích cần có nhóm chịu trách nhiệm vận hành. Người điều phối chương trình không thay thế vai trò của chủ hệ thống.

### Đầu ra tối thiểu

- Bản đồ hoạt động xử lý trong phạm vi.
- Danh sách mục đích, dữ liệu, bên nhận, nơi lưu và chủ sở hữu.
- Các khoảng trống có mức ưu tiên và người xử lý.
- Đường cơ sở của một số chỉ số cần thiết cho giai đoạn tiếp theo.

### Điều kiện xác minh

Chọn mẫu luồng thực tế để đối chiếu với bản đồ. Nếu công cụ phân tích đang nhận một trường không có trong danh mục, điều kiện “đã hiểu luồng” chưa đạt đối với phần đó.

Có thể chuyển sang cải tiến một luồng đã hiểu đủ mà vẫn tiếp tục khảo sát luồng khác. Cần ghi phạm vi rõ ràng; không dùng kết quả của một luồng để tuyên bố đã bao phủ toàn tổ chức.

## 7. Giai đoạn 2: xây dựng những kiểm soát vận hành nền tảng

### Mục tiêu

Làm cho các quyết định quan trọng về quyền riêng tư có thể thực thi trong sản phẩm và vận hành, thay vì chỉ tồn tại trong tài liệu.

### 7.1. Giảm thu thập và giới hạn sử dụng

Loại các trường không có nhu cầu xác định, sửa cấu hình mặc định quá rộng và hạn chế các đường xuất không cần thiết. Với dữ liệu đang có, quyết định cách xử lý phù hợp với mục đích, yêu cầu áp dụng và rủi ro; không mặc định giữ mãi hoặc xóa tất cả cùng một cách.

Tạo cơ chế xem xét khi có đề xuất dùng lại dữ liệu cho mục đích mới. Quyền truy cập kỹ thuật không tự đồng nghĩa được sử dụng cho mọi mục đích.

### 7.2. Minh bạch và lựa chọn

Đối chiếu thông báo với hoạt động thật. Đưa thông tin quan trọng vào đúng thời điểm, dùng ngôn ngữ phù hợp và làm rõ hệ quả của các phương án.

Nếu có lựa chọn, xác định phạm vi và nơi thực thi. Kiểm tra lưu trạng thái, đồng bộ, tác vụ chờ và cách thay đổi lựa chọn. “Đã tắt” trên giao diện phải có ý nghĩa rõ ràng tại các đích liên quan.

### 7.3. Lưu giữ và xóa

Với từng nhóm dữ liệu, xác định thời điểm bắt đầu tính lưu, điều kiện kết thúc, hành động cần thực hiện và các ngoại lệ. Triển khai theo thứ tự ưu tiên, bao gồm các bản sao quan trọng và cách xử lý khi phục hồi.

Không chỉ tạo tác vụ định kỳ; cần có cách phát hiện thất bại, theo dõi phần quá hạn và xử lý dữ liệu tồn tại trước khi cơ chế mới được đưa vào sử dụng.

### 7.4. Quyền của chủ thể dữ liệu

Xây quy trình từ tiếp nhận đến kết quả: xác định yêu cầu, xác minh tương xứng, tìm dữ liệu, đánh giá cách xử lý, thực hiện, kiểm tra và phản hồi. Xác định quyền, điều kiện, ngoại lệ và thời hạn theo yêu cầu áp dụng.

Không nhất thiết tự động hóa mọi bước ngay. Một quy trình thủ công có phạm vi rõ, được bảo vệ và theo dõi được có thể là bước chuyển tiếp, miễn đủ khả năng đáp ứng nhu cầu và nghĩa vụ thực tế.

### 7.5. Chia sẻ và nhà cung cấp

Đối chiếu phạm vi dữ liệu truyền với mục đích cùng quan hệ giữa các bên. Xem xét cấu hình thực tế, khả năng kết thúc xử lý, hỗ trợ yêu cầu và cách xử lý thay đổi nhà cung cấp.

### Đầu ra và điều kiện xác minh

| Năng lực | Đầu ra | Bằng chứng cần có |
|---|---|---|
| Tối thiểu hóa | Hợp đồng dữ liệu hoặc cấu hình đã giảm | Payload thực tế phù hợp ở các nhánh quan trọng |
| Lựa chọn | Trạng thái có phạm vi, đường thay đổi và quy tắc thực thi | Tình huống thay đổi được kiểm tra tới đích |
| Lưu giữ | Lịch lưu và cơ chế xử lý | Trường hợp đủ điều kiện được xử lý; lỗi được phát hiện |
| Quyền của chủ thể | Quy trình, chủ sở hữu và công cụ tối thiểu | Diễn tập từ yêu cầu đến kết quả được xác minh |
| Nhà cung cấp | Phạm vi đã xem xét và cấu hình tương ứng | Kiểm tra tích hợp, khả năng hỗ trợ và giới hạn còn lại |

Không dùng một tỷ lệ hoàn thành chung để che phần quan trọng chưa hoạt động. Mỗi năng lực cần có trạng thái, bằng chứng và ngoại lệ riêng.

## 8. Giai đoạn 3: đưa Privacy by Design vào cách tạo và thay đổi sản phẩm

### Mục tiêu

Ngăn những lỗi đã khắc phục quay lại và phát hiện rủi ro trước khi thay đổi trở nên tốn kém.

### Công việc chính

**Sàng lọc từ lúc hình thành ý tưởng.** Khi đề xuất tính năng, hỏi về mục đích, dữ liệu, đối tượng chịu ảnh hưởng, bên nhận và phương án ít xâm phạm hơn. Những thay đổi có rủi ro đáng kể cần được đánh giá sâu hơn theo quy trình và yêu cầu áp dụng.

**Đánh giá tác động khi thích hợp.** Việc xác định có bắt buộc một loại đánh giá cụ thể hay không cần dựa vào bối cảnh. Nội dung đánh giá nên hỗ trợ quyết định: tác động có thể xảy ra, tính cần thiết, phương án thay thế, biện pháp giảm rủi ro và rủi ro còn lại.

**Gắn trách nhiệm vào quy trình thay đổi.** Thêm trường, SDK, bên nhận, mục đích mới hoặc thay đổi thời gian lưu cần có điểm xem xét tương xứng. Không bắt mọi thay đổi nhỏ đi qua cùng một thủ tục nặng nề, nhưng cũng không bỏ qua các thay đổi làm tăng đáng kể phạm vi xử lý.

**Tạo các cách triển khai có thể tái sử dụng.** Ví dụ: mẫu sự kiện hạn chế dữ liệu, thành phần lựa chọn có khả năng tiếp cận, cơ chế xóa theo vòng đời hoặc thư viện kiểm tra trạng thái tại điểm xử lý. Thành phần dùng chung vẫn cần cấu hình và kiểm tra theo mục đích cụ thể.

**Đào tạo theo vai trò.** Kỹ sư cần biết cách tránh đưa dữ liệu cá nhân vào log; người hỗ trợ cần biết xử lý yêu cầu và giao dữ liệu an toàn; nhóm sản phẩm cần biết xác định mục đích và lựa chọn. Một bài giảng chung không đủ thay thế tình huống công việc.

### Đầu ra tối thiểu

- Các tín hiệu yêu cầu xem xét và người có trách nhiệm.
- Tiêu chí chấp nhận về quyền riêng tư trong thay đổi liên quan.
- Mẫu thiết kế hoặc công cụ dùng chung cho những lỗi lặp lại.
- Cách quản lý quyết định, rủi ro còn lại và điều kiện xem xét lại.

### Điều kiện xác minh

Chọn một thay đổi thật và theo dấu từ đề xuất đến phát hành. Kiểm tra xem đánh giá có làm thay đổi thiết kế, cấu hình hoặc phạm vi dữ liệu hay không. Nếu chỉ có biểu mẫu được điền sau khi quyết định đã chốt, Privacy by Design chưa được tích hợp có hiệu lực.

## 9. Giai đoạn 4: đo hiệu lực, diễn tập và cải tiến liên tục

### Mục tiêu

Biết kiểm soát nào đang hoạt động, điều gì suy giảm và chương trình cần ưu tiên tiếp theo ở đâu.

### 9.1. Đo một số kết quả quan trọng

Không cần một dashboard với hàng chục chỉ số ngay từ đầu. Có thể bắt đầu bằng các câu hỏi:

- Những luồng nào đã được đối chiếu với bản đồ thực tế?
- Lựa chọn đã có hiệu lực tại những đích nào, còn đích nào chưa có bằng chứng?
- Những dữ liệu đủ điều kiện kết thúc lưu giữ có được xử lý đúng không?
- Có yêu cầu nào bị mắc ở một nhóm hoặc hệ thống không?
- Những phát hiện rủi ro cao còn tồn tại bao lâu, có biện pháp tạm thời nào?

Mỗi chỉ số phải ghi rõ phạm vi, mẫu số, thời gian và phần không quan sát được. Ví dụ, tỷ lệ thực thi đúng trong mẫu kiểm tra không có nghĩa mọi luồng chưa kiểm tra đều đúng.

### 9.2. Diễn tập các tình huống làm lộ điểm yếu

Các tình huống hữu ích gồm:

1. Người dùng đổi lựa chọn khi tác vụ xử lý đang chờ.
2. Dịch vụ quản lý trạng thái tạm thời không khả dụng.
3. Yêu cầu liên quan đến dữ liệu phải đi qua nhiều hệ thống.
4. Nhà cung cấp chậm hỗ trợ hoặc thay đổi cấu hình.
5. Khôi phục từ bản sao lưu có dữ liệu đã thuộc diện xử lý xóa.
6. Rollback phần mềm sau khi đã thay đổi mô hình lựa chọn.

Mục tiêu không phải tạo lỗi cho đủ số lượng. Mỗi diễn tập cần có câu hỏi cụ thể, giới hạn tác động, quan sát và hành động khắc phục.

### 9.3. Tự động hóa sau khi đã hiểu quy trình

Tự động hóa hữu ích với tác vụ lặp lại như kiểm tra lược đồ sự kiện, phát hiện trường ngoài phạm vi hoặc theo dõi xử lý hết hạn. Nhưng tự động hóa một quy trình chưa rõ có thể mở rộng lỗi nhanh hơn.

Trước khi mở rộng, cần biết điều kiện kích hoạt, nguồn dữ liệu, hành động, ngoại lệ và cách dừng hoặc sửa khi sai. Duy trì người sở hữu và kiểm tra mẫu phù hợp; một tác vụ tự chạy không tự chịu trách nhiệm cho kết quả.

## 10. Điều kiện chuyển giai đoạn và quản lý ngoại lệ

Giai đoạn không phải phần thưởng cho việc làm xong đủ số đầu việc. Điều kiện chuyển nên dựa trên kết quả trong phạm vi đã định.

| Chuyển tiếp | Câu hỏi quyết định |
|---|---|
| Từ xử lý cấp thiết sang xây nền tảng | Tác động đang xảy ra đã được kiểm soát đến đâu, điều gì còn cần xử lý ngay? |
| Từ hiểu luồng sang triển khai kiểm soát | Đã biết đủ mục đích, dữ liệu, đích và chủ sở hữu để thiết kế đúng chưa? |
| Từ thí điểm sang mở rộng | Bằng chứng cho thấy cơ chế hoạt động trong tình huống bình thường và các tình huống lỗi quan trọng chưa? |
| Từ khắc phục sang vận hành thường xuyên | Có người sở hữu, giám sát, xử lý lỗi và điều kiện xem xét lại chưa? |

Không nhất thiết đợi mọi vấn đề trong tổ chức được giải quyết mới mở rộng một phần đã đủ bằng chứng. Tuy nhiên, không nên coi phần chưa biết hoặc chưa kiểm tra là mặc định đạt.

Nếu có ngoại lệ, bản ghi cần nêu:

- Phạm vi và lý do chưa đạt.
- Tác động còn lại và biện pháp giảm tạm thời.
- Người có thẩm quyền quyết định trong tổ chức.
- Người thực hiện khắc phục và thời điểm xem xét lại.
- Điều kiện làm ngoại lệ hết hiệu lực hoặc yêu cầu nâng mức xử lý.

Quyết định nội bộ chấp nhận rủi ro không làm mất những nghĩa vụ đang áp dụng. Không dùng ngoại lệ để trì hoãn vô hạn một việc phải thực hiện.

## 11. Ví dụ kế hoạch khoảng 90 ngày cho một phạm vi thí điểm

Giả sử nền tảng muốn cải tiến luồng gợi ý bài học và chia sẻ sự kiện liên quan. Nhóm có một người phụ trách sản phẩm, một nhóm kỹ thuật và hỗ trợ từ vận hành, thiết kế cùng phụ trách quyền riêng tư.

Bảng sau chỉ minh họa cách sắp việc. Tổ chức cần điều chỉnh theo rủi ro, quy mô, yêu cầu áp dụng và nguồn lực. Một vấn đề cấp thiết không phải chờ đến tuần ghi trong bảng mới được xử lý.

| Khoảng thời gian dự kiến | Trọng tâm | Kết quả mong đợi | Bằng chứng chính |
|---|---|---|---|
| Tuần 1 | Phạm vi, trách nhiệm, vấn đề cấp thiết | Có người quyết định; hạn chế luồng ngoài dự kiến đã phát hiện | Kiểm tra thay đổi luồng và bản ghi điều chưa biết |
| Tuần 2–3 | Bản đồ dữ liệu và mục đích | Biết đường đi, nơi lưu, bên nhận và chủ sở hữu của luồng thí điểm | Đối chiếu các luồng thực tế với danh mục |
| Tuần 3–6 | Giảm thu thập, sửa lựa chọn và thực thi | Dữ liệu không cần thiết giảm; thay đổi lựa chọn có hiệu lực tại các đích đã xác định | Payload, kiểm thử tác vụ và kiểm tra tích hợp |
| Tuần 5–8 | Lưu giữ, quyền của chủ thể và bên nhận | Có cách xử lý dữ liệu tồn tại, yêu cầu và các phụ thuộc | Diễn tập, kết quả tác vụ và xác nhận phạm vi liên quan |
| Tuần 7–10 | Tích hợp vào quy trình thay đổi | Tính năng mới không tự đưa lại trường và luồng đã loại | Theo dấu một thay đổi thật qua quy trình |
| Tuần 10–13 | Xác minh, bàn giao, mở rộng | Kiểm soát có chủ sở hữu; chọn phạm vi tiếp theo | Báo cáo kết quả, ngoại lệ và quyết định mở rộng |

Các dòng có thể chồng lấn. Trong khi kỹ thuật sửa luồng lựa chọn, nhóm phụ trách có thể chuẩn bị quy trình yêu cầu và xem xét nhà cung cấp. Ngược lại, không thể xác minh xóa toàn bộ phạm vi khi chưa biết dữ liệu đã được sao chép tới đâu; đó là quan hệ phụ thuộc cần quản lý.

### Ví dụ một mục tiêu cụ thể

> “Trong phạm vi dịch vụ gợi ý và kho phân tích đã xác định, thay đổi tắt gợi ý được lưu, truyền và thực thi theo thiết kế; có bằng chứng cho tác vụ đang chờ, tình huống đồng bộ lỗi và trạng thái sau phục hồi.”

Mục tiêu này tốt hơn “hoàn thành 100% consent” vì chỉ rõ kết quả, phạm vi và tình huống cần kiểm tra. Những thời gian đáp ứng cụ thể, nếu có, phải được xác định từ yêu cầu và khả năng vận hành thực tế rồi đưa vào tiêu chí chấp nhận.

## 12. Theo dõi tiến độ mà không làm đẹp số liệu

### 12.1. Phân biệt trạng thái công việc và mức giảm rủi ro

Một đầu việc có thể đã triển khai nhưng chưa xác minh. Một biện pháp tạm thời có thể giảm tác động trước khi bản sửa hoàn tất. Vì vậy nên dùng các trạng thái rõ nghĩa, chẳng hạn:

```text
Đã ghi nhận
  → đã đánh giá và phân công
  → đang thực hiện
  → đã triển khai, chờ xác minh
  → đã xác minh trong phạm vi
  → bàn giao vận hành
```

Trạng thái “đã xác minh” phải có bằng chứng và phạm vi. Nếu xuất hiện thông tin mới làm bằng chứng không còn phù hợp, cần mở lại vấn đề hoặc tạo việc tiếp theo có liên kết.

### 12.2. Tránh các thước đo dễ gây lệch mục tiêu

| Thước đo đơn lẻ dễ gây hiểu nhầm | Cách bổ sung hữu ích |
|---|---|
| Số tài liệu đã hoàn thành | Đối chiếu một mẫu nội dung với hành vi thực tế |
| Tỷ lệ đồng ý tăng | Kiểm tra hiểu biết, tính tự nguyện và khớp ý định |
| Số yêu cầu đã đóng | Kiểm tra kết quả thực hiện, phạm vi và cách phản hồi |
| Số job xóa chạy thành công | Kiểm tra dữ liệu đủ điều kiện, kho liên quan và tác vụ lỗi |
| Số người đã học đào tạo | Kiểm tra tác vụ hoặc tình huống theo vai trò |
| Phần trăm đầu việc hoàn thành | Theo dõi riêng phát hiện có tác động cao và tuổi tồn tại |

Không nên chia một vấn đề thành nhiều việc nhỏ rồi coi phần trăm hoàn thành cao là rủi ro đã giảm tương ứng. Báo cáo cần nêu điều người có dữ liệu được bảo vệ tốt hơn và những vấn đề còn tiếp diễn.

### 12.3. Giữ việc đo lường phù hợp với privacy

Không thu thêm hồ sơ chi tiết chỉ để có dashboard đẹp. Ưu tiên bằng chứng kiểm tra, số liệu tổng hợp và telemetry tối thiểu gắn với câu hỏi rõ ràng. Hạn chế quyền truy cập, thời gian lưu và khả năng liên kết dữ liệu nghiên cứu.

Việc đo lựa chọn cũng cần được đánh giá về mục đích và cơ chế xử lý. Không tự gắn một công cụ theo dõi tùy chọn vào thao tác từ chối chính công cụ đó.

## 13. Bàn giao để kế hoạch không kết thúc khi dự án đóng

Trước khi đánh dấu một giai đoạn hoặc luồng đã bàn giao, xác định:

1. Ai vận hành kiểm soát hằng ngày?
2. Cảnh báo hoặc dấu hiệu nào cho biết kiểm soát suy giảm?
3. Ai xử lý khi tác vụ thất bại, dữ liệu ngoài phạm vi xuất hiện hoặc nhà cung cấp thay đổi?
4. Tài liệu và cấu hình nào cần được cập nhật cùng thay đổi sản phẩm?
5. Khi nào phải đánh giá lại mục đích, thông báo, lựa chọn, lưu giữ và các rủi ro?
6. Những ngoại lệ nào còn mở và ai theo dõi?

Một gói bàn giao ngắn có thể gồm bản đồ luồng, quyết định thiết kế, cách vận hành, bằng chứng kiểm tra gần nhất, danh sách ngoại lệ và người liên hệ theo vai trò. Tránh để hiểu biết chỉ nằm trong đầu một người hoặc trong chuỗi trao đổi khó tìm.

Khi mở rộng sang luồng tiếp theo, tái sử dụng cơ chế đã chứng minh phù hợp nhưng kiểm tra lại các giả định. Ví dụ, công cụ xử lý yêu cầu cho tài khoản cá nhân có thể cần điều chỉnh với tài khoản do trường học quản lý; quy trình xóa ở kho dữ liệu nội bộ không mặc định áp dụng nguyên trạng cho nhà cung cấp.

## 14. Những lỗi thường gặp khi lập lộ trình

### Chọn ngày kết thúc trước khi biết phạm vi

Kế hoạch dễ trở thành lời hứa không có cơ sở. Hãy ghi các giả định về hệ thống, dữ liệu và nguồn lực, rồi cập nhật sau giai đoạn làm rõ. Việc cập nhật cần giải thích bằng thông tin mới và tác động, thay vì chỉ dời ngày.

### Dành toàn bộ giai đoạn đầu cho tài liệu

Tài liệu cần thiết nhưng không nên trì hoãn việc giảm một tác động đang xảy ra. Kết hợp khảo sát với các biện pháp có mục tiêu và kiểm tra được.

### Tự động hóa trước khi làm rõ quyết định

Một job xóa không thể tự quyết định lịch lưu phù hợp; một cờ trạng thái không tự giải quyết phạm vi mục đích. Làm rõ điều kiện, ngoại lệ và người chịu trách nhiệm trước khi mở rộng tự động hóa.

### Giao toàn bộ trách nhiệm cho một người

Người điều phối không thể tự sửa mọi hệ thống hoặc thay nhóm sản phẩm quyết định mục đích. Mỗi phần việc cần có chủ sở hữu thực thi và người có thẩm quyền giải quyết vướng mắc.

### Coi giai đoạn sau là lý do trì hoãn nghĩa vụ hiện tại

Lộ trình cải tiến không đình chỉ yêu cầu đang áp dụng. Nếu một việc có thời hạn hoặc tác động cấp thiết, phải có cách đáp ứng trong quá trình chuyển tiếp.

### Mở rộng khi chỉ có bằng chứng ở trường hợp thuận lợi

Kiểm tra thêm những tình huống quan trọng như tác vụ chờ, lỗi đồng bộ, yêu cầu đi qua nhiều hệ thống và phục hồi. Phạm vi chưa kiểm tra cần được nêu rõ trong quyết định mở rộng.

### Chấp nhận ngoại lệ mà không có điểm xem xét lại

Ngoại lệ lâu dài dễ trở thành thiết kế thực tế. Gắn từng ngoại lệ với người phụ trách, biện pháp tạm thời, điều kiện thay đổi và thời điểm đánh giá lại.

## 15. Bài tập: lập kế hoạch cho một luồng dữ liệu

Chọn một hoạt động xử lý thực tế hoặc giả định, chẳng hạn dùng lịch sử học để gợi ý bài hoặc chia sẻ thông tin đăng ký sự kiện với đối tác. Soạn kế hoạch ngắn theo các bước:

1. Xác định mục đích, đối tượng chịu ảnh hưởng và ranh giới hệ thống.
2. Liệt kê các điểm chưa biết cần làm rõ trước khi thiết kế giải pháp.
3. Chọn hai rủi ro ưu tiên và giải thích dựa trên tác động, mức phơi lộ cùng tính cấp thiết.
4. Đề xuất một biện pháp giảm tác động tạm thời và một việc sửa nguyên nhân.
5. Chia kế hoạch thành các giai đoạn có đầu ra, chủ sở hữu, phụ thuộc và điều kiện xác minh.
6. Định nghĩa ba bằng chứng về hiệu lực; không chỉ dùng số tài liệu hoặc số tác vụ đã chạy.
7. Nêu một ngoại lệ có thể xảy ra và cách quản lý trong thời gian chưa khắc phục.
8. Mô tả cách bàn giao và điều kiện để mở rộng sang luồng khác.

Một kế hoạch có giá trị khi từng giai đoạn làm giảm một rủi ro hoặc tạo ra một năng lực đã được kiểm chứng. Lịch trình giúp điều phối, còn quyết định chuyển giai đoạn cần dựa vào tác động, bằng chứng và trách nhiệm vận hành trong phạm vi cụ thể.