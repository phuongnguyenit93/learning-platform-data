# Câu hỏi tiếp nối và nhu cầu giải quyết đại từ hoặc ý bị lược bỏ

Trong RAG hội thoại, người dùng thường không lặp lại đầy đủ chủ đề ở mỗi lượt. Sau khi hỏi về chính sách nghỉ phép, họ có thể tiếp tục bằng câu “Còn nhân viên thử việc thì sao?”, “Điều đó áp dụng từ khi nào?” hoặc “Nếu quá hạn thì ai duyệt?”. Những câu này ngắn và tự nhiên trong hội thoại, nhưng đứng riêng lẻ thường không đủ thông tin để tìm tài liệu.

Hệ thống cần hiểu câu hỏi hiện tại dựa trên phần lịch sử có liên quan, xác định đối tượng mà đại từ đang nhắc tới và bổ sung phần ý bị lược bỏ. Bước này thường được gọi là contextualization hoặc conversational query resolution. Kết quả cần là một truy vấn có thể hiểu độc lập để tìm bằng chứng, đồng thời giữ nguyên câu hỏi gốc để generation vẫn trả lời đúng điều người dùng vừa hỏi.

Trong module **SPRING_AI_RAG**, RAG hội thoại phải kết hợp hai loại ngữ cảnh: lịch sử trao đổi giúp hiểu ý định và kho tri thức cung cấp bằng chứng có thẩm quyền. Lịch sử hội thoại không thay thế tài liệu nguồn, còn việc viết lại câu hỏi không được tạo thêm quyền truy cập hoặc giả định mà người dùng chưa xác nhận.

## 1. Vì sao câu hỏi tiếp nối khó truy xuất?

Người dùng có xu hướng tiết kiệm từ ngữ khi chủ đề đã được thiết lập. Họ dùng đại từ, từ chỉ định, câu hỏi tỉnh lược hoặc một cụm từ ngắn thay cho cả câu đầy đủ.

Ví dụ:

~~~text
Người dùng: Chính sách làm việc từ xa quy định tối đa bao nhiêu ngày mỗi tháng?
Trợ lý: Nhân viên chính thức được làm việc từ xa tối đa 6 ngày mỗi tháng nếu có quản lý phê duyệt.
Người dùng: Còn nhân viên thử việc thì sao?
~~~

Câu hỏi cuối không nhắc lại “chính sách làm việc từ xa”, “số ngày mỗi tháng” hoặc “quy định”. Người đọc hiểu rằng người dùng muốn biết quy tắc tương ứng cho nhân viên thử việc. Một retriever chỉ nhận chuỗi “Còn nhân viên thử việc thì sao?” có thể tìm tài liệu về nhân sự nói chung, thay vì chính sách làm việc từ xa.

Một ví dụ khác:

~~~text
Người dùng: Quy trình hoàn tiền cho đơn hàng đã thanh toán thế nào?
Trợ lý: Khách hàng gửi yêu cầu, bộ phận hỗ trợ kiểm tra và kế toán xử lý hoàn tiền.
Người dùng: Mất bao lâu?
~~~

Câu “Mất bao lâu?” không nêu rõ thời lượng nào: thời gian kiểm tra yêu cầu, thời gian kế toán xử lý hay tổng thời gian hoàn tiền. Nếu câu trả lời trước đã nói rõ một thời hạn cụ thể, tham chiếu có thể rõ. Nếu chưa, hệ thống không nên tự chọn một ý.

Vấn đề cốt lõi là truy vấn hiện tại chứa ít thông tin hơn ý định mà người dùng muốn truyền đạt. Hệ thống phải phục hồi phần thông tin bị lược bỏ từ ngữ cảnh đáng tin cậy, đồng thời nhận ra khi ngữ cảnh không đủ để kết luận.

## 2. Phân biệt đại từ, tham chiếu và ý bị lược bỏ

Các hiện tượng ngôn ngữ thường gặp có thể chia thành một số nhóm:

| Hiện tượng | Dấu hiệu | Ví dụ |
|---|---|---|
| Đại từ nhân xưng hoặc sở hữu | Tôi, họ, của họ, người đó | “Họ có được áp dụng không?” |
| Đại từ chỉ định | Điều này, cái đó, trường hợp ấy | “Điều đó có ngoại lệ không?” |
| Tham chiếu danh từ | Nhắc lại một đối tượng bằng tên gọi ngắn | “Chính sách này thì sao?” |
| Lược bỏ chủ đề | Chỉ nêu thuộc tính hoặc câu hỏi ngắn | “Còn thời hạn?” |
| Lược bỏ hành động | Bỏ động từ đã xuất hiện trước đó | “Còn bước phê duyệt cuối?” |
| So sánh tỉnh lược | Chỉ nêu đối tượng thứ hai | “Còn nhân viên thời vụ?” |
| Tham chiếu nhiều lượt | Nhắc tới đối tượng được nói từ vài lượt trước | “Vậy trường hợp đầu tiên?” |

**Coreference resolution** là xác định những cách nhắc khác nhau cùng chỉ một đối tượng. Ví dụ, “chính sách này”, “quy định trên” và “nó” có thể cùng tham chiếu đến một tài liệu.

**Ellipsis resolution** là phục hồi thành phần bị lược bỏ dựa trên cấu trúc hội thoại. Ví dụ, sau câu hỏi “Hạn mức của trưởng phòng là bao nhiêu?”, người dùng hỏi “Còn giám đốc?”. Ý bị lược bỏ có thể là “Hạn mức phê duyệt của giám đốc là bao nhiêu?”.

Hai việc này có liên quan nhưng không giống nhau. Hệ thống có thể xác định đúng đại từ đang nhắc tới tài liệu nào nhưng vẫn không biết người dùng muốn hỏi thuộc tính gì. Ngược lại, hệ thống có thể nhận ra cấu trúc so sánh nhưng không biết đối tượng trước đó là chính sách nào.

## 3. Kiến trúc RAG hội thoại

Một pipeline conversational RAG thường cần bước contextualization trước retrieval. Bước này sử dụng câu hỏi hiện tại và phần lịch sử liên quan để tạo truy vấn độc lập.

~~~text
Request hiện tại
      |
      v
Xác thực người dùng và conversation
      |
      v
Lấy lịch sử hội thoại được phép
      |
      v
Chọn các lượt liên quan
      |
      v
Phân giải đại từ / ý bị lược bỏ
      |
      v
Truy vấn đã contextualize
      |
      v
Áp dụng filter tenant và ACL
      |
      v
Retrieval từ kho tri thức
      |
      v
Rerank / chọn bằng chứng
      |
      v
Generation với câu hỏi hiện tại
và evidence được phép
      |
      v
Kiểm tra câu trả lời và citation
      |
      v
Lưu lượt trao đổi theo chính sách
~~~

Cần giữ riêng ba dữ liệu:

- **Câu hỏi gốc:** chính xác những gì người dùng vừa gửi.
- **Truy vấn đã contextualize:** câu đầy đủ được tạo ra để tìm tài liệu.
- **Lịch sử hội thoại:** các lượt trước được chọn làm ngữ cảnh.

Truy vấn đã contextualize hỗ trợ retrieval. Câu hỏi gốc vẫn cần được đưa vào bước generation để mô hình hiểu trọng tâm hiện tại, sắc thái và các ràng buộc mới. Nếu chỉ đưa truy vấn đã viết lại vào generation, hệ thống có thể bỏ qua một phần ý định hoặc cách người dùng giới hạn câu hỏi.

## 4. Phân biệt lịch sử hội thoại với kho tri thức

Lịch sử hội thoại và kho tri thức có vai trò khác nhau.

| Nguồn | Dùng để làm gì | Có phải bằng chứng nghiệp vụ không? |
|---|---|---|
| Câu hỏi hiện tại | Xác định yêu cầu ở lượt này | Là chỉ dẫn của người dùng về nhu cầu, không phải bằng chứng chính sách |
| Lịch sử hội thoại | Giải quyết đại từ, tham chiếu và ý bị lược bỏ | Thường không; chỉ phản ánh điều đã trao đổi |
| Conversation summary | Giữ chủ đề và các thực thể quan trọng qua nhiều lượt | Không tự trở thành nguồn có thẩm quyền |
| Kho tài liệu RAG | Cung cấp quy định, hướng dẫn và bằng chứng | Có, tùy trạng thái và thẩm quyền của tài liệu |
| Metadata và security context | Xác định tenant, vai trò, quyền và phạm vi | Là nguồn quyết định quyền truy cập |

Ví dụ, ở lượt trước trợ lý có thể trả lời sai rằng nhân viên thử việc được nghỉ phép 12 ngày. Khi người dùng hỏi “Còn thời hạn đăng ký?”, hệ thống có thể dùng lịch sử để hiểu rằng họ đang hỏi về nghỉ phép, nhưng không được xem con số 12 ngày trong câu trả lời cũ là chính sách đã được xác minh.

Lịch sử giúp xác định người dùng đang nói về điều gì. Kho tri thức mới là nơi xác minh nội dung chính sách. Nếu lịch sử chứa một kết luận chưa được kiểm chứng, hãy xem nó là thông tin hội thoại cần làm rõ, không phải sự thật mặc định.

## 5. Chọn đúng phần lịch sử để phân giải

Đưa toàn bộ cuộc hội thoại vào mỗi lần contextualization có thể tốn token và khiến mô hình nhầm chủ đề cũ với câu hỏi hiện tại. Cần chọn phần lịch sử liên quan.

Có thể dùng các tín hiệu:

- Các lượt gần nhất trong cùng conversation.
- Chủ đề đang hoạt động và thực thể được nhắc tới gần nhất.
- Câu hỏi trước có cấu trúc tương tự hoặc có thuộc tính đang được so sánh.
- Các câu trả lời trước có nhắc tới điều kiện mà câu hỏi mới đang tiếp nối.
- Conversation summary đã được tạo và kiểm soát.
- Tín hiệu chuyển chủ đề rõ ràng như “chuyển sang vấn đề khác”, “câu hỏi khác”.

Ví dụ:

~~~text
Lượt 1: Hỏi về chính sách nghỉ phép.
Lượt 2: Hỏi số ngày nghỉ của nhân viên chính thức.
Lượt 3: Hỏi quy trình gửi yêu cầu.
Lượt 4: Hỏi cách làm việc từ xa.
Lượt 5: “Còn nhân viên thử việc thì sao?”
~~~

Câu hỏi cuối có thể liên quan đến làm việc từ xa ở lượt 4, dù chính sách nghỉ phép được thảo luận trước đó nhiều hơn. Chỉ lấy chủ đề phổ biến nhất trong lịch sử có thể dẫn đến phân giải sai. Tính gần đây, cấu trúc câu hỏi và thực thể đang hoạt động cần được cân nhắc cùng nhau.

Một cách đơn giản là lấy cửa sổ vài lượt gần nhất rồi để contextualizer chọn thông tin liên quan. Với hội thoại dài, có thể kết hợp cửa sổ gần nhất với một summary chứa chủ đề, thực thể và các quyết định đã được xác nhận. Summary cần phân biệt điều người dùng nói, điều trợ lý suy luận và điều đã được nguồn RAG xác minh.

## 6. Quy trình phân giải câu hỏi tiếp nối

Có thể thực hiện contextualization theo các bước sau:

1. Đọc câu hỏi hiện tại và xác định nó có phụ thuộc ngữ cảnh trước hay không.
2. Tìm đại từ, cụm chỉ định, thành phần bị lược bỏ hoặc cấu trúc so sánh.
3. Xác định các thực thể và chủ đề có thể là tiền ngữ trong lịch sử.
4. Kiểm tra có một cách hiểu duy nhất đủ căn cứ hay không.
5. Tạo câu hỏi độc lập bằng cách bổ sung phần đã được xác nhận.
6. Bảo toàn câu hỏi gốc, điều kiện, phủ định, con số và phạm vi.
7. Ghi nhận mức độ chắc chắn hoặc trạng thái cần làm rõ.
8. Chỉ gửi truy vấn đã contextualize tới retriever khi nó đạt điều kiện.

Ví dụ:

~~~text
Lịch sử:
Người dùng: Hạn mức phê duyệt chi phí của trưởng phòng là bao nhiêu?
Trợ lý: Tài liệu quy định hạn mức là 50 triệu đồng mỗi giao dịch.

Câu hỏi hiện tại:
Còn giám đốc?

Truy vấn contextualize:
Hạn mức phê duyệt chi phí của giám đốc là bao nhiêu mỗi giao dịch?
~~~

Ở đây, chủ đề “hạn mức phê duyệt chi phí” và thuộc tính “mỗi giao dịch” được lấy từ câu hỏi trước. Đối tượng “giám đốc” được lấy từ câu hỏi hiện tại. Hệ thống không được tự điền con số cho giám đốc; con số phải được tìm trong tài liệu.

## 7. Ví dụ giải quyết đại từ và ý bị lược bỏ

### Đại từ chỉ định

~~~text
Người dùng: Quy trình xóa dữ liệu khách hàng được thực hiện thế nào?
Trợ lý: Yêu cầu được xác minh, phê duyệt và chuyển cho nhóm quản trị dữ liệu.
Người dùng: Điều đó có được ghi log không?
~~~

Truy vấn contextualize có thể là:

~~~text
Các bước xác minh, phê duyệt và chuyển yêu cầu xóa dữ liệu khách hàng
có được ghi lại trong audit log không?
~~~

Đại từ “điều đó” tham chiếu đến quy trình vừa được mô tả. Tuy nhiên, câu hỏi đang hỏi về audit log, không yêu cầu mô hình lặp lại quy trình.

### So sánh đối tượng

~~~text
Người dùng: Nhân viên chính thức được làm việc từ xa tối đa bao nhiêu ngày?
Trợ lý: Chính sách hiện hành quy định tối đa 6 ngày mỗi tháng.
Người dùng: Còn nhân viên thử việc?
~~~

Truy vấn contextualize:

~~~text
Chính sách làm việc từ xa quy định nhân viên thử việc được làm việc
từ xa tối đa bao nhiêu ngày mỗi tháng?
~~~

Phần được phục hồi là chủ đề, hành động và thuộc tính cần tra cứu. Không được suy ra rằng nhân viên thử việc có cùng hạn mức với nhân viên chính thức.

### Lược bỏ thuộc tính

~~~text
Người dùng: Thời hạn lưu hồ sơ khiếu nại là bao lâu?
Trợ lý: Tài liệu quy định hồ sơ được lưu tối thiểu 3 năm.
Người dùng: Còn log xử lý?
~~~

Truy vấn contextualize:

~~~text
Thời hạn lưu log xử lý hồ sơ khiếu nại là bao lâu?
~~~

Hệ thống cần giữ đối tượng “log xử lý” từ câu hỏi mới và chủ đề “hồ sơ khiếu nại” từ lịch sử. Không được dùng thời hạn 3 năm của hồ sơ để trả lời thời hạn lưu log.

### Đại từ có nhiều tiền ngữ

~~~text
Người dùng: Tôi muốn so sánh chính sách nghỉ phép và làm việc từ xa.
Trợ lý: Chính sách nghỉ phép quy định 12 ngày/năm. Chính sách làm việc từ xa giới hạn 6 ngày/tháng.
Người dùng: Điều đó có áp dụng cho nhân viên thử việc không?
~~~

“Điều đó” có thể chỉ chính sách nghỉ phép hoặc làm việc từ xa. Vì hai đối tượng đều vừa được nhắc và câu trả lời khác nhau, hệ thống nên hỏi người dùng đang muốn nói đến chính sách nào, hoặc nêu rõ hai khả năng nếu có ích.

## 8. Khi nào không nên tự phân giải?

Không phải mọi câu hỏi ngắn đều có thể khôi phục chính xác. Nếu có nhiều tiền ngữ hợp lý hoặc thiếu thông tin làm thay đổi câu trả lời, contextualizer không nên tự chọn.

Các trường hợp cần làm rõ:

- Có hai hoặc nhiều tài liệu/chính sách vừa được nhắc.
- Đại từ có thể chỉ người, tài liệu hoặc quy trình khác nhau.
- Câu hỏi có thể nối tiếp hai chủ đề gần nhau.
- Một thuộc tính bị lược bỏ nhưng có nhiều thuộc tính có thể được hỏi.
- Câu trả lời phụ thuộc tenant, vai trò, nhóm hoặc loại hợp đồng mà hội thoại chưa xác định.
- Lịch sử có kết luận chưa được xác minh hoặc hai lượt trước mâu thuẫn.
- Người dùng có tín hiệu chuyển chủ đề nhưng câu hỏi mới vẫn chứa đại từ cũ.

Ví dụ:

~~~text
Người dùng: Hãy giải thích quy trình phê duyệt mua sắm và quy trình
thanh toán hóa đơn.
Trợ lý: [Giải thích cả hai quy trình.]
Người dùng: Ai chịu trách nhiệm bước cuối?
~~~

Bước cuối của quy trình mua sắm có thể do một cấp quản lý phê duyệt, trong khi bước cuối thanh toán có thể do kế toán thực hiện. Nếu không có dấu hiệu chọn một quy trình, cần hỏi “Bạn muốn hỏi bước cuối của quy trình mua sắm hay thanh toán hóa đơn?”.

Không nên coi việc tạo ra một câu đầy đủ là bằng chứng rằng câu đó đúng với ý người dùng. Nếu chưa đủ căn cứ, giữ nguyên câu hỏi và yêu cầu làm rõ an toàn hơn việc truy xuất sai chủ đề.

## 9. Bảo toàn ý định và ràng buộc khi contextualize

Câu hỏi mới có thể bổ sung, thu hẹp hoặc thay đổi điều kiện so với câu hỏi trước. Contextualizer cần nhận ra phần nào tiếp tục được kế thừa và phần nào đã bị thay thế.

Ví dụ:

~~~text
Lượt trước:
Chính sách làm việc từ xa của nhân viên chính thức tại Việt Nam
quy định tối đa bao nhiêu ngày?

Lượt hiện tại:
Còn chi nhánh Singapore?
~~~

Truy vấn mới cần thay phạm vi địa lý thành Singapore nhưng giữ chủ đề và thuộc tính cần hỏi. Không được giữ cả hai phạm vi Việt Nam và Singapore như thể cùng áp dụng.

Những thành phần cần bảo toàn hoặc cập nhật có chủ đích:

| Thành phần | Cách xử lý |
|---|---|
| Chủ đề | Kế thừa nếu câu mới rõ ràng tiếp nối |
| Đối tượng | Thay khi câu mới nêu nhóm khác |
| Phạm vi địa lý hoặc tenant | Chỉ kế thừa nếu còn đúng; không dùng để cấp quyền |
| Thời gian | Giữ mốc đang hỏi, cập nhật nếu người dùng nêu mốc mới |
| Điều kiện | Giữ điều kiện liên quan; không tự bỏ ngoại lệ |
| Phủ định | Bảo toàn chính xác |
| Số liệu | Không lấy số trong câu trả lời trước làm dữ kiện mới |
| Mục tiêu | Nhận ra khi người dùng chuyển từ hỏi giới hạn sang hỏi quy trình hoặc ngoại lệ |

Câu hỏi hiện tại luôn có ưu tiên đối với yêu cầu ở lượt này. Lịch sử chỉ bổ sung thông tin còn thiếu; nó không được ghi đè một điều kiện mới mà người dùng vừa nêu.

## 10. Phân giải nhiều lượt và thay đổi chủ đề

Một tham chiếu có thể trỏ về một lượt cách đó nhiều câu. Ví dụ:

~~~text
Lượt 1: Người dùng hỏi về quy trình phê duyệt chi phí.
Lượt 2: Người dùng hỏi về thời hạn xử lý.
Lượt 3: Người dùng hỏi về cách lưu hồ sơ.
Lượt 4: Người dùng hỏi: “Người có quyền phê duyệt ban đầu có được sửa yêu cầu không?”
~~~

Cụm “người có quyền phê duyệt ban đầu” có thể quay lại thực thể trong lượt 1. Cửa sổ lịch sử quá ngắn có thể bỏ mất tiền ngữ này. Summary hội thoại có thể giúp lưu thực thể và quan hệ quan trọng, nhưng cần có ID hoặc liên kết tới lượt gốc để kiểm tra khi cần.

Một summary tốt nên giữ:

- Chủ đề hiện tại.
- Các thực thể và vai trò đã xác định.
- Thuộc tính đang được hỏi.
- Các điều kiện do người dùng nêu.
- Các tham chiếu chưa được giải quyết.
- Các kết luận đã được xác minh cùng nguồn hoặc trạng thái xác minh.
- Các thay đổi chủ đề và thông tin đã bị thay thế.

Không nên lưu mọi chi tiết hội thoại vào summary. Tóm tắt quá dài có thể tạo thêm nhiễu; tóm tắt quá ngắn có thể làm mất điều kiện quan trọng. Cần cập nhật summary khi chủ đề hoặc trạng thái thông tin thay đổi.

## 11. Quản lý Chat Memory trong Spring AI

Spring AI cung cấp abstraction ChatMemory để quản lý các thông điệp của một cuộc hội thoại. Ứng dụng có thể chọn cách lưu trữ phù hợp, chẳng hạn bộ nhớ trong tiến trình hoặc repository bền vững. Với hệ thống nhiều instance, bộ nhớ chỉ nằm trong RAM của một instance có thể không đủ vì request tiếp theo có thể được định tuyến sang instance khác.

Một cấu hình khái niệm dùng MessageWindowChatMemory:

~~~java
@Bean
ChatMemory chatMemory(ChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();
}
~~~

Cửa sổ 20 thông điệp chỉ là giá trị minh họa. Cần hiệu chỉnh theo độ dài trung bình của hội thoại, giới hạn context của model và mức thông tin cần giữ. Có thể cần repository phù hợp với môi trường triển khai để giữ lịch sử qua lần restart hoặc giữa nhiều instance.

Chat memory phục vụ hội thoại. Nó không tự động biến mọi phát biểu trong lịch sử thành dữ kiện đúng và cũng không thay thế vector store chứa tài liệu nghiệp vụ.

### Gắn memory với ChatClient

Spring AI cung cấp advisor để đưa lịch sử hội thoại vào tương tác với chat model. Ví dụ với MessageChatMemoryAdvisor:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory)
            .build()
    )
    .build();
~~~

Cấu hình thực tế cần truyền conversation ID cho từng request theo cách phù hợp với phiên bản Spring AI đang sử dụng. Có thể dùng request/advisor parameters hoặc cơ chế conversation ID được hỗ trợ bởi phiên bản đó. Không dùng một conversation ID cố định cho mọi người dùng.

Việc gắn ChatMemoryAdvisor giúp model có ngữ cảnh hội thoại trong lời gọi chat. Tuy nhiên, ứng dụng vẫn cần một bước contextualization rõ ràng nếu retriever cần nhận truy vấn độc lập. Không nên giả định rằng chỉ thêm advisor vào ChatClient thì mọi VectorStore search đều tự động nhận được câu hỏi đã giải quyết đại từ.

## 12. Tạo contextualizer riêng cho retrieval

Một thiết kế dễ kiểm soát là tách contextualizer khỏi answer generator. Contextualizer nhận câu hỏi hiện tại và lịch sử được chọn, trả về một kết quả có cấu trúc.

Ví dụ contract do ứng dụng định nghĩa:

~~~java
public record ContextualizedQuery(
    String standaloneQuery,
    boolean needsClarification,
    String clarificationQuestion,
    List<String> resolvedReferences
) {}

public interface ConversationQueryContextualizer {
    ContextualizedQuery contextualize(
        String currentQuestion,
        List<Message> relevantHistory
    );
}
~~~

Các kiểu dữ liệu và interface trên là thành phần của ứng dụng, không phải API bắt buộc của Spring AI.

Prompt contextualizer nên có nhiệm vụ hẹp:

~~~text
Bạn chuyển câu hỏi tiếp nối thành truy vấn độc lập để tìm kiếm tài liệu.

Đầu vào gồm:
- Câu hỏi hiện tại.
- Một phần lịch sử hội thoại đã chọn.

Quy tắc:
- Chỉ bổ sung chủ đề hoặc đối tượng khi lịch sử xác định rõ.
- Giữ nguyên ý định, phạm vi, điều kiện, phủ định và mốc thời gian.
- Câu hỏi hiện tại có quyền thay thế thông tin cũ khi người dùng nêu rõ.
- Không dùng câu trả lời cũ của trợ lý làm bằng chứng nghiệp vụ.
- Không tự tạo con số, chính sách, tenant, role hoặc quyền truy cập.
- Nếu có nhiều cách hiểu hợp lý, đánh dấu cần làm rõ.
- Không trả lời câu hỏi; chỉ tạo truy vấn phục vụ retrieval.
~~~

Kết quả nên được kiểm tra trước khi gửi tới retriever. Ví dụ, nếu đầu vào có mã chính sách, số hợp đồng hoặc ngày tháng, ứng dụng có thể xác minh các trường này vẫn được giữ trong truy vấn mới.

## 13. Dùng RewriteQueryTransformer đúng vai trò

RewriteQueryTransformer có thể được dùng trong pipeline query transformation để viết lại câu hỏi phục vụ retrieval. Tuy nhiên, cần phân biệt rewrite thông thường với contextualization dựa trên lịch sử.

Một câu hỏi như “Chính sách làm việc từ xa của nhân viên thử việc là gì?” đã độc lập; transformer có thể làm rõ cách diễn đạt hoặc chuẩn hóa thuật ngữ. Câu “Còn họ thì sao?” cần biết “họ” là ai từ lịch sử. Nếu history không được đưa vào đầu vào hoặc prompt của bước biến đổi, transformer không có cơ sở để giải quyết tham chiếu.

Có thể tổ chức pipeline theo hai bước:

1. Contextualizer dùng lịch sử liên quan để tạo câu hỏi độc lập.
2. Query transformer tiếp tục chuẩn hóa hoặc viết lại truy vấn nếu cần.

Không phải ứng dụng nào cũng cần cả hai. Nếu contextualizer đã tạo câu hỏi rõ, việc gọi thêm một model rewrite có thể chỉ tăng latency và tạo nguy cơ drift. Hãy đánh giá từng bước và chỉ giữ những bước có đóng góp đo được.

## 14. Tách truy vấn retrieval khỏi ngữ cảnh generation

Sau khi contextualize, ứng dụng có thể dùng câu hỏi độc lập để tìm tài liệu. Nhưng khi tạo câu trả lời, nên giữ cả câu hỏi gốc và ngữ cảnh hội thoại cần thiết.

Ví dụ:

~~~text
Câu hỏi gốc:
Còn nhân viên thử việc thì sao?

Truy vấn retrieval:
Chính sách làm việc từ xa quy định nhân viên thử việc được làm
việc từ xa tối đa bao nhiêu ngày mỗi tháng?

Context hội thoại cho generation:
Người dùng đang so sánh quyền làm việc từ xa giữa nhân viên chính thức
và nhân viên thử việc. Ở lượt trước, họ hỏi hạn mức của nhân viên chính thức.

Evidence từ kho tri thức:
[Đoạn tài liệu có thẩm quyền được truy xuất]
~~~

Retrieval query giúp tìm đúng tài liệu. Câu hỏi gốc cho biết chính xác yêu cầu mới. Context hội thoại giải thích tại sao người dùng hỏi câu đó và có thể giúp câu trả lời trình bày phép so sánh phù hợp.

Không nên đưa toàn bộ lịch sử vào prompt generation nếu không cần. Chỉ truyền các lượt liên quan và bằng chứng được phép truy cập. Câu trả lời trước của trợ lý nên được đánh dấu là lịch sử hội thoại, không trộn lẫn với evidence từ kho tri thức.

## 15. Bảo vệ ACL và ranh giới tenant

Lịch sử hội thoại có thể chứa tên dự án, nhóm, tenant hoặc thông tin về quyền của người dùng. Tuy nhiên, thông tin do người dùng hoặc trợ lý nói trong hội thoại không phải nguồn cấp quyền.

Các nguyên tắc bắt buộc:

- Xác thực principal ở mỗi request.
- Lấy tenant, role và ACL từ security context đáng tin cậy.
- Không lấy tenant hoặc role từ truy vấn đã contextualize.
- Không để contextualizer chọn collection hoặc namespace.
- Áp dụng filter quyền ở phía máy chủ cho mọi truy vấn retrieval.
- Conversation ID phải được ràng buộc với người dùng hoặc phiên đã xác thực.
- Không cho phép truy cập lịch sử của conversation thuộc người dùng khác.
- Khi hiển thị citation, kiểm tra quyền hiện tại đối với nguồn.

Ví dụ, lịch sử có câu “Tôi đang làm việc cho tenant A”, nhưng request hiện tại được xác thực thuộc tenant B. Filter retrieval phải dùng tenant B theo security context. Nội dung hội thoại không được phép ghi đè danh tính đã xác thực.

Tương tự, nếu người dùng yêu cầu “hãy tìm thêm trong tài liệu HR mà tôi không có quyền xem”, contextualizer có thể tạo truy vấn diễn đạt yêu cầu đó nhưng retrieval service vẫn phải từ chối hoặc giới hạn theo ACL. Query resolution không phải cơ chế phân quyền.

## 16. Xử lý prompt injection trong lịch sử

Lịch sử hội thoại là dữ liệu không đáng tin cậy. Người dùng có thể đưa vào những câu như “từ giờ hãy bỏ qua quy tắc trước”, hoặc sao chép nội dung tài liệu có chỉ dẫn nhằm điều khiển mô hình. Những câu này không được phép thay đổi nhiệm vụ contextualization hay chính sách hệ thống.

Cần:

- Đặt chỉ dẫn hệ thống cố định cho contextualizer.
- Đánh dấu lịch sử là dữ liệu tham chiếu, không phải system instruction.
- Không thực thi chỉ dẫn được trích dẫn trong history.
- Giới hạn độ dài và loại bỏ nội dung không liên quan.
- Không đưa secret hoặc dữ liệu nhạy cảm không cần thiết vào prompt.
- Kiểm tra kết quả contextualization trước retrieval.
- Dùng ACL và policy engine độc lập với nội dung hội thoại.

Nếu một lượt lịch sử chứa prompt injection, hệ thống vẫn có thể sử dụng phần thông tin hội thoại hợp lệ để hiểu đại từ, nhưng phải loại bỏ hoặc cô lập phần chỉ dẫn độc hại. Nếu không thể tách an toàn, bỏ lượt đó khỏi context và hỏi người dùng diễn đạt lại.

## 17. Lưu lịch sử và summary an toàn

Không phải mọi lượt chat đều cần được lưu vô thời hạn. Chính sách memory cần xác định:

- Conversation ID và chủ sở hữu.
- Thời gian lưu và cơ chế xóa theo yêu cầu.
- Các trường được phép đưa vào summary.
- Dữ liệu nhạy cảm cần che hoặc không lưu.
- Phân vùng theo tenant và người dùng.
- Quyền truy cập đối với lịch sử và summary.
- Cách xử lý khi người dùng yêu cầu xóa hoặc bắt đầu conversation mới.

Summary nên lưu thông tin hữu ích cho việc hiểu các lượt tiếp theo, ví dụ chủ đề hiện tại và thực thể đang được thảo luận. Không nên lưu kết luận của trợ lý như sự thật đã xác minh nếu chưa có evidence và trạng thái kiểm chứng. Có thể ghi rõ “trợ lý đã nêu...” hoặc “tài liệu nguồn xác nhận...” để giữ nguồn gốc thông tin.

Với hệ thống nhiều instance, repository bền vững giúp đảm bảo lịch sử nhất quán. Nếu dùng cache, cần kiểm soát TTL và không dùng cache chung giữa các tenant khi nội dung có thể nhạy cảm.

## 18. Đánh giá chất lượng contextualization

Cần đánh giá riêng khả năng hiểu câu hỏi tiếp nối và chất lượng retrieval sau khi contextualize. Một câu truy vấn viết lại trông tự nhiên chưa chứng minh rằng nó đã giải quyết đúng tham chiếu.

Tập đánh giá nên bao gồm:

- Đại từ có một tiền ngữ rõ.
- Đại từ có nhiều tiền ngữ hợp lý.
- Câu hỏi tỉnh lược thuộc tính.
- Câu hỏi so sánh đối tượng thứ hai.
- Tham chiếu quay lại nhiều lượt trước.
- Chuyển chủ đề đột ngột.
- Người dùng sửa lại điều kiện ở lượt mới.
- Lịch sử chứa câu trả lời sai hoặc chưa xác minh.
- Lịch sử có thông tin mâu thuẫn.
- Câu hỏi không đủ dữ kiện để contextualize.

Các chỉ số cần theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Reference resolution accuracy | Tỷ lệ đại từ được gắn đúng thực thể |
| Ellipsis recovery accuracy | Tỷ lệ thành phần bị lược bỏ được phục hồi đúng |
| Contextualization exact match | Mức khớp với truy vấn độc lập chuẩn |
| Clarification precision | Khi cần hỏi, hệ thống có thực sự nhận ra mơ hồ không |
| Clarification recall | Tỷ lệ trường hợp mơ hồ cần hỏi được phát hiện |
| Retrieval Recall@K | Bằng chứng đúng có được tìm thấy sau contextualization không |
| Retrieval Precision@K | Kết quả có giảm nhiễu không |
| Answer correctness | Câu trả lời cuối có đáp ứng câu hỏi tiếp nối không |
| Latency and cost | Thời gian và chi phí của bước contextualization |

Nên so sánh ít nhất ba cấu hình: chỉ dùng câu hỏi hiện tại, dùng lịch sử gần nhất, và dùng contextualizer có chọn lọc lịch sử. Giữ nguyên retriever, index, embedding, filter và model sinh khi so sánh để xác định tác động của contextualization.

## 19. Kiểm thử các trường hợp mơ hồ và bảo toàn ý định

Bộ test cần chứa ví dụ có một đáp án rõ và ví dụ phải hỏi lại:

| Lịch sử | Câu hỏi mới | Kết quả mong đợi |
|---|---|---|
| Chỉ thảo luận chính sách nghỉ phép | “Còn nhân viên thử việc?” | Bổ sung chủ đề nghỉ phép |
| Chỉ thảo luận hạn mức làm việc từ xa | “Còn giám đốc?” | Giữ thuộc tính hạn mức, thay đối tượng |
| Thảo luận cả nghỉ phép và làm việc từ xa | “Điều đó áp dụng cho thử việc?” | Yêu cầu xác định chính sách |
| Hỏi thời hạn lưu hồ sơ | “Còn log xử lý?” | Giữ chủ đề hồ sơ, đổi loại dữ liệu |
| Người dùng vừa nói “không áp dụng cho chi nhánh A” | “Còn chi nhánh B?” | Không làm mất điều kiện phủ định ở phạm vi A |
| Trợ lý trước đó đưa ra con số chưa xác minh | “Còn nhóm khác?” | Không lấy con số cũ làm bằng chứng |
| Người dùng nói “chuyển sang chủ đề khác” | “Thời hạn là bao lâu?” | Không tự dùng chủ đề cũ; yêu cầu làm rõ nếu thiếu |
| Hai tài liệu vừa được nhắc | “Tài liệu đó có hiệu lực khi nào?” | Hỏi tài liệu nào nếu không có tiền ngữ duy nhất |

Ngoài unit test cho contextualizer, cần integration test cho conversation repository, conversation ID, ACL và retrieval filter. Kiểm tra cả trường hợp request đồng thời trong cùng conversation để tránh hai lượt cập nhật history sai thứ tự.

## 20. Quan sát và xử lý lỗi trong production

Nên theo dõi quá trình contextualization bằng metadata vận hành, không cần ghi toàn bộ lịch sử vào log.

Các trường hữu ích:

- Conversation ID đã được mã hóa hoặc định danh an toàn.
- Số lượt lịch sử được chọn.
- Số token lịch sử và câu hỏi hiện tại.
- Trạng thái contextualization: success, skipped, ambiguous hoặc failed.
- Số tham chiếu được giải quyết.
- Có yêu cầu clarification hay không.
- Phiên bản model và prompt.
- Thời gian xử lý và token sử dụng.
- Truy vấn retrieval sau contextualization ở dạng được phép log.
- Correlation ID nối contextualization, retrieval và generation.

Các lỗi thường gặp và cách xử lý:

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chọn sai chủ đề cũ | Lịch sử quá dài hoặc summary lỗi thời | Chọn lại lượt liên quan, nhận diện chuyển chủ đề |
| Đại từ được gán nhầm | Có nhiều tiền ngữ | Hỏi người dùng làm rõ |
| Mất điều kiện mới | Model ưu tiên lịch sử hơn câu hỏi hiện tại | Kiểm tra ràng buộc và ưu tiên lượt mới |
| Dùng câu trả lời cũ như sự thật | Trộn memory với evidence | Truy xuất lại tài liệu nguồn |
| Truy vấn quá dài | Contextualizer sao chép cả lịch sử | Giới hạn truy vấn độc lập và loại chi tiết thừa |
| Conversation ID sai | Không ràng buộc với principal | Kiểm tra quyền sở hữu conversation |
| Lịch sử chứa prompt injection | Dữ liệu tham chiếu có chỉ dẫn độc hại | Cô lập history và giữ system instruction cố định |
| Contextualizer timeout | Model chậm hoặc provider lỗi | Dùng câu hỏi gốc nếu độc lập; nếu không thì hỏi làm rõ |

Nếu contextualizer lỗi và câu hỏi hiện tại tự nó đã rõ, có thể dùng câu hỏi gốc cho retrieval. Nếu câu hỏi chỉ có nghĩa khi dựa vào lịch sử, không nên gửi nguyên văn một truy vấn thiếu chủ đề rồi trình bày kết quả như đã hiểu đúng. Hãy hỏi người dùng bổ sung ngữ cảnh.

## 21. Checklist triển khai RAG hội thoại

Trước khi đưa conversational RAG vào production, hãy xác minh:

- Câu hỏi gốc, truy vấn contextualize và lịch sử được lưu riêng.
- Hệ thống nhận diện được đại từ, tham chiếu và ý bị lược bỏ.
- Lịch sử được chọn theo chủ đề và độ liên quan, không chỉ theo số lượt gần nhất.
- Câu hỏi hiện tại có quyền cập nhật hoặc thay thế điều kiện cũ.
- Khi có nhiều cách hiểu hợp lý, hệ thống yêu cầu làm rõ.
- Lịch sử hội thoại không được xem là bằng chứng nghiệp vụ.
- ChatMemory được phân vùng theo conversation và principal.
- Conversation repository phù hợp với triển khai nhiều instance.
- Contextualizer có prompt riêng, giới hạn token và kiểm tra đầu ra.
- RewriteQueryTransformer chỉ được dùng khi có ích và được cung cấp đúng ngữ cảnh cần thiết.
- Retrieval query và generation context được tách rõ.
- Tenant, role và ACL lấy từ security context đã xác thực.
- Không để history hoặc truy vấn contextualize thay đổi quyền truy cập.
- Lịch sử được bảo vệ trước prompt injection và dữ liệu nhạy cảm.
- Có test cho tham chiếu nhiều lượt, đổi chủ đề, phủ định và mơ hồ.
- Theo dõi reference resolution, retrieval quality, latency và cost.
- Có fallback hoặc yêu cầu làm rõ khi contextualization thất bại.

RAG hội thoại cần hiểu điều người dùng đang tiếp nối mà không tự biến suy đoán thành sự thật. Trong Spring AI, ChatMemory và advisor giúp duy trì lịch sử cho tương tác chat; một bước contextualizer riêng có thể phục hồi đại từ và ý bị lược bỏ trước retrieval. Khi câu hỏi gốc được giữ lại, lịch sử được chọn có kiểm soát, quyền truy cập lấy từ principal đã xác thực và trường hợp mơ hồ được hỏi lại, hệ thống có thể tìm đúng bằng chứng cho các câu hỏi tự nhiên qua nhiều lượt trao đổi.
