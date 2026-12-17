# Khảo sát nguyên nhân chậm duyệt từ phiếu mua hàng và nhật ký xử lý

## Mục tiêu của bài

Trong dự án phê duyệt mua hàng, nhiệm vụ đầu tiên của Business Analyst (BA) không phải chọn công cụ hay vẽ ngay quy trình mới. BA cần làm rõ việc gì đang xảy ra, ai chịu ảnh hưởng, điểm nào đã có bằng chứng và điểm nào mới là suy đoán.

Sau bài này, bạn có thể:

- Đọc phiếu mua hàng và nhật ký để lập đường cơ sở về thời gian chờ, sai cấp duyệt.
- Phỏng vấn người đề nghị, bộ phận mua hàng, trưởng bộ phận và giám đốc bằng câu hỏi gắn với từng phiếu.
- Tách dữ kiện, lời kể, giả thuyết và kết luận đã kiểm chứng.
- Bàn giao một hồ sơ khảo sát đủ căn cứ để tiếp tục mô hình hóa BPMN, phân tích chênh lệch, đặc tả quy tắc DMN và xây dựng ca nghiệm thu.

**Sản phẩm của bài:** bảng bằng chứng, kế hoạch phỏng vấn, danh sách giả thuyết cần kiểm chứng và bản phát biểu nhu cầu. Chưa cần vẽ toàn bộ BPMN, lập bảng DMN hay quyết định mua giải pháp.

## 1. Hiểu đúng tình huống trước khi đặt câu hỏi

### 1.1. Vấn đề và mục tiêu đã được cung cấp

Bộ phận mua hàng muốn:

1. Giảm ít nhất **30% thời gian chờ trung bình**.
2. Không chuyển sai cấp duyệt trong mẫu nghiệm thu.

Quy trình hiện tại được mô tả như sau:

> Nhân viên gửi phiếu → bộ phận mua hàng chọn cấp duyệt thủ công → người duyệt kiểm tra chứng từ → phiếu thiếu bị trả cho người đề nghị → bổ sung và gửi lại từ đầu.

Quy trình mục tiêu đưa việc kiểm tra chứng từ lên trước khi chọn cấp duyệt. Đây là định hướng đã cho của tình huống, nhưng **chưa phải bằng chứng rằng đổi thứ tự bước sẽ tự nó đạt mức giảm 30%**. Khảo sát phải tìm hiểu thời gian đang mất ở đâu để sau đó kiểm chứng tác dụng của thay đổi.

Trong bài, “thời gian chờ” được tính từ **lần gửi đầu đến quyết định cuối cùng**, bao gồm thời gian bổ sung chứng từ. Chỉ có hai mốc này thì chưa tách được thời gian nằm trong hàng đợi, thời gian người xử lý thao tác và thời gian người đề nghị bổ sung.

### 1.2. Các ràng buộc nghiệp vụ dùng làm chuẩn đối chiếu

| Thứ tự kiểm soát | Quy tắc phải giữ |
|---|---|
| 1. Kiểm tra số tiền | Số tiền phải có giá trị, là số nguyên và lớn hơn 0. Nếu không hợp lệ, dừng và yêu cầu sửa số tiền, kể cả khi đồng thời thiếu chứng từ. |
| 2. Kiểm tra chứng từ | Khi số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung; chưa chọn hoặc chuyển cấp duyệt. |
| 3. Xác định cấp duyệt | Phiếu đủ chứng từ và số tiền hợp lệ dưới 20.000.000 đồng thuộc trưởng bộ phận; từ đúng 20.000.000 đồng trở lên thuộc giám đốc. |
| 4. Kiểm soát người thực hiện | Người đề nghị không được tự duyệt. Nếu trùng vai trò, bộ phận mua hàng phải xử lý ủy quyền trước khi tiếp tục giao quyền duyệt. |

Quy tắc cho biết hệ thống và con người **phải làm gì**. Nhật ký mới cho biết một phiếu cụ thể **đã được làm gì**. Không coi việc có văn bản quy tắc là bằng chứng hệ thống hiện tại đã thực thi đúng.

Trong phạm vi khảo sát, cần hỏi thêm danh mục chứng từ bắt buộc, ai xác nhận “đủ”, cách ghi nhận ủy quyền và nơi lưu chính sách đang áp dụng. Dữ liệu đề bài chưa cung cấp những chi tiết đó; không tự đặt tên chứng từ hoặc giả định cơ chế ủy quyền.

## 2. Đọc bộ bằng chứng ban đầu

Dữ liệu sau là **giả lập** của giai đoạn trước thay đổi. Tất cả phiếu hoàn tất trong cùng ngày. Những phiếu thiếu chứng từ lúc đầu đều đã được bổ sung trước quyết định cuối.

“Cấp nhận đầu tiên” là nơi nhận đầu tiên **sau khi đủ chứng từ**, không phải bằng chứng về mọi lần luân chuyển trước đó.

| Phiếu | Số tiền (đồng) | Đủ chứng từ lần đầu | Gửi lần đầu | Quyết định cuối | Cấp nhận đầu tiên |
|---|---:|---|---|---|---|
| P01 | 19.999.999 | Có | 08h00 | 16h00 | Trưởng bộ phận |
| P02 | 20.000.000 | Có | 07h00 | 19h00 | Trưởng bộ phận |
| P03 | 20.000.001 | Có | 08h00 | 18h00 | Giám đốc |
| P04 | 12.000.000 | Không | 07h00 | 21h00 | Trưởng bộ phận |

Gán mã nguồn để không mất dấu khi đưa nhận định vào báo cáo:

- **E-01:** mô tả quy trình hiện tại trong đề bài.
- **E-02:** bốn dòng dữ liệu P01–P04.
- **E-03:** bộ quy tắc nghiệp vụ và định nghĩa cách đo ở trên.

Đây là mã dùng trong hồ sơ học tập, không phải mã sự kiện có sẵn trong hệ thống.

### 2.1. Làm sạch cách hiểu trước khi tính

Trước khi sử dụng một nhật ký thực tế, kiểm tra:

- Mã phiếu có duy nhất không? Một phiếu gửi lại có bị tính như phiếu mới không?
- Mốc gửi là lần gửi đầu hay lần gần nhất? “Quyết định” là quyết định cuối hay một lần trả bổ sung?
- Dữ liệu đang phản ánh trạng thái hiện tại hay lịch sử các lần chuyển?
- Ngày, múi giờ và đơn vị thời gian có nhất quán không?
- Có phiếu chưa hoàn tất bị loại khỏi mẫu không? Nếu có, phải báo số lượng và cách xử lý, không âm thầm bỏ đi.
- “Cấp nhận” là cấp được chọn, cấp thực tế nhận hay người thực tế bấm duyệt?

Ở bộ dữ liệu này, đề bài đã xác định cùng ngày và hai mốc đầu/cuối. Không tự thêm giờ nghỉ, lịch làm việc hoặc loại thời gian bổ sung ra khỏi phép tính.

### 2.2. Tính đường cơ sở có thể kiểm tra lại

```text
Thời gian của phiếu = giờ quyết định cuối - giờ gửi lần đầu

P01 = 16h00 - 08h00 = 8 giờ
P02 = 19h00 - 07h00 = 12 giờ
P03 = 18h00 - 08h00 = 10 giờ
P04 = 21h00 - 07h00 = 14 giờ

Tổng = 44 giờ
Trung bình = 44 / 4 = 11 giờ/phiếu
```

Đối chiếu với ngưỡng 20 triệu:

| Phiếu | Cấp đúng sau khi đủ chứng từ | Cấp ghi nhận | Đánh giá phần chọn cấp |
|---|---|---|---|
| P01 | Trưởng bộ phận | Trưởng bộ phận | Đúng |
| P02 | Giám đốc | Trưởng bộ phận | Sai |
| P03 | Giám đốc | Giám đốc | Đúng |
| P04 | Trưởng bộ phận | Trưởng bộ phận | Đúng sau khi bổ sung |

Trong mẫu, tỷ lệ sai cấp là **1/4 = 25%**, phiếu sai là P02. P04 thiếu chứng từ lần đầu nhưng không vì thế tự động được tính là sai cấp: đây là hai loại vấn đề khác nhau.

Mốc tham chiếu cho mục tiêu giảm 30% từ đường cơ sở này là:

```text
11 × (1 - 30%) = 7,7 giờ/phiếu
```

Mẫu sau thay đổi phải có định nghĩa đo nhất quán và được xem xét về tính tương đương. Con số 7,7 giờ là mục tiêu tính từ mẫu gốc, không phải lời hứa về kết quả triển khai.

## 3. Tách điều nhìn thấy khỏi điều đang đoán

### 3.1. Bốn loại thông tin

| Loại | Cách ghi | Ví dụ |
|---|---|---|
| Dữ kiện | Có nguồn và cách kiểm tra lại | Theo E-02, P04 kéo dài 14 giờ từ gửi lần đầu đến quyết định cuối. |
| Lời kể | Có người nói, thời điểm và phạm vi trải nghiệm | Mẫu cách ghi: “Người đề nghị cho biết thường không biết thiếu giấy tờ gì”; chưa có cuộc phỏng vấn thật trong dữ liệu này. |
| Giả thuyết | Một khả năng giải thích, cần phép kiểm chứng | Kiểm tra chứng từ muộn có thể tạo vòng làm lại và kéo dài thời gian. |
| Kết luận đã kiểm chứng | Có bằng chứng đủ cho phạm vi kết luận, đã xử lý thông tin trái chiều | Chỉ ghi sau khi có lịch sử trả bổ sung, thời điểm và xác nhận liên quan. Bộ dữ liệu hiện tại chưa đủ để chốt nguyên nhân gốc của độ chậm. |

Một lời kể có thể rất hữu ích mà chưa phản ánh toàn bộ thực tế. Không sửa lời kể thành “sự thật của quy trình” chỉ vì nhiều người đồng ý trong cuộc họp.

### 3.2. Những điều có thể và chưa thể kết luận

**Có thể kết luận từ dữ liệu đã cho:**

- P04 là phiếu mất nhiều thời gian nhất trong bốn phiếu và thiếu chứng từ ở lần gửi đầu.
- P02 được chuyển sai cấp tại đúng điểm biên 20 triệu đồng.
- Mô tả As-Is có bước chọn cấp thủ công và kiểm tra chứng từ tại người duyệt.
- Thời gian trung bình mẫu là 11 giờ, không phải thời gian thao tác chủ động trung bình.

**Chưa thể kết luận:**

- “P04 mất thêm đúng 6 giờ vì thiếu chứng từ.” Không có nhật ký để phân bổ 14 giờ vào từng đoạn; cũng không có một phiếu đối chứng tương đương.
- “Giám đốc là nút thắt.” P03 là phiếu duy nhất vào giám đốc trong mẫu; thiếu dữ liệu khối lượng, lịch xử lý và thời gian từng bước.
- “Nhân viên mua hàng không hiểu quy định.” P02 chứng minh việc chuyển sai, chưa chứng minh nguyên nhân. Có thể liên quan hướng dẫn, giao diện, cách đọc ngưỡng hoặc thao tác cụ thể.
- “Tự động hóa chắc chắn đạt mục tiêu.” Chưa đo đóng góp của từng nguyên nhân và chưa có kết quả thí điểm.

Không quy đổi toàn bộ 44 giờ thành chi phí nhân công. Khoảng thời gian từ gửi đến quyết định có thể chứa cả thời gian không ai thao tác.

## 4. Phỏng vấn theo phiếu, không chỉ hỏi cảm nhận chung

### 4.1. Chuẩn bị một cuộc khảo sát ngắn nhưng có trọng tâm

Trước buổi phỏng vấn, gửi mục tiêu, các mã phiếu sẽ trao đổi và danh sách bằng chứng cần xem. Trong bài thực hành, chỉ chuẩn bị kế hoạch và câu hỏi, không giả lập rằng đã liên hệ người thật.

Ưu tiên hai đường đi:

1. **P04:** lần theo vòng bổ sung để tìm nơi bắt đầu, kết thúc và trách nhiệm từng khoảng chờ.
2. **P02:** lần theo việc chọn cấp ở đúng ngưỡng để tìm cơ chế gây sai.

Sau đó dùng P01 và P03 làm trường hợp đối chiếu, tránh chỉ nghe các ca có vấn đề.

### 4.2. Câu hỏi cho từng vai trò

| Vai trò | Câu hỏi gắn với công việc thực tế | Bằng chứng cần xin xem |
|---|---|---|
| Người đề nghị | Với P04, trước khi gửi anh/chị dựa vào đâu để biết cần những chứng từ nào? Khi bị trả, thông báo nói rõ cần bổ sung gì? Khi nào anh/chị nhận được và gửi lại? | Phiếu lúc gửi đầu, danh sách tệp từng lần, thông báo trả, lần gửi lại |
| Bộ phận mua hàng | Với P02, ai chọn cấp và dựa trên màn hình hay tài liệu nào? Với P04, có kiểm tra chứng từ trước khi chuyển không? Phiếu gửi lại đi vào hàng chờ nào? | Lịch sử chuyển, người thao tác, hướng dẫn dùng lúc đó, bản ghi hàng chờ |
| Trưởng bộ phận | P02 xuất hiện trong hàng chờ ra sao? Anh/chị có thể duyệt phiếu đúng 20 triệu không? Khi thấy thiếu chứng từ thì thao tác nào được dùng và thông báo gửi cho ai? | Quyền thực tế, lịch sử nhận/trả/chuyển tiếp, dấu vết quyết định |
| Giám đốc | Với P03, thời gian nào là chờ nhận, chờ xem và xử lý? Khi nhận phiếu bị chuyển sai từ cấp khác, có nhận được lịch sử đầy đủ không? | Lịch sử nhận và quyết định, cách sắp hàng chờ, thông tin được hiển thị |

Hai cấp duyệt phải được khảo sát riêng về quyền và trải nghiệm. Không lấy lời kể của trưởng bộ phận thay cho xác nhận của giám đốc.

### 4.3. Mở rộng bằng câu hỏi trung lập

- “Anh/chị cho xem lần gần nhất việc này xảy ra được không?”
- “Mốc nào trong nhật ký tương ứng với lúc anh/chị nhận được thông báo?”
- “Có trường hợp nào phiếu đủ chứng từ vẫn phải đợi lâu không?”
- “Ai quyết định phiếu đã đủ chứng từ để đi tiếp?”
- “Nếu số tiền bằng 0 và đồng thời thiếu chứng từ, phản hồi đầu tiên phải là gì?”
- “Nếu người đề nghị cũng thuộc cấp có quyền duyệt, ai xử lý ủy quyền và ghi nhận ở đâu?”

Câu hỏi cuối kiểm tra việc hiểu thứ tự kiểm soát và phân tách trách nhiệm. Nó không có nghĩa mẫu P01–P04 đã có ca tự duyệt.

Tránh hỏi: “Có phải hệ thống cũ quá chậm nên cần mua hệ thống mới không?” Câu này gộp nguyên nhân và giải pháp vào một giả định, dễ khiến người trả lời chỉ xác nhận ý của người hỏi.

### 4.4. Cách xử lý khi lời kể mâu thuẫn nhật ký

Ví dụ minh họa: một người nói đã trả phiếu ngay nhưng nhật ký chỉ có thời điểm gửi thông báo muộn hơn. Chưa nên kết luận người đó nhớ sai hoặc nhật ký sai.

Cần phân biệt:

1. Thời điểm người xử lý chọn “trả bổ sung”.
2. Thời điểm hệ thống ghi nhận hoặc phát thông báo.
3. Thời điểm người đề nghị thực sự nhận và mở thông báo.

Ghi hai nguồn cạnh nhau, đánh dấu mâu thuẫn và yêu cầu bằng chứng phù hợp. Nếu chỉ có mốc thứ hai, báo cáo đúng giới hạn đó. Không tự điền các khoảng thời gian còn thiếu.

## 5. Bổ sung nhật ký để xác định nơi mất thời gian

Bảng hiện có đủ tính tổng thời gian nhưng chưa đủ định vị nguyên nhân. BA cần đề nghị dữ liệu chi tiết hơn, không nhất thiết phải đề nghị xây mới toàn bộ chức năng ghi log.

### 5.1. Dữ liệu tối thiểu cần đối chiếu

| Nhóm dữ liệu | Nội dung cần có | Dùng để trả lời |
|---|---|---|
| Định danh | Mã phiếu, mã sự kiện hoặc khóa phân biệt, lần gửi/phiên bản | Đây là sự kiện mới, lần gửi lại hay bản ghi trùng? |
| Thời điểm | Ngày giờ sự kiện, múi giờ; phân biệt thời điểm xảy ra và thời điểm ghi nhận nếu có | Phiếu nằm ở từng đoạn bao lâu? |
| Thay đổi trạng thái | Trạng thái trước/sau, hành động gửi, nhận, trả bổ sung, gửi lại, chuyển cấp, quyết định cuối | Vòng làm lại bắt đầu và kết thúc tại đâu? |
| Trách nhiệm | Vai trò/bộ phận đang giữ phiếu, cấp được chọn, người thực hiện khi cần kiểm tra quyền | Phiếu chờ bên nào, có sai cấp hoặc tự duyệt không? |
| Dữ kiện dùng quyết định | Số tiền và trạng thái chứng từ tại thời điểm hành động, phiên bản chính sách nếu có | Người xử lý đã thấy đầu vào và quy tắc nào? |
| Lý do và liên kết | Lý do trả, nội dung cần bổ sung, liên kết bằng chứng, người xác nhận đủ | Lần trả có thể tránh được không, người nhận có biết phải sửa gì không? |

Chỉ thu thập chi tiết cần cho khảo sát, phân quyền người xem và che thông tin nhạy cảm không liên quan. Nội dung chứng từ không cần được sao chép vào báo cáo nếu mã tham chiếu và kết quả kiểm tra đã đủ.

### 5.2. Phân đoạn thời gian mà không đếm hai lần

Khi có đủ sự kiện, chia trục thời gian của một phiếu thành các đoạn liên tiếp:

```text
Gửi lần đầu
  → tiếp nhận
  → trả bổ sung
  → gửi lại
  → xác nhận đủ chứng từ
  → chuyển đúng cấp
  → quyết định cuối
```

Đây là khung cần khảo sát, **không phải lịch sử đã biết của P04**. Một phiếu có thể có nhiều vòng bổ sung.

Mỗi đoạn cần có mốc đầu, mốc cuối và bên đang giữ trách nhiệm. Nếu chỉ biết phiếu ở hàng chờ giám đốc từ 10h đến 12h, có thể nói khoảng đó kéo dài hai giờ; chưa thể nói giám đốc đã làm việc hai giờ.

Tổng các đoạn không chồng lấn phải khớp khoảng từ lần gửi đầu đến quyết định cuối. Nếu không khớp, tìm mốc thiếu, bản ghi trùng hoặc sai cách hiểu trạng thái trước khi phân tích nguyên nhân.

## 6. Lập sổ giả thuyết thay vì chốt nguyên nhân sớm

| Mã | Giả thuyết | Căn cứ ban đầu | Kiểm chứng cần làm | Trạng thái hiện tại |
|---|---|---|---|---|
| H-01 | Kiểm tra chứng từ muộn tạo vòng làm lại và góp phần tăng chờ | E-01; P04 thiếu chứng từ lần đầu và mất 14 giờ | Dựng lịch sử P04; phân tách thời gian bổ sung và thời gian chờ ở các bên; so thêm các ca tương đương | Chưa kiểm chứng mức đóng góp |
| H-02 | Hướng dẫn hoặc thao tác chọn cấp xử lý sai dấu bằng ở ngưỡng | P02 đúng 20 triệu nhưng vào trưởng bộ phận | Xem chính sách được dùng, cách hiển thị và thao tác chọn; hỏi riêng các vai trò; kiểm tra dưới/bằng/trên ngưỡng | Chưa xác định cơ chế gây sai |
| H-03 | Phiếu gửi lại phải đi lại các bước đã hoàn thành nên tăng thời gian | Mô tả gửi lại từ đầu trong E-01 | Đối chiếu các bước thực sự lặp, thời gian và lý do cần lặp; kiểm tra lịch sử có được giữ lại không | Chưa lượng hóa |
| H-04 | Tần suất xem hàng chờ hoặc phân công vắng mặt góp phần tạo chờ | Đây là khả năng cần hỏi, chưa có dấu hiệu riêng trong mẫu | Thu thập thời điểm nhận, bắt đầu xử lý, quyết định và cách bàn giao khi vắng; xem cả trường hợp phản chứng | Chưa có bằng chứng trong mẫu |

Một giả thuyết tốt phải có cách phát hiện mình sai. Nếu H-01 dự đoán phần lớn thời gian P04 nằm ở bổ sung nhưng nhật ký cho thấy phần lớn nằm sau khi đã đủ chứng từ, cần điều chỉnh giả thuyết thay vì cố giữ kết luận ban đầu.

Phân biệt ba lớp:

- **Triệu chứng:** người đề nghị thấy phiếu mất nhiều thời gian.
- **Hiện tượng đã quan sát:** P04 mất 14 giờ; quy trình có vòng trả bổ sung.
- **Nguyên nhân và mức đóng góp:** cần thêm bằng chứng để biết vòng bổ sung, hàng chờ hay yếu tố nào tạo ra bao nhiêu thời gian.

Có thể dùng “5 lần hỏi vì sao”, nhưng mỗi câu trả lời vẫn phải gắn với nguồn. Chuỗi suy đoán dài không trở thành phân tích nguyên nhân gốc chỉ nhờ có nhiều lần hỏi.

## 7. Chuyển kết quả khảo sát thành nhu cầu có thể xác nhận

### 7.1. Phát biểu nhu cầu mẫu

> Người đề nghị và bộ phận mua hàng cần giảm thời gian từ lần gửi đầu đến quyết định cuối, đồng thời chuyển phiếu đúng cấp theo chính sách. Mẫu trước thay đổi có thời gian trung bình 11 giờ/phiếu và một phiếu chuyển sai cấp trên bốn phiếu. Cần làm rõ đóng góp của vòng bổ sung và các khoảng chờ để kiểm chứng mục tiêu giảm ít nhất 30%, không đánh đổi kiểm soát số tiền, chứng từ hoặc quyền duyệt.

Phát biểu này chưa chọn nhà cung cấp hay giải pháp. “Mua hệ thống mới” là một phương án có thể được xem xét sau, không phải nhu cầu nghiệp vụ.

### 7.2. Bảng chuyển tiếp cho các bước phân tích sau

| Mã nhu cầu/vấn đề | Nguồn | Điều cần xử lý hoặc làm rõ | Người/vai trò cần xác nhận | Trạng thái |
|---|---|---|---|---|
| NEED-01: giảm thời gian từ gửi đầu đến quyết định cuối | Mục tiêu dự án; E-02 | Cách đo, mẫu so sánh và phần thời gian có thể cải thiện | Đại diện bộ phận mua hàng và người có thẩm quyền chốt mục tiêu dự án | Mục tiêu đã cho; kế hoạch đo cần chốt |
| ISSUE-01: chuyển sai cấp tại điểm biên | E-02, E-03; P02 | Quy tắc từ đúng 20 triệu thuộc giám đốc; xác định cơ chế gây sai | Bộ phận mua hàng, trưởng bộ phận, giám đốc; chốt người sở hữu chính sách | Sai cấp đã thấy; nguyên nhân còn mở |
| NEED-02: bổ sung rõ ràng trước khi chọn cấp | E-01, E-03 | Tiêu chí “đủ”, cách trả và luồng gửi lại | Người đề nghị và bộ phận mua hàng; đối chiếu hai cấp duyệt | Ràng buộc đã cho; chi tiết vận hành còn mở |
| NEED-03: không tự duyệt | E-03 | Quy trình xác nhận ủy quyền và bằng chứng quyền thực tế | Bộ phận mua hàng và người có thẩm quyền về phân quyền | Chưa có dữ liệu kiểm thử trong mẫu |

Cột vai trò xác nhận là **kế hoạch cần thống nhất**, không phải thông tin đề bài đã bổ nhiệm người ký. Phân biệt người cung cấp thông tin với người có quyền quyết định khi có tranh chấp về chính sách hoặc mục tiêu.

Khi lập mô hình BPMN và DMN ở bước sau, giữ liên kết về các mã nguồn này. Không biến H-01 thành yêu cầu hệ thống đã được phê duyệt chỉ vì nó được ghi trong sổ giả thuyết.

## 8. Bài thực hành: lập hồ sơ khảo sát

### Đề bài

Dùng P01–P04 và các quy tắc trong bài, đóng vai BA chuẩn bị buổi khảo sát. Không tạo thêm các sự kiện như thể chúng đã xảy ra.

Nộp bốn phần:

1. **Bảng bằng chứng:** tính thời gian từng phiếu, trung bình, tỷ lệ sai cấp; ghi định nghĩa và giới hạn dữ liệu.
2. **Kế hoạch phỏng vấn:** có đủ người đề nghị, bộ phận mua hàng và hai cấp duyệt. Mỗi vai trò có ít nhất hai câu hỏi trung lập và loại bằng chứng cần đối chiếu.
3. **Sổ giả thuyết:** ít nhất ba giả thuyết; mỗi giả thuyết có căn cứ hoặc ghi rõ chưa có căn cứ, phép kiểm chứng và thông tin có thể khiến bạn bác bỏ nó.
4. **Bản tóm tắt một trang:** vấn đề, mục tiêu, phạm vi, người cần xác nhận, điều đã biết, điều còn thiếu và bước thu thập bằng chứng tiếp theo.

Thử phản biện ba câu sau:

- “Vì P04 thiếu chứng từ, toàn bộ 14 giờ của phiếu là do người đề nghị.”
- “P02 sai cấp nên chỉ cần đào tạo lại bộ phận mua hàng.”
- “Đưa kiểm tra chứng từ lên trước chắc chắn làm giảm ít nhất 30%.”

Với mỗi câu, chỉ rõ phần nào là dữ kiện, phần nào là suy luận và bằng chứng nào đang thiếu.

**Dừng tại đây và tự làm trước khi đọc phần đối chiếu.**

---

## 9. Tự đối chiếu

### 9.1. Kết quả định lượng tối thiểu

- P01: 8 giờ; P02: 12 giờ; P03: 10 giờ; P04: 14 giờ.
- Tổng 44 giờ; trung bình 11 giờ/phiếu.
- P02 sai cấp: đúng 20 triệu đồng phải thuộc giám đốc.
- Sai cấp trong mẫu: 1/4 = 25%.
- P04 được tính thời gian từ 07h00 đến 21h00, không đặt lại đồng hồ ở lần gửi bổ sung.
- Mốc trung bình tương ứng giảm 30% là 7,7 giờ/phiếu. Chưa có kết quả sau thay đổi trong phạm vi khảo sát này để kết luận đã đạt.

### 9.2. Cách phản biện ba nhận định

**Nhận định 1:** Dữ kiện là P04 thiếu chứng từ lần đầu và tổng thời gian 14 giờ. Chưa biết ai giữ phiếu ở từng đoạn. Cần lịch sử trả, nhận thông báo, bổ sung, gửi lại và xử lý sau bổ sung để phân bổ thời gian. Không quy toàn bộ cho người đề nghị.

**Nhận định 2:** P02 chứng minh một sai lệch so với chính sách, chưa chứng minh đào tạo là giải pháp đủ. Cần kiểm tra cách hướng dẫn ngưỡng, giao diện, khả năng chọn cấp, quyền thao tác và lịch sử cụ thể. Nếu quyền vẫn cho người không đúng cấp duyệt, chỉ đào tạo không chứng minh đã kiểm soát được rủi ro.

**Nhận định 3:** Kiểm tra sớm là định hướng của quy trình mục tiêu, nhưng mức cải thiện phải được đo. Có thể vẫn còn thời gian chờ ở hàng đợi, ủy quyền hoặc khâu xử lý khác. Cần đường cơ sở rõ và cách đo sau thay đổi không bỏ thời gian bổ sung để làm đẹp số.

### 9.3. Tiêu chí tự chấm

Cho mỗi tiêu chí **0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng, 2 điểm nếu người khác kiểm tra lại được**:

| Tiêu chí | Dấu hiệu đạt 2 điểm |
|---|---|
| Nhu cầu, phạm vi, tác nhân và quyết định | Nêu đúng hai mục tiêu; có đủ bốn vai trò; phân biệt người cung cấp thông tin và người cần chốt chính sách/mục tiêu |
| Nhất quán với dữ liệu và quy tắc | Tính đúng 44 giờ, 11 giờ, 25%; giữ dấu bằng ở 20 triệu và thứ tự số tiền → chứng từ → cấp duyệt |
| Truy vết và bằng chứng | Mỗi nhận định có mã phiếu hoặc nguồn; lời kể và giả thuyết được gắn nhãn; không dựng nhật ký chưa có |
| Lựa chọn bước tiếp theo, rủi ro và đo lường | Nêu dữ liệu còn thiếu, phép kiểm chứng và giới hạn mẫu; không chốt giải pháp hoặc lợi ích khi chưa có căn cứ |

Với mỗi tiêu chí chưa đạt 2 điểm, ghi một việc sửa cụ thể, chẳng hạn: “Bổ sung câu hỏi cho giám đốc về mốc nhận P03 và xin lịch sử tương ứng.”

## Kết luận

Khảo sát tốt không phải tìm một người để quy trách nhiệm, mà là làm cho vấn đề có thể kiểm chứng. Với bộ dữ liệu này, BA đã biết đường cơ sở và một trường hợp sai cấp, nhưng chưa biết chính xác nguyên nhân nào tạo ra bao nhiêu thời gian chờ. Giữ ranh giới đó giúp các bước BPMN, phân tích chênh lệch, DMN và nghiệm thu sau này dựa trên bằng chứng thay vì một câu chuyện nghe có vẻ hợp lý.

