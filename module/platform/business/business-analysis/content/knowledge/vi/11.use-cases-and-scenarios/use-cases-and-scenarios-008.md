# Phân tích quyền thực hiện hành động và trách nhiệm phê duyệt

Một người có thể mở màn hình nhưng chưa có quyền thực hiện mọi hành động trên đó. Người được phép chuyển phiếu chưa chắc có thẩm quyền duyệt; người chịu trách nhiệm quản lý quy trình cũng không tự được quyết định thay cấp duyệt. BA cần làm rõ **ai được làm gì, trên đối tượng nào, khi điều kiện nào đạt và bằng chứng nào xác nhận kết quả**.

Trong module BUSINESS_ANALYSIS, phân tích quyền và trách nhiệm hỗ trợ use case, BPMN, quy tắc DMN, FRD, tiêu chí nghiệm thu và đối soát SQL. Bài này dùng tình huống phiếu đề nghị chi để tách quyền thao tác với thẩm quyền nghiệp vụ, đồng thời nhận diện những phần chưa có dữ kiện để tự quyết định.

Sau bài học, bạn có thể:

- Phân biệt quyền truy cập, quyền hành động, thẩm quyền phê duyệt và trách nhiệm vận hành.
- Xây ma trận hành động theo vai trò, đối tượng, trạng thái và điều kiện nghiệp vụ.
- Tách cấp duyệt, người giữ vai trò, người được giao và người thực sự quyết định.
- Làm rõ ngoại lệ, ủy quyền và dữ kiện thay đổi mà không tự tạo quyền.
- Thiết kế ca kiểm tra quyền cùng bằng chứng xác nhận hành vi được phép hoặc bị chặn.

## 1. Bốn lớp cần được phân tích riêng

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Truy cập/nhận biết | Ai được tiếp cận chức năng hoặc thông tin nào? | Người đề nghị có thể tra cứu phần nào của phiếu? |
| Thực hiện hành động | Ai được tạo, gửi, sửa, trả lại, chuyển hoặc ghi nhận một hành động? | Vai trò nào được trả phiếu thiếu chứng từ? |
| Thẩm quyền quyết định | Ai được đưa ra quyết định nghiệp vụ trong điều kiện cụ thể? | Trưởng bộ phận duyệt phiếu đủ điều kiện dưới ngưỡng |
| Trách nhiệm quản lý/vận hành | Ai bảo đảm công việc được tiếp nối, quy tắc được xác nhận hoặc sai lệch được xử lý? | Chủ quy trình xử lý câu hỏi về phạm vi; chủ dữ liệu xử lý nguồn vai trò thiếu |

Các lớp liên hệ nhưng không tương đương. Được xem phiếu không tự có nghĩa được sửa; được giao phiếu không tự chứng minh giao đúng thẩm quyền; có trách nhiệm quản lý không tự được duyệt mọi khoản.

### RACI không thay ma trận quyền

RACI mô tả ai thực hiện, chịu trách nhiệm cuối cùng, được tham vấn hoặc được thông tin với một công việc. Nó không tự mô tả mọi điều kiện cho phép thao tác trên từng phiếu.

Ví dụ, chủ quy trình có thể là A cho việc xác nhận định nghĩa chỉ số, trong khi giám đốc là cấp duyệt của phiếu từ ngưỡng. Không lấy chữ A trong một dòng RACI để tạo quyền duyệt ở một dòng nghiệp vụ khác.

### Quyền trên giao diện chưa chứng minh hành vi đúng

Ẩn nút không tự chứng minh mọi kênh đã chặn hành động. Hiện nút cũng chưa chứng minh người dùng có thẩm quyền với dữ kiện hiện tại. Đặc tả cần nêu hành vi được phép hoặc không được phép ở ranh giới phù hợp; nhóm thực hiện xác định cơ chế theo thiết kế và ràng buộc đã thống nhất.

## 2. Xác định hành động đủ cụ thể

Tên “quản lý phiếu” quá rộng để phân quyền. Cần tách theo mục đích và tác động:

- Tạo hoặc lưu dữ liệu ban đầu.
- Gửi phiếu để được tiếp nhận.
- Xem dữ liệu hoặc lịch sử trong phạm vi.
- Sửa dữ kiện trong trạng thái được phép.
- Đánh giá chứng từ đủ/thiếu.
- Trả lại để bổ sung.
- Xác định cấp và giao người nhận.
- Ghi nhận bắt đầu xử lý.
- Quyết định duyệt theo thẩm quyền.
- Chuyển lại, thu hồi, hủy hoặc xử lý sai lệch nếu được chọn vào phạm vi.
- Quản lý danh mục hoặc quy tắc nếu có quyết định tương ứng.

Danh sách này là hướng khảo sát, không tự cấp quyền hoặc xác nhận mọi hành động tồn tại. Chỉ đưa vào cam kết sau khi rõ nhu cầu, phạm vi và nguồn.

### Tách thao tác có tác động khác nhau

“Chuyển phiếu” có thể là gửi từ người đề nghị, giao tới cấp, chuyển lại do sai hoặc bàn giao sang thanh toán. Cần đặt tên theo ý nghĩa. “Duyệt” cũng cần biết là kiểm tra hồ sơ, chọn cấp, quyết định chấp thuận hay chỉ xác nhận đã xem.

Glossary và mô hình trạng thái giúp các bên dùng cùng nghĩa trước khi điền ma trận. Không phân quyền dựa trên tên nút nếu tên đó đang gộp nhiều hành vi.

## 3. Quyền phụ thuộc vai trò và bối cảnh

Một phát biểu quyền dùng được có thể theo cấu trúc:

> Vai trò **[ai]** được thực hiện **[hành động]** trên **[đối tượng/phạm vi]** khi **[trạng thái và điều kiện]**, theo **[nguồn/thẩm quyền]**, tạo **[kết quả và bằng chứng]**.

Những điều kiện cần khảo sát có thể gồm:

| Chiều điều kiện | Câu hỏi |
|---|---|
| Vai trò | Người đó giữ vai trò nào, từ nguồn nào? |
| Đối tượng | Phiếu nào, của bộ phận nào hoặc thuộc phạm vi trách nhiệm nào? |
| Trạng thái | Phiếu đang nháp, cần bổ sung, đã giao hay đã kết thúc theo định nghĩa nào? |
| Dữ kiện | Số tiền, chứng từ hoặc thuộc tính nào quyết định thẩm quyền? |
| Thời điểm | Vai trò/quy tắc áp dụng tại mốc nào, có khoảng hiệu lực không? |
| Quan hệ | Người thực hiện có quan hệ nào với người đề nghị hoặc đơn vị, nếu quy tắc yêu cầu? |
| Giao tiếp | Hành động đến từ kênh nào, có cùng điều kiện với kênh khác không? |

Không phải mọi chiều đều đã có quy tắc. Chẳng hạn, giới hạn bộ phận, tự duyệt hoặc quyền sửa sau gửi chưa được đề bài quy định. BA phải hỏi và ghi phần chưa biết, không tự thêm điều kiện theo kinh nghiệm nơi khác.

### Phân biệt người dùng cụ thể và vai trò

Nguồn cần cho biết ai đang giữ vai trò trong phạm vi và thời điểm. Một người có thể giữ nhiều vai trò; một vai trò có thể có nhiều người theo cơ cấu thực tế. Không mặc định chỉ có một người phù hợp nếu chưa xác nhận.

Khi cần định danh cá nhân nhận hoặc quyết định, không chỉ ghi “giám đốc” vào một ô rồi coi đã có đủ thông tin. Cấp nghiệp vụ và người cụ thể là hai lớp cần liên hệ rõ.

## 4. Tình huống giả lập phiếu đề nghị chi

### 4.1. Quy tắc bắt buộc

Dùng đúng dữ kiện:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc nếu đủ điều kiện. Phiếu 25 triệu thiếu chứng từ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số có phần thập phân để chuyển tiếp.

Bài chưa cung cấp danh mục chứng từ, vai trò kiểm tra, giới hạn theo bộ phận, người giữ vai trò, cách sửa/gửi lại, tự duyệt, chấp thuận/từ chối chi tiết hoặc ủy quyền. Những phần này phải được xác nhận nếu thuộc phạm vi; không tự tạo ngoại lệ.

### 4.2. Điều kiện đủ trước thẩm quyền

```text
Nhận dữ kiện phiếu
  → Kiểm tra số tiền
      Không nguyên dương: chưa chuyển duyệt
      Hợp lệ: kiểm tra chứng từ
          Thiếu: trả lại bổ sung, chưa chọn cấp
          Đủ: xác định cấp theo ngưỡng
              Dưới 20 triệu: trưởng bộ phận
              Từ 20 triệu: giám đốc
  → Xác định người nhận/thực hiện theo nguồn và quyền được xác nhận
```

Một người có chức danh giám đốc không làm phiếu thiếu chứng từ trở thành đủ điều kiện. Việc người đó có thể xem hoặc hỗ trợ xử lý câu hỏi là chủ đề khác; không đồng nghĩa được bỏ điều kiện chuyển duyệt trong tình huống.

Tương tự, một phiếu đủ hồ sơ không tự cho mọi người quyền quyết định. Cần đúng cấp, đúng người/vai trò và điều kiện phạm vi thực tế đã xác nhận.

## 5. Ma trận quyền cần nêu mức chắc chắn

Dùng ký hiệu làm việc:

- **Theo quy tắc:** có căn cứ rõ cho cấp nghiệp vụ trong bài.
- **Không áp dụng:** hành động hoặc cấp không đúng với điều kiện đang xét.
- **Cần xác nhận:** bài chưa có dữ kiện phân quyền; không coi là được phép hoặc đã bị cấm bởi một chính sách chưa tồn tại.

| Hành động/điều kiện | Người đề nghị | Vai trò kiểm tra/tiếp nhận | Trưởng bộ phận | Giám đốc |
|---|---|---|---|---|
| Tạo, gửi hoặc sửa phiếu | Cần xác nhận theo phạm vi và trạng thái | Cần xác nhận | Cần xác nhận nếu có vai trò đồng thời | Cần xác nhận nếu có vai trò đồng thời |
| Đánh giá đủ/thiếu chứng từ | Cần xác nhận trách nhiệm cung cấp | Cần xác nhận người kiểm tra và danh mục | Cần xác nhận nếu tham gia kiểm tra | Cần xác nhận nếu tham gia kiểm tra |
| Chọn cấp khi số tiền sai | Không áp dụng | Không áp dụng | Không áp dụng | Không áp dụng |
| Chọn cấp khi tiền hợp lệ nhưng thiếu chứng từ | Không áp dụng | Không áp dụng | Không áp dụng | Không áp dụng |
| Duyệt phiếu đủ điều kiện dưới 20 triệu | Không tự có thẩm quyền từ vai trò đề nghị | Không tự có thẩm quyền từ vai trò tiếp nhận | Theo quy tắc | Không đúng cấp theo quy tắc bài |
| Duyệt phiếu đủ điều kiện từ 20 triệu | Không tự có thẩm quyền từ vai trò đề nghị | Không tự có thẩm quyền từ vai trò tiếp nhận | Không đúng cấp theo quy tắc bài | Theo quy tắc |
| Xem, xuất hoặc đối soát dữ liệu | Cần xác nhận phạm vi | Cần xác nhận phạm vi | Cần xác nhận phạm vi | Cần xác nhận phạm vi |
| Sửa quy tắc phân cấp hoặc cấp quyền | Chưa có dữ kiện giao quyền | Chưa có dữ kiện giao quyền | Chưa có dữ kiện giao quyền | Chưa có dữ kiện giao quyền |

Bảng chủ ý không điền “được” cho các ô chưa có nguồn. Đây là kết quả phân tích ban đầu: cần làm rõ quyền hành động bên cạnh hai cấp duyệt đã biết.

Một người đồng thời là người đề nghị và trưởng bộ phận phải được xem theo vai trò, quan hệ và quy tắc tự duyệt nếu tổ chức có. Bài chưa quy định, nên không tự kết luận được hay không được tự duyệt. Phải hỏi đúng vai trò có thẩm quyền trước khi đặc tả.

### Không coi ma trận này là cấu hình sẵn sàng áp dụng

Để dùng triển khai, cần xác nhận từng hành động, phạm vi đối tượng, trạng thái, nguồn vai trò và kết quả khi điều kiện không đạt. Ma trận cấp nghiệp vụ không tự đủ cho mọi cấu hình quyền kỹ thuật.

## 6. Phân biệt bốn thông tin trong một lượt duyệt

| Thông tin | Ý nghĩa | Vì sao cần tách? |
|---|---|---|
| Cấp chuẩn | Vai trò đúng theo quy tắc và dữ kiện phiếu | Là chuẩn để kiểm tra phân cấp |
| Người giữ vai trò | Cá nhân có quan hệ với vai trò/phạm vi/hiệu lực | Nguồn nhân sự hoặc danh mục cần xác nhận |
| Người/cấp được giao | Kết quả giao thực tế của một lượt | Có thể sai so với chuẩn |
| Người thực hiện quyết định | Ai thực sự đưa ra quyết định và trong điều kiện nào | Giao đúng chưa tự chứng minh người quyết định đúng quyền |

Nếu chỉ lưu một trường “người duyệt”, có thể không biết nó chứa thông tin nào. Cần glossary, dữ liệu và sự kiện đủ rõ để kiểm tra. Mức lưu cụ thể phải phù hợp phạm vi và nguồn, không tự chốt mọi trường kỹ thuật từ bảng này.

### Ví dụ về sai lệch

Phiếu 20 triệu đủ chứng từ có cấp chuẩn giám đốc nhưng được giao trưởng bộ phận: đó là sai cấp giao. Nếu sau đó giám đốc quyết định, việc giao đầu vẫn sai theo chỉ số giao đầu. Ngược lại, giao đúng giám đốc nhưng một người khác thực hiện quyết định có thể là vấn đề quyền hành động cần kiểm tra riêng.

Không gộp hai hiện tượng vào một tỷ lệ mà không có định nghĩa. Chúng cần bằng chứng và cách xử lý có thể khác nhau.

## 7. Làm rõ ủy quyền, thay thế và quyền thay đổi dữ kiện

### 7.1. Không tự thêm ủy quyền vì người duyệt vắng mặt

Nếu có nhu cầu ủy quyền, cần hỏi:

- Có được phép không, căn cứ và người chấp thuận là ai?
- Vai trò nào được ủy cho vai trò/người nào, trong phạm vi gì?
- Khoảng hiệu lực, giới hạn và cách chấm dứt là gì?
- Hành động được thực hiện là thay mặt vai trò nào?
- Bằng chứng và cách tra lại kết quả ra sao?
- Ảnh hưởng đến chỉ số đúng cấp và quyền thực hiện được định nghĩa thế nào?

Bài hiện không cung cấp cơ chế đó. Không tự chọn người “gần nhất”, cấp trên hoặc người đang rảnh làm thay. Có thể ghi nhu cầu, tác động và câu hỏi chặn phần thực hiện.

### 7.2. Khi dữ kiện thay đổi

Nếu số tiền hoặc chứng từ được sửa sau kiểm tra, cần biết kết quả kiểm tra và cấp đã xác định còn hợp lệ không, ai có quyền sửa và bước nào cần đánh giá lại. Nguồn vai trò hoặc quy tắc có thể thay đổi theo thời gian cũng cần hiệu lực rõ.

Không mặc định được sửa mọi lúc hoặc khóa vĩnh viễn nếu chưa có quy tắc. Cần mô tả tình huống, hệ quả và người xác nhận. Phần chưa biết phải được quản lý trước khi thực hiện hành vi phụ thuộc.

### 7.3. Không đồng nhất quyền kỹ thuật và thẩm quyền nghiệp vụ

Một tài khoản có chức năng quản trị chưa tự có quyền phê duyệt nghiệp vụ. Nếu tổ chức có vai trò đặc biệt, phải có phạm vi và nguồn xác nhận. Không dùng quyền sửa dữ liệu hoặc cấu hình làm cách đi vòng một quy tắc phê duyệt chưa được thay đổi.

## 8. Đặc tả và nghiệm thu quyền bằng tình huống

Có thể dùng cấu trúc:

```text
Cho trước: vai trò, quan hệ với đối tượng, dữ kiện và trạng thái
Khi: người đó yêu cầu thực hiện hành động
Thì: kết quả được phép hoặc hành vi bị chặn theo nguồn đã xác nhận
Và: có bằng chứng phù hợp để đối chiếu kết quả
```

Không chỉ kiểm tra đường đi được phép. Cần các ca khác cấp, sai điều kiện, dữ kiện đổi hoặc chưa có nguồn quyền theo phạm vi đã xác nhận.

### Bộ ca cốt lõi của bài

| Ca | Điều kiện và hành động | Kết quả theo dữ kiện |
|---|---|---|
| AC1 | 0 đồng, đủ chứng từ, yêu cầu chọn cấp | Chưa chọn/giao cấp; số tiền không hợp lệ |
| AC2 | 19.999.999 đồng, đủ chứng từ | Cấp duyệt trưởng bộ phận |
| AC3 | 20.000.000 đồng, đủ chứng từ | Cấp duyệt giám đốc |
| AC4 | 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung; chưa chọn giám đốc |
| AC5 | 20.000.000,5 đồng, đủ chứng từ | Không nguyên; chưa chuyển duyệt, không làm tròn ngầm |
| AC6 | Người giữ vai trò trưởng bộ phận muốn duyệt phiếu 20 triệu đủ hồ sơ | Không đúng cấp theo quy tắc bài; không coi được giao nhầm là có thẩm quyền |
| AC7 | Người giữ vai trò giám đốc muốn duyệt phiếu dưới 20 triệu đủ hồ sơ | Không đúng cấp theo quy tắc bài; chưa có ngoại lệ cho mọi cấp cao hơn |

Dấu phẩy ở AC5 là dấu thập phân. Các ca về bộ phận, tự duyệt, ủy quyền, sửa/hủy hoặc xem dữ liệu cần quy tắc bổ sung được xác nhận trước khi tạo kết quả mong muốn. Không tự suy ra từ danh sách ca.

### Bằng chứng phù hợp

Có thể cần mã phiếu, hành động, vai trò/người thực hiện, dữ kiện tại thời điểm liên quan, nguồn hiệu lực và kết quả. Mức chi tiết ghi nhận phải được thống nhất theo nhu cầu nghiệm thu/đối soát, không phải một danh sách trường bắt buộc cho mọi hệ thống.

Kiểm tra nút có xuất hiện chỉ là một phần của tương tác. Phải xác nhận hành vi cuối và kết quả dữ liệu theo nguồn phù hợp, gồm việc không có quyết định/giao mới khi hành động không được phép.

## 9. Gắn trách nhiệm với chỉ số chờ và sai cấp

Định nghĩa làm việc của bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, tính theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu; giao lại hoặc bản ghi trùng không tự tạo phiếu mới.

Cần phân định ai xác nhận định nghĩa, ai sở hữu cấp chuẩn và dữ kiện, ai cung cấp giao đầu/bắt đầu, ai đối soát và ai xử lý sai lệch. Nhóm dữ liệu có thể viết SQL nhưng chưa tự có quyền đổi ngưỡng hoặc chọn mẫu số theo thuận tiện.

Tỷ lệ sai cấp giao không tự là tỷ lệ phê duyệt sai quyền. Để kiểm tra người thực sự quyết định, cần định nghĩa chỉ số và bằng chứng riêng nếu có nhu cầu. Chờ từ giao đến bắt đầu cũng chưa phản ánh toàn bộ độ trễ sau khi phải chuyển lại đúng cấp.

## 10. Thực hành: phân tích một ma trận quyền thiếu điều kiện

### Đề bài

Dùng dữ kiện ở phần 4. Tổ chức giả lập có người đề nghị, người tiếp nhận, trưởng bộ phận, giám đốc, chủ quy trình và quản trị ứng dụng. Sự tồn tại của vai trò không tự cấp mọi quyền; bài chưa cung cấp phân quyền cho sửa, xem, tự duyệt hoặc ủy quyền.

Bản nháp ghi:

| Mã | Phát biểu |
|---|---|
| P1 | Ai thấy nút duyệt đều có quyền duyệt phiếu |
| P2 | Tiếp nhận được chuyển việc nên cũng có thể phê duyệt thay |
| P3 | Giám đốc duyệt được mọi phiếu, kể cả dưới 20 triệu hoặc thiếu chứng từ |
| P4 | Trưởng bộ phận được giao phiếu đúng 20 triệu nên có thể duyệt |
| P5 | Quản trị ứng dụng có thể sửa dữ liệu nên mặc định có thẩm quyền quyết định nghiệp vụ |
| P6 | Nếu người đúng cấp vắng mặt, hệ thống tự chọn một người khác; chưa có quy tắc ủy quyền |
| P7 | Chủ quy trình là A cho xác nhận phép đo, vì vậy được duyệt thay mọi cấp |
| P8 | Chỉ cần lưu tên người duyệt hiện tại, không cần phân biệt cấp chuẩn, giao đầu và người quyết định |

Hãy thực hiện:

1. Chỉ ra các lớp bị trộn và phần sai quy tắc trong P1–P8.
2. Lập ma trận nhỏ cho điều kiện tiền sai, thiếu chứng từ, đủ điều kiện dưới ngưỡng và từ ngưỡng.
3. Nêu ít nhất sáu câu hỏi về quyền hành động mà đề bài chưa đủ dữ kiện trả lời.
4. Thiết kế ba ca được phép và ba ca bị chặn hoặc chưa thể kết luận, ghi rõ căn cứ.
5. Viết cách xử lý khi phát hiện giao sai cấp mà chưa có quyết định ủy quyền/chuyển lại chi tiết.
6. Nêu dữ liệu cần kiểm tra để phân biệt sai cấp giao với quyết định sai thẩm quyền.

### Tự đối chiếu: phát hiện và ma trận

P1 nhầm hiển thị với quyền thực hiện; P2 nhầm chuyển việc với quyết định. P3 trái hai điều kiện: phiếu dưới ngưỡng thuộc trưởng bộ phận, thiếu chứng từ chưa được chọn cấp. P4 lấy hành vi giao có thể sai làm căn cứ tạo thẩm quyền. P5 nhầm khả năng quản trị kỹ thuật với quyền nghiệp vụ. P6 tự tạo ủy quyền. P7 lấy trách nhiệm ở một kết quả làm quyền ở kết quả khác. P8 làm mất đơn vị và dấu vết cần đối soát.

Ma trận điều kiện có thể dùng:

| Nhóm phiếu | Kết quả kiểm tra/phân cấp | Cấp thực hiện duyệt theo bài |
|---|---|---|
| Số tiền không nguyên dương | Chưa chuyển duyệt | Chưa chọn cấp |
| Tiền hợp lệ nhưng thiếu chứng từ | Trả lại bổ sung | Chưa chọn cấp |
| Hợp lệ, đủ chứng từ, dưới 20 triệu | Đủ điều kiện | Trưởng bộ phận |
| Hợp lệ, đủ chứng từ, từ 20 triệu | Đủ điều kiện | Giám đốc |

Bảng chưa phân quyền chi tiết tạo/sửa/xem hoặc chọn người cụ thể. Các ô đó cần nguồn, không tự điền theo vị trí trong quy trình.

### Tự đối chiếu: câu hỏi còn mở

Có thể hỏi:

- Ai được tạo/gửi/sửa, trên phiếu nào và ở trạng thái nào?
- Ai kết luận đủ chứng từ theo danh mục nào?
- Người giữ vai trò được xác định từ nguồn, bộ phận và hiệu lực nào?
- Có quy tắc tự duyệt hoặc quan hệ giữa người đề nghị và người quyết định không?
- Có ủy quyền được phép không, ai chấp nhận và giới hạn là gì?
- Ai được trả lại, chuyển lại, thu hồi/hủy và điều kiện nào?
- Ai được xem lịch sử/xuất dữ liệu, trong phạm vi thông tin nào?
- Dữ kiện đổi sau chọn cấp thì ai làm gì và bước nào phải kiểm tra lại?

Những câu hỏi này không đồng nghĩa phải bổ sung mọi khả năng vào đợt hiện tại. Chọn theo nhu cầu và phạm vi, ghi nội dung còn thiếu ảnh hưởng phần thực hiện.

### Tự đối chiếu: ca và xử lý sai lệch

Ba ca đủ điều kiện có thể dùng các phiếu 10 triệu, 19.999.999 đồng và 20 triệu, đều đủ chứng từ: hai ca đầu thuộc trưởng bộ phận, ca cuối thuộc giám đốc. Đây là đúng **cấp** theo dữ kiện; quyền của cá nhân cụ thể vẫn cần nguồn vai trò.

Các ca bị chặn theo quy tắc có thể là chọn cấp cho 0 đồng; chọn giám đốc cho 25 triệu thiếu chứng từ; trưởng bộ phận quyết định phiếu đúng 20 triệu đủ hồ sơ. Ca một người tự duyệt hoặc người được nói là “được ủy quyền” chưa thể kết luận khi chưa có quy tắc và nguồn; phải đánh dấu cần xác nhận, không trộn với ca đã biết được phép.

Khi phát hiện giao sai, ghi cấp chuẩn, cấp giao thực tế và dữ kiện của phiếu; xác nhận trách nhiệm xử lý và cách chuyển lại theo nguồn có thẩm quyền. Không coi người nhận nhầm được quyền duyệt, không tự đưa phiếu sang một người khác theo mặc định chưa có quy tắc. Có thể tiếp tục phần đối soát/ghi nhận đã được phép trong khi làm rõ phần hành động bị chặn.

Dữ liệu cần kiểm tra gồm điều kiện phiếu đúng thời điểm, nguồn cấp/hiệu lực, lịch sử giao đầu, người nhận và người thực hiện quyết định cùng kết quả. Không đủ chỉ có tên hiện tại vì nó có thể đã được thay sau sự cố. Mức lưu cụ thể cần được xác nhận theo phạm vi và khả năng nguồn.

## 11. Kiểm tra trước khi bàn giao đặc tả quyền

- Mỗi hành động đã có nghĩa rõ, tránh dùng chung từ “xử lý” hoặc “duyệt” không định nghĩa chưa?
- Quyền truy cập, quyền thao tác, thẩm quyền nghiệp vụ và trách nhiệm quản lý có được tách không?
- Vai trò, đối tượng, trạng thái, dữ kiện và thời điểm áp dụng có đủ rõ không?
- Các điều kiện tiên quyết về tiền và chứng từ có được giữ trước phân cấp không?
- Cấp chuẩn, người giữ vai trò, người được giao và người quyết định có phân biệt không?
- Có quyền mặc định, ủy quyền hoặc ngoại lệ nào chưa có căn cứ không?
- Ca nghiệm thu có cả hành vi được phép, bị chặn và phần chưa đủ dữ kiện không?
- Bằng chứng và chỉ số có đúng đơn vị, nguồn và trách nhiệm đối soát không?
- Câu hỏi còn mở có người cần xác nhận cùng tác động trước công việc phụ thuộc không?

Phân tích quyền có ích khi người đọc xác định được đúng hành động cho một vai trò trong một tình huống cụ thể. Sự rõ ràng về nguồn, điều kiện và trách nhiệm giúp nhóm vừa thực hiện đúng quy tắc vừa nhận ra phần chưa đủ căn cứ để tự quyết định.