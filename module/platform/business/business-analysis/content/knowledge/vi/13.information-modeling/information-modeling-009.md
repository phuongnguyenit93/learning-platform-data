# Mô tả vòng đời dữ liệu, trạng thái và lịch sử thay đổi

Một phiếu hiện đủ chứng từ không chứng minh nó đã đủ lúc được phân công. Một cấp duyệt hiện đúng không xóa việc lần đầu từng chuyển sai. Một sự kiện được nhận lúc 12:03 có thể đã xảy ra lúc 12:00, và bản cập nhật đến sau có thể là dữ kiện cũ. Nếu chỉ giữ giá trị cuối, BA có thể không giải thích được điều gì đã xảy ra hoặc tính đúng kết quả trong quá khứ.

Mô tả vòng đời dữ liệu giúp làm rõ khi dữ liệu được tạo, xác nhận, dùng, sửa, lưu giữ và kết thúc sử dụng. Trạng thái thể hiện tình trạng có ý nghĩa của một đối tượng. Lịch sử giữ các thay đổi cùng thời điểm, nguồn và căn cứ cần thiết để đối chiếu. Ba phần phải liên kết, nhưng không nên bị gộp thành một cột “trạng thái mới nhất”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vòng đời dữ liệu với vòng đời đối tượng nghiệp vụ.
- Xác định trạng thái theo đúng đối tượng, điều kiện và nguồn xác nhận.
- Tách thời điểm xảy ra, nhận, hiệu lực và ghi nhận để đọc dữ liệu muộn.
- Đặc tả lịch sử đủ trả lời câu hỏi theo thời điểm mà không bịa hoặc xóa dấu vết.
- Liên kết thay đổi dữ liệu với quyền, phép đo, quy tắc và cách xử lý sai lệch.

## 1. Vòng đời dữ liệu khác vòng đời nghiệp vụ

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| Vòng đời đối tượng nghiệp vụ | Công việc/đối tượng đang ở tình trạng nào? | Phiếu cần bổ sung, chờ xem xét, đang xem xét. |
| Vòng đời dữ liệu | Thông tin được tạo, kiểm tra, dùng, thay đổi và giữ thế nào? | Bản gửi, dữ liệu đã xác minh, bản sao báo cáo, dữ liệu lưu theo căn cứ. |
| Lịch sử thay đổi | Giá trị/hành động nào thay đổi, ai làm, khi nào, vì sao? | Cấp phân đầu là trưởng bộ phận, sau đó chuyển giám đốc. |
| Dòng dữ liệu | Một kết quả được tạo từ nguồn và biến đổi nào? | Báo cáo dùng lịch sử phân đầu kết hợp điều kiện tiền/chứng từ tại thời điểm đó. |

Một đơn hàng “hoàn toàn bộ” không có nghĩa mọi dữ liệu đơn được phép xóa. Một bản ghi được chuyển sang kho lưu không có nghĩa giao dịch đã đóng hợp lệ. Thời hạn lưu, quyền và điều kiện kết thúc cần căn cứ riêng; không suy từ tên trạng thái nghiệp vụ.

Ngược lại, một bản ghi mới trong kho không tự tạo giao dịch nghiệp vụ mới. Gửi lại cùng sự kiện hoặc yêu cầu cần giữ ý nghĩa định danh, không dùng mỗi dòng nhận như đối tượng mới.

## 2. Lần theo vòng đời dữ liệu bằng câu hỏi

```mermaid
flowchart LR
    A[Phát sinh hoặc tiếp nhận] --> B[Kiểm tra và xác nhận]
    B --> C[Sử dụng trong công việc]
    C --> D[Thay đổi, bổ sung hoặc điều chỉnh]
    D --> C
    C --> E[Lưu giữ theo mục đích và căn cứ]
    E --> F[Kết thúc sử dụng, xử lý theo quy định áp dụng]
```

Sơ đồ là khung câu hỏi, không quy định một chính sách lưu/xóa cho mọi hệ thống. Một loại dữ liệu có thể đi qua các bước khác, cần mô tả theo bối cảnh.

| Giai đoạn | Câu hỏi phân tích |
|---|---|
| Tạo/nhận | Ai tạo, sự kiện gì, định danh nào, nguồn nào được phép cung cấp? |
| Kiểm tra | Điều kiện hợp lệ, đầy đủ, duy nhất, quyền và đối chiếu được xác nhận ở đâu? |
| Dùng | Quyết định/hành vi nào dùng dữ liệu, mức mới và độ chính xác nào cần? |
| Thay đổi | Ai được sửa gì, căn cứ nào, có hiệu lực khi nào, tác động đối tượng khác ra sao? |
| Lưu giữ | Cần giữ bản nào, mức chi tiết, nơi lưu, quyền xem và thời hạn theo căn cứ nào? |
| Kết thúc | Điều kiện xử lý, người có quyền, bản sao và lịch sử liên quan được quản lý thế nào? |

Một mục “dữ liệu lưu mãi mãi” hoặc “xóa ngay khi xong” cần được xem lại nếu chưa có nguồn. BA ghi nhu cầu và câu hỏi, phối hợp người phụ trách nghiệp vụ, dữ liệu, bảo mật cùng chuyên môn liên quan theo phân công.

Không lưu mọi giá trị chỉ vì có thể. Cần đủ cho công việc, kiểm toán và đối chiếu trong phạm vi được phép; không đưa mật khẩu, mã truy cập hay toàn bộ hồ sơ nhạy cảm vào lịch sử minh họa để “đầy đủ”.

## 3. Trạng thái phải thuộc một đối tượng có nghĩa

Một nhãn như “thành công” cần biết là của yêu cầu truyền, xử lý hệ thống, giao dịch tiền hay toàn bộ đơn hàng.

| Đối tượng | Trạng thái có thể cần phân biệt | Điểm dễ nhầm |
|---|---|---|
| Phiếu | Cần sửa tiền, cần bổ sung, đã đủ điều kiện theo kiểm tra. | Đủ hiện tại bị dùng để suy đã đủ trong quá khứ. |
| Phân công | Chờ người được phân xem xét, đã bắt đầu xem xét, đã chuyển theo căn cứ. | Cấp hiện tại thay mất cấp đầu trong báo cáo. |
| Yêu cầu hoàn | Tiếp nhận, kết quả đã ghi, xung đột cần kiểm tra… theo chính sách. | Bản gửi khác nội dung làm ghi đè kết quả gốc. |
| Giao dịch hoàn | Thành công, chưa rõ, thất bại hoặc điều chỉnh khi có căn cứ. | Đã nhận thông điệp bị coi tiền đã ra thành công. |
| Thông điệp/sự kiện nhận | Đã nhận, đã xác minh, trùng, cần đối soát… theo mô hình. | Một lần nhận mới bị coi là sự kiện nghiệp vụ mới. |

Các tên ở bảng là gợi ý phân tích, chưa là chính sách trạng thái đầy đủ của mọi luồng. Cần xác nhận định nghĩa, điều kiện, sự kiện, nguồn và quyền trước khi dùng để cập nhật hành vi.

### Bảng chuyển trạng thái cần gì?

```text
Đối tượng và định nghĩa trạng thái hiện tại:
Sự kiện kích hoạt:
Điều kiện/nguồn phải đạt:
Người hoặc hệ thống có trách nhiệm/quyền:
Trạng thái sau và hành động đi kèm:
Dữ liệu/lịch sử phải giữ:
Nhánh không đạt, kết quả chưa rõ hoặc điều ngoài phạm vi:
```

“Nháp → đã duyệt → xong” chưa cho biết ai thực hiện, “đã duyệt” nghĩa gì hoặc điều kiện nào bị bỏ. Một chuyển không có trong bảng cần được phân biệt là bị cấm, chưa được phân tích hay ngoài phạm vi; không mặc định mọi ô trống đều cho phép.

### Trạng thái tổng hợp không thay lịch sử

Có thể lưu trạng thái hiện tại để phục vụ tra cứu, nhưng cần biết nó được tạo từ nguồn/quy tắc nào và cập nhật ra sao. Nếu cần câu hỏi “đã biết gì ở thời điểm T?”, một giá trị cuối chưa đủ. Cần lịch sử/sự kiện hoặc nguồn phiên bản phù hợp, không nhất thiết một công nghệ cụ thể.

## 4. Bốn loại thời điểm dễ bị gộp

| Thời điểm | Ý nghĩa | Ví dụ |
|---|---|---|
| Xảy ra | Hoạt động nghiệp vụ thực sự diễn ra theo nguồn được xác nhận. | Người duyệt bắt đầu xem xét lúc 09:30. |
| Nhận | Một hệ thống nhận thông báo/dữ liệu từ nơi khác. | Mốc 09:30 được gửi tới hệ thống lúc 09:32. |
| Ghi nhận | Bản dữ liệu hoặc điều chỉnh được lưu trong nguồn đang xét. | Bổ sung mốc vào nguồn báo cáo lúc 12:00. |
| Hiệu lực | Từ lúc nào quy tắc hoặc giá trị được dùng trong phạm vi xác định. | Một quyết định chính sách có ngày hiệu lực được nêu. |

Các mốc có thể trùng trong một số trường hợp, nhưng không nên dùng chung chỉ vì dữ liệu ban đầu đơn giản. Khi không trùng, cần biết câu hỏi đang cần mốc nào.

### Hai câu hỏi thời gian khác nhau

- “Điều gì đã xảy ra lúc 10:00?” cần dữ kiện theo thời điểm hoạt động/hiệu lực.
- “Tại lúc lập báo cáo 11:00, hệ thống đã biết gì?” cần thời điểm nhận/ghi nhận cùng phạm vi nguồn.

Một sự kiện được ghi muộn có thể sửa hiểu biết về quá khứ, nhưng không được làm như báo cáo trước đã có dữ liệu đó. Giữ phiên bản/chốt báo cáo để giải thích thay đổi. Không đổi thời điểm xảy ra thành lúc nhập bổ sung để có vẻ không có dữ liệu muộn.

Mô hình phức tạp có thể cần quản lý cả thời gian nghiệp vụ và thời gian hệ thống. Bài chỉ yêu cầu phân biệt ý nghĩa cùng câu hỏi; chưa bắt buộc một cấu trúc lưu hoặc công nghệ theo thời gian duy nhất.

## 5. Đặc tả lịch sử thay đổi đủ dùng

Một bản ghi lịch sử có thể cần:

| Trường/ý nghĩa | Mục đích |
|---|---|
| Mã đối tượng cùng định danh hành động/phiên bản. | Nối đúng phiếu, yêu cầu, phân công hoặc sự kiện. |
| Loại thay đổi/sự kiện. | Tạo, sửa, bổ sung, phân lại, xác minh, từ chối… theo định nghĩa. |
| Giá trị trước/sau hoặc tham chiếu nguồn. | Biết điều đã đổi ở tiền, chứng từ, cấp hoặc trạng thái trong quyền lưu. |
| Thời điểm xảy ra/nhận/ghi/hiệu lực khi liên quan. | Trả lời đúng câu hỏi thời gian, không gộp mốc. |
| Chủ thể và vai trò/quyền áp dụng. | Ai đã hành động, có phạm vi nào, nguồn xác nhận nào? |
| Lý do/căn cứ/quyết định. | Phân biệt chỉnh dữ liệu sai, bổ sung hợp lệ và thay chính sách. |
| Mã liên kết và nguồn. | Nối đầu vào, lần gửi, giao dịch, báo cáo và bằng chứng. |
| Trạng thái xác minh và giới hạn. | Không làm thông tin chưa rõ trông như đã được xác nhận. |

Không nhất thiết mỗi thay đổi phải sao chép toàn bộ đối tượng. Có thể dùng sự kiện, phiên bản, bản chụp hoặc tham chiếu theo thiết kế phù hợp; điều phải giữ là câu hỏi nghiệp vụ quan trọng có thể được trả lời bằng nguồn có căn cứ.

### Sửa sai không có nghĩa xóa điều đã xảy ra

Nếu cấp được phân sai rồi chuyển lại đúng, cần ghi cả lần phân đầu và lần sửa. Nếu một số tiền nguồn sai được sửa có căn cứ, cần quyền, lý do và ảnh hưởng liên quan. Không tự thay mọi bản quá khứ để báo cáo như chưa từng có lỗi.

Một giao dịch tiền đã phát sinh sai cần cách xử lý theo thẩm quyền; không tự xóa dòng tiền hoặc bịa giao dịch đảo. Lịch sử phải phản ánh hành vi thực tế cùng việc điều chỉnh được xác nhận.

### Bản gửi trùng khác phiên bản nội dung

Cùng mã/cùng nội dung gửi lại có thể trả kết quả cũ, không tạo hành vi nghiệp vụ mới. Cùng mã/khác nội dung có thể là xung đột cần kiểm tra, không mặc định “phiên bản mới nhất thay bản cũ”. Cần nguồn chính sách của từng luồng.

## 6. Tình huống duyệt phiếu theo thời điểm

Dữ liệu giả lập, số tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ hoặc đổi 0. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân công không tự chấp thuận khoản chi. Bài chưa cung cấp ủy quyền, quy tắc sửa tiền sau phân hoặc toàn bộ trạng thái chấp thuận/từ chối.

Có thể đề xuất các nhãn ở phần tiếp nhận: `cần sửa tiền`, `cần bổ sung`, `đã phân đúng cấp khi đủ điều kiện`. Đây là cách đặt tên mô hình cần được xác nhận trong bối cảnh thật. Quy tắc bắt buộc đã rõ; không cần một trạng thái “đã phân rồi sẽ bổ sung” để làm đường đi sai thành hợp lệ.

### Dữ liệu phải giữ để đo

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu trong phạm vi, sửa lại không xóa sai. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Cần điều kiện tiền/chứng từ **tại phân đầu**, cấp phân đầu và hai mốc đúng nghĩa. Nếu chỉ giữ hiện tại sau bổ sung/sửa, sai lệch lịch sử có thể biến mất. Nếu có nhiều vòng gửi/phân lại, cần thống nhất đơn vị phiếu/phiên bản/vòng và cách đếm trước khi báo cáo; không tự cộng mọi lượt thành nhiều phiếu.

Phiếu còn chờ cần số lượng cùng tuổi hàng chờ tại mốc chốt, không gán chờ 0. Phiếu đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác. Mốc quyết định gồm xử lý, không thay bắt đầu xem xét; chuẩn bị/bổ sung ngoài hàng đợi cần chỉ số riêng nếu đo toàn hành trình.

## 7. Trạng thái và lịch sử ở hai bối cảnh độc lập

### Hoàn tiền

Đơn giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập thành công một lần, bản gửi lại không tạo khoản mới, tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng; đơn ở tình trạng hoàn một phần.

Cần phân biệt đơn, yêu cầu, giao dịch hoàn và lần gửi. Cùng mã/cùng nội dung trả kết quả cũ; nếu cùng mã khác nội dung, giữ bằng chứng xung đột cùng kết quả gốc theo chính sách được xác nhận, không tự ghi đè tiền thành công. Một lần mất phản hồi chưa chứng minh giao dịch thất bại; cần nguồn tra cứu cùng trách nhiệm.

Lịch sử cần mã liên kết, tiền, trạng thái thành công đúng nghĩa và các lần gửi trong phạm vi quyền. Không khử trùng theo số tiền vì các yêu cầu độc lập có thể cùng giá trị. Khi xử lý đồng thời, giới hạn tổng cùng tính duy nhất cần được bảo vệ xuyên hành vi; lịch sử sau đó không tự ngăn việc ghi tiền trùng.

### API giao hàng

Đối soát theo mã vận đơn và mã sự kiện khi sai thứ tự, trùng hoặc thất lạc. Cần tách thời điểm xảy ra và nhận; cùng cặp mã nhận hai lần không thành hai hoạt động. Không dùng thứ tự nhận để tự lùi trạng thái, không tạo thông báo giả cho sự kiện chỉ được biết qua nguồn tham chiếu.

Một nguồn tra cứu có thể bổ sung hiểu biết về sự kiện xảy ra trước, nhưng phải giữ thời điểm tra cứu và nguồn. Không trình bày báo cáo chốt trước đó như thể đã có dữ liệu từ đầu. Nếu nội dung cùng mã mâu thuẫn, cần quy tắc/người xác nhận, không mặc định bản nhận cuối thắng.

Các bối cảnh này giữ vòng đời cùng dữ liệu riêng, không cộng số liệu hoặc áp ngưỡng duyệt phiếu sang hoàn tiền/giao hàng.

## 8. Bàn giao vòng đời dữ liệu cho người thực hiện và vận hành

Một bộ đầu ra có thể gồm:

1. Định nghĩa đối tượng, trạng thái và các mốc thời gian.
2. Bảng chuyển có sự kiện, điều kiện, quyền, trạng thái sau cùng dữ liệu cần giữ.
3. Yêu cầu lịch sử, nguồn chính thức, mã liên kết và cách đối chiếu.
4. Dữ liệu mẫu trước/sau thay đổi, ca đến muộn, trùng, thiếu và sửa sai.
5. Quyền xem/sửa, lưu giữ/kết thúc sử dụng theo căn cứ cùng câu hỏi chưa rõ.
6. Người phụ trách, kiểm tra chất lượng và cách xử lý khi nguồn không đủ.

Rà mô hình cùng nghiệp vụ và dữ liệu/hệ thống, kiểm tra lại bằng giao dịch mẫu. Một chuyển trạng thái có đủ mũi tên chưa chứng minh giải pháp đã thực thi; cần bản/môi trường, dữ liệu cùng kết quả thực tế. Sau dùng cần kỳ, phạm vi và nguồn để đánh giá tác động, không dùng lịch sử nhiều dòng làm bằng chứng giá trị tự có.

Không yêu cầu mọi hệ thống giữ tất cả dữ liệu vĩnh viễn. Cần đủ nguồn cho mục đích cùng trách nhiệm, và cách kết thúc theo căn cứ. Khi thay định nghĩa/trường/nguồn hoặc đầu mối, xem báo cáo, yêu cầu, API và quyền bị ảnh hưởng; không chỉ đổi tên cột rồi giữ mọi cách tính cũ.

## 9. Bài thực hành: hai bản báo cáo ở hai thời điểm

### Đề bài và dữ liệu giả lập

Dùng nguyên quy tắc cùng phép đo mục 6. Mọi mốc cùng ngày D1, cùng múi giờ. Có ba phiếu độc lập, mỗi phiếu một lần phân đầu; các lần sửa sau chỉ là lịch sử liên quan, chưa được tính thành phiếu mới. Dữ liệu tiền/chứng từ tại thời điểm được nêu đã đối chiếu với nguồn phù hợp.

| Mốc | Đối tượng | Sự kiện/dữ liệu được xác nhận |
|---|---|---|
| 09:00 | P1 | Tiền 25.000.000 đồng, thiếu chứng từ; hệ thống vẫn phân giám đốc. |
| 09:05 | P2 | Tiền 20.000.000 đồng, đủ chứng từ; phân đầu trưởng bộ phận. |
| 09:10 | P2 | Người duyệt mở danh sách; trường started_at hiện được ghi theo thao tác này. |
| 09:30 | P2 | Thực sự bắt đầu xem xét tại cấp phân đầu, mốc được nguồn xác nhận. |
| 10:00 | P1 | Bổ sung đủ chứng từ; màn hình hiện tại chỉ còn trạng thái đủ. Không có phân công mới trong dữ liệu bài. |
| 10:05 | P2 | Chuyển phân công sang giám đốc, cấp hiện tại đã đúng. |
| 11:00 | P3 | Tiền 19.000.000 đồng, đủ chứng từ, phân trưởng bộ phận; mốc giao được ghi đúng. |
| 11:40 | P3 | Người duyệt thực sự bắt đầu xem xét; tại lúc xảy ra sự kiện, nguồn báo cáo chưa nhận/ghi được mốc này. |
| 12:00 | Báo cáo A | Chốt dữ liệu: đã có hai mốc đúng của P2; P3 đã được nguồn nghiệp vụ xác nhận bắt đầu nhưng tệp báo cáo còn thiếu mốc; P1 không có hai mốc chờ đủ nghĩa trong bài. |
| 12:10 | P3 | Nguồn báo cáo nhận/ghi bổ sung mốc bắt đầu thực tế là 11:40, có căn cứ xác minh. |
| 12:15 | Báo cáo B | Chốt lại sau khi nhận mốc P3; không có phiếu hoặc sự kiện khác. |

Phạm vi sai cấp gồm phiếu đủ điều kiện tại phân đầu và đã được phân: P2, P3. P1 chưa đủ điều kiện tại phân đầu, cần báo lỗi đầu vào riêng. Hai mốc P2 và mốc P3 sau bổ sung đều cùng định nghĩa; không dùng mốc mở danh sách hoặc cấp hiện tại thay lịch sử. Không có dữ liệu nguyên nhân chờ, tổng thời gian đến quyết định hoặc toàn tổ chức.

Thực hiện:

1. Phân biệt trạng thái hiện tại với điều kiện/lịch sử tại phân đầu của P1/P2.
2. Ghi các loại thời điểm của P3: xảy ra, nguồn báo cáo nhận/ghi và mốc chốt. Không tự biết thời điểm truyền hoặc hiệu lực khác chưa được cung cấp.
3. Tính sai cấp trong phạm vi; giải thích lỗi P1 không bị xóa khi đủ chứng từ sau đó.
4. Tính chờ P2, P3 theo dữ liệu đúng; viết cách báo trung bình ở báo cáo A và B, kèm độ đầy đủ mốc.
5. Chỉ ra vì sao không tính 09:10 cho P2 hoặc 12:10 cho thời điểm bắt đầu P3; không gán thiếu mốc bằng 0.
6. Lập bảng lịch sử tối thiểu cho một thay đổi P1 hoặc P2 và một cập nhật đến muộn P3, giữ nguồn/căn cứ.
7. Nêu câu hỏi cùng người phối hợp về lưu giữ, quyền sửa, gửi lại và nhiều vòng phân công trước khi áp dụng mô hình rộng hơn.

Hãy tự đối chiếu trước khi đọc phần giải.

### Tự đối chiếu

**1. Hiện tại không thay được quá khứ**

P1 hiện đủ từ 10:00 nhưng thiếu lúc phân 09:00; việc đã phân giám đốc là lỗi đầu vào/thứ tự. Tiền hợp lệ, thiếu chứng từ đáng lẽ trả bổ sung trước chọn cấp, không gọi là đúng chỉ vì mức tiền thuộc giám đốc khi đủ điều kiện.

P2 hiện giám đốc từ 10:05 nhưng lần đầu 09:05 là trưởng bộ phận; đúng 20 triệu đủ chứng từ phải giám đốc. Cần giữ phân đầu cùng lần chuyển, không ghi đè để báo P2 chưa từng sai.

**2. Thời điểm P3**

P3 bắt đầu xem xét thực tế 11:40; nguồn báo cáo nhận/ghi bổ sung lúc 12:10 theo dữ liệu. Báo cáo A chốt 12:00 chưa có mốc trong tệp; báo cáo B chốt 12:15 đã có. Không tự tạo một thời điểm gửi hoặc hiệu lực riêng chưa được nêu.

Báo cáo B có thể cập nhật hiểu biết về quá khứ, nhưng cần nhận diện bản/mốc dữ liệu và lý do thay đổi. Không sửa báo cáo A như thể mốc đã có trước 12:00 hoặc đổi mốc bắt đầu thành 12:10.

**3. Sai cấp và lỗi đầu vào**

```text
Phiếu đủ điều kiện đã phân đầu: P2, P3 → 2
P2 sai; P3 đúng → 1 sai
Tỷ lệ sai cấp = 1 / 2 × 100 = 50% trong phạm vi mẫu
Lỗi đầu vào riêng: P1 thiếu chứng từ vẫn được phân cấp
```

Bổ sung P1 sau đó không đưa nó vào mẫu số phân đầu đủ điều kiện. Nếu chính sách đo nhiều vòng khác được đề nghị, phải định nghĩa phiên bản/vòng cùng nguồn rõ, không đổi cách đếm âm thầm.

**4. Chờ và hai báo cáo**

```text
P2: 09:30 − 09:05 = 25 phút tại cấp phân đầu
P3: 11:40 − 11:00 = 40 phút

Báo cáo A, dữ liệu mốc dùng được:
  1/2 phiếu đủ hai mốc = 50%; P3 đã bắt đầu nhưng tệp thiếu mốc
  Trung bình của riêng P2 đủ dữ liệu = 25 phút
  Chưa gọi 25 phút là trung bình của cả hai

Báo cáo B sau nhận bổ sung có căn cứ:
  2/2 phiếu đủ hai mốc = 100%
  Trung bình P2/P3 = (25 + 40) / 2 = 32,5 phút
```

P1 không có dữ liệu chờ đủ nghĩa và chưa đủ điều kiện lúc phân đầu; không gán 0 hoặc thêm nó vào nhóm chính. Báo cáo A cần ghi dữ liệu thiếu, không gọi P3 “chưa bắt đầu” khi nguồn nghiệp vụ đã xác nhận bắt đầu nhưng tệp chưa ghi.

Không dùng 09:10 vì mở danh sách không phải bắt đầu xem xét, sẽ cho sai 5 phút. Không dùng 12:10 làm bắt đầu P3 vì đó là nhận/ghi bổ sung, sẽ cho sai 70 phút. Các sai số này không được sửa bằng cách đổi tên phép đo mà không có căn cứ.

**5. Lịch sử tối thiểu**

Với P1, giữ bản/nguồn chứng từ thiếu tại 09:00, phân công giám đốc đã xảy ra, bổ sung đủ lúc 10:00 cùng người/nguồn và thời điểm ghi nhận trong phạm vi được phép. Không giữ chỉ ô đủ hiện tại rồi bỏ điều kiện tại phân.

Với P2, giữ phân đầu 09:05, cấp trưởng bộ phận, đầu vào 20 triệu/đủ chứng từ; mốc bắt đầu đúng 09:30; chuyển giám đốc 10:05 với căn cứ/chủ thể theo nguồn cần xác nhận. Không tự điền lý do hoặc người có quyền nếu bài chưa cung cấp.

Với P3, ghi sự kiện bắt đầu 11:40 và việc nhận/ghi nguồn báo cáo 12:10, liên kết phiếu, nguồn xác minh cùng bản báo cáo A/B. Không tạo hai lần bắt đầu xem xét vì có hai mốc, không xóa dấu dữ liệu đến muộn.

**6. Câu hỏi để mở rộng**

Cần xác nhận ai được sửa điều kiện sau gửi, quyền và dấu vết; cùng phiếu gửi lại có mã/phiên bản/vòng nào, điều kiện được đánh giá lại ra sao; nhiều lần chuyển cấp đo theo mốc nào; loại lịch sử nào cần giữ và trong thời hạn/cách truy cập có căn cứ nào; khi nguồn gián đoạn hoặc nhận muộn, ai xác minh và cập nhật báo cáo.

Chủ quy trình xác nhận quy tắc/ý nghĩa, chủ dữ liệu cùng kỹ thuật làm rõ nguồn/thực thi, người phụ trách bảo vệ/lưu giữ xác nhận phần áp dụng theo tổ chức. BA giữ câu hỏi, tác động cùng liên kết, không tự quyết mọi chính sách.

Mô tả vòng đời dữ liệu có ích khi nhóm biết một giá trị nói về đối tượng nào, ở thời điểm nào và dựa vào nguồn nào, đồng thời có thể giải thích các thay đổi. Lịch sử không chỉ để xem điều cũ; nó bảo vệ cách đối chiếu hiện tại và những quyết định cần nhìn lại quá khứ.