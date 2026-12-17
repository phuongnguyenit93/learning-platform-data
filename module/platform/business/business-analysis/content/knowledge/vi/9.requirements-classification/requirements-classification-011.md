# Kiểm tra tính nhất quán giữa các tầng yêu cầu bằng một kịch bản nghiệp vụ

Một mục tiêu ghi “đúng thẩm quyền”, tính năng tên “tự động duyệt”, yêu cầu chi tiết dùng “trên 20 triệu” và ca kiểm tra chỉ có 10 triệu, 30 triệu có thể cùng nằm trong một bộ tài liệu. Mỗi phần nhìn riêng trông hợp lý, nhưng khi đi qua một phiếu đúng 20 triệu đồng, sự không nhất quán mới lộ rõ.

Kịch bản nghiệp vụ giúp BA theo một trường hợp từ nhu cầu, năng lực, tính năng đến hành vi, dữ liệu và bằng chứng kiểm tra. Mục đích là tìm xem các tầng đang cùng mô tả một kết quả hay đang để mất điều kiện, đổi ý nghĩa hoặc hứa giá trị vượt phạm vi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuẩn bị một kịch bản đủ dữ kiện để kiểm tra chuỗi yêu cầu xuyên tầng.
- Phát hiện mâu thuẫn trực tiếp, thiếu bao phủ và thay đổi nghĩa giữa các cấp.
- Đối chiếu quy tắc, hành vi, dữ liệu, quyền và tiêu chí kiểm tra trong cùng tình huống.
- Phân biệt rà soát yêu cầu với kiểm tra giải pháp và đánh giá kết quả vận hành.
- Sửa cả chuỗi bị ảnh hưởng, giữ căn cứ quyết định và câu hỏi chưa có dữ liệu.

## 1. Tính nhất quán cần được hiểu rộng hơn không mâu thuẫn câu chữ

| Loại kiểm tra | Câu hỏi |
|---|---|
| Dọc giữa các tầng | Yêu cầu chi tiết có hỗ trợ tính năng/năng lực và giữ mục tiêu không? |
| Ngang trong cùng tầng | Hai yêu cầu có cho kết quả khác nhau trong cùng điều kiện không? |
| Với quy tắc và quyền | Hành vi có đúng nguồn đã xác nhận, người quyết định có đúng quyền không? |
| Với dữ liệu | Trường, trạng thái, thời điểm, đơn vị và mã có cùng nghĩa không? |
| Với phạm vi và phụ thuộc | Luồng được phát hành có đủ điều kiện trước và trách nhiệm cần thiết không? |
| Với kiểm tra | Tiêu chí có bao phủ đúng hành vi, ngoại lệ và ranh giới quan trọng không? |
| Với kết quả mong muốn | Đầu ra tạo khả năng đóng góp theo cơ chế nào; phần nào còn cần đo sau sử dụng? |

Hai yêu cầu có thể không đối lập trực tiếp nhưng vẫn thiếu nhất quán về bao phủ. Ví dụ, mục tiêu cần đo thời gian chờ nhưng yêu cầu chỉ ghi thời điểm có quyết định; nhóm có dữ liệu, nhưng không đúng mốc cần cho phép đo.

Cũng có thể cùng một từ mang nghĩa khác. “Duyệt” ở tầng tính năng có thể được hiểu là tự chấp thuận, trong khi chi tiết chỉ phân công cho người xem xét. Cần sửa tên và phạm vi, không chỉ giữ nguyên vì các bên đã quen gọi như vậy.

## 2. Kịch bản là gì trong hoạt động rà soát này?

Kịch bản mô tả một tình huống có mục tiêu, tác nhân, điều kiện, dữ liệu, sự kiện và kết quả mong đợi. Nó có thể gồm luồng thuận lợi cùng các biến thể đối chiếu.

```text
Mã kịch bản và câu hỏi kiểm tra:
Bên liên quan, việc họ cần hoàn thành:
Phạm vi, phiên bản yêu cầu và căn cứ quy tắc:
Điều kiện ban đầu, dữ liệu và trạng thái:
Sự kiện khởi tạo:
Các bước cùng kết quả mong đợi:
Biến thể và điều kiện biên:
Dữ liệu/dấu vết phải có:
Tầng yêu cầu, tiêu chí kiểm tra liên quan:
Điều chưa rõ, người cần xác nhận:
```

Kịch bản không nhất thiết là đặc tả kiểm thử đầy đủ. Nó là một công cụ rà soát cách hiểu; sau đó có thể dẫn đến các ca kiểm tra cụ thể. Một tình huống cũng chưa bao phủ tất cả tổ hợp, quyền hoặc kênh.

### Chọn kịch bản có sức phát hiện

Bắt đầu bằng một giao dịch thông thường để hiểu chuỗi, rồi chọn biến thể tại nơi có rủi ro: dữ liệu không hợp lệ, thiếu điều kiện, đúng ngưỡng, sửa trạng thái, gửi lại hoặc thiếu sự kiện. Nếu chỉ chọn ca 10 triệu đủ chứng từ, lỗi ở ngưỡng 20 triệu và thứ tự chứng từ có thể không lộ.

Không cần đưa mọi ngoại lệ của mô-đun vào cùng một kịch bản. Phiếu chi, hoàn tiền và giao hàng là các ca độc lập; có thể dùng cùng cách rà soát nhưng phải giữ riêng dữ liệu cùng quy tắc.

## 3. Đi qua các tầng theo một chuỗi câu hỏi

```mermaid
flowchart LR
    A[Mục tiêu] --> B[Năng lực]
    B --> C[Tính năng]
    C --> D[Yêu cầu chi tiết]
    D --> E[Tiêu chí và bằng chứng]
    E --> F[Kết quả sau sử dụng]
    A -. Kịch bản đối chiếu .-> D
    C -. Dữ liệu và phụ thuộc .-> E
```

### Mục tiêu

Người nào cần kết quả gì, trong phạm vi nào? Kịch bản có thuộc phạm vi mục tiêu không? Có mức nền, mức mong muốn, kỳ và điều kiện bảo vệ được xác nhận chưa?

### Năng lực

Tổ chức cần làm được gì để xử lý kịch bản? Có đủ con người, quy trình, dữ liệu và công nghệ không? Nếu chỉ có màn hình nhưng chưa ai nhận ngoại lệ hoặc xem chỉ số, năng lực còn khoảng trống.

### Tính năng

Nhóm hành vi nào hỗ trợ kịch bản? Tên có làm người đọc hiểu vượt phạm vi không? Các tính năng có ghép thành luồng trọn trước khi đưa vào sử dụng không?

### Yêu cầu chi tiết

Dữ liệu cùng điều kiện có cho một kết quả rõ không? Trình tự, quyền, trạng thái và ngoại lệ có đúng quy tắc? Có hành vi nào bị suy ra nhưng chưa được đặc tả?

### Kiểm tra và dữ liệu kết quả

Tiêu chí có kiểm tra được hành vi cần giữ không? Nguồn nào cung cấp mốc và mã? Kết quả kiểm tra chứng minh được điều gì, còn phần nào phải đợi vận hành?

Mỗi tầng nên có mã hoặc liên kết đủ để truy vết. Không cần mọi đối tượng chỉ có một cha: dữ liệu sự kiện có thể hỗ trợ cả theo dõi chờ lẫn đối chiếu phân cấp.

## 4. Căn cứ cho kịch bản duyệt phiếu

Dữ liệu giả lập, số tiền tính bằng đồng Việt Nam. Thứ tự bắt buộc:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ. 0, số âm và số có phần lẻ không đạt điều kiện số nguyên dương. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công duyệt chưa có nghĩa chấp thuận khoản chi.

### Kịch bản cơ sở

```text
Mã: SC-ROUTE-01
Mục đích: Phiếu đủ điều kiện đến đúng cấp và có dấu vết cần đo.
Tác nhân: Người đề nghị; phần mềm phân cấp; cấp có thẩm quyền xem xét.
Dữ liệu cơ sở: 19.999.999 đồng, đủ chứng từ.
Kỳ vọng: Kiểm tra tiền → kiểm tra chứng từ → phân trưởng bộ phận.
Dấu vết: Mã phiếu, dữ liệu tại phân đầu, cấp phân đầu, thời điểm giao;
  mốc bắt đầu xem xét được lấy từ sự kiện đúng nghĩa khi phát sinh.
Biến thể: đúng 20 triệu; 25 triệu thiếu chứng từ; số tiền 0; số có phần lẻ.
```

Cấp có thẩm quyền vẫn cần thực hiện xem xét. Không dùng tên “tự động duyệt” để tự thêm hành vi tự chấp thuận khi nguồn không cho phép.

## 5. Dùng bảng đối chiếu để tìm chỗ đứt chuỗi

| Tầng/nội dung | Cách hiểu đúng cần giữ | Ví dụ chỗ không nhất quán |
|---|---|---|
| Mục tiêu | Kịp thời, đúng thẩm quyền, giữ kiểm soát đầu vào. | Chỉ giảm số thao tác, cho phiếu thiếu chứng từ vào duyệt để nhanh hơn. |
| Năng lực | Kiểm soát đầu vào, phân công đúng, theo dõi và xử lý sai lệch. | Chỉ có tính năng tính cấp, chưa có người theo dõi/chốt ngoại lệ. |
| Tính năng | Tiếp nhận/kiểm tra, trả bổ sung, phân cấp khi đủ điều kiện, ghi dữ liệu. | Tên tính năng gợi tự chấp thuận mọi phiếu. |
| Chi tiết tiền | Số nguyên dương, kiểm tra trước. | Tự làm tròn phần lẻ hoặc cho 0 đi tiếp. |
| Chi tiết chứng từ | Thiếu thì trả trước phân cấp. | Chọn người duyệt trước rồi kiểm tra sau. |
| Chi tiết ngưỡng | Dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc. | Dùng “trên 20 triệu”, bỏ đúng ngưỡng. |
| Kiểm tra | Có đầu vào lỗi, thiếu chứng từ, sát dưới/đúng ngưỡng. | Chỉ kiểm tra 10 và 30 triệu đủ chứng từ. |
| Đo lường | Có mốc đúng nghĩa, lần phân đầu và mẫu số phù hợp. | Dùng quyết định thay bắt đầu xem xét, đếm phiếu chưa đủ điều kiện là phân đúng. |

Có thể phân loại lỗi thành mâu thuẫn, thiếu bao phủ, khác nghĩa, sai nguồn, thiếu quyền hoặc thiếu dữ liệu. Không nhất thiết có một nhãn duy nhất; loại giúp tìm người cùng hành động phù hợp.

### Kiểm tra cả chiều từ dưới lên

Với mỗi chi tiết, hỏi nó phục vụ mục tiêu/năng lực nào hoặc có căn cứ bắt buộc nào. Nếu không rõ, tìm lý do trước khi bỏ. Có thể đó là một yêu cầu dùng chung về quyền hoặc dữ liệu chưa được liên kết, không phải công việc vô ích.

Với mỗi mục tiêu, hỏi có đủ các điều kiện tạo kết quả không. Việc một tính năng có liên kết đến mục tiêu chưa chứng minh cơ chế đóng góp đã đủ hoặc khả thi.

## 6. Đo đúng để không làm sai liên kết giữa tầng

Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng và tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Thời điểm có quyết định gồm cả xử lý, không thay cho bắt đầu xem xét trong phép đo trên.

Nếu mục tiêu muốn giảm tổng thời gian từ chuẩn bị đến quyết định, cần thêm định nghĩa và nguồn cho các đoạn trước/sau hàng đợi. Không đổi tên chỉ số để làm dữ liệu hiện có trông đủ.

Kịch bản nên kiểm tra sự liên tục dữ liệu: mã nào nối đầu vào, lần phân, mốc giao và mốc xem xét; trạng thái chứng từ được lấy tại thời điểm nào; lịch sử có còn sau chuyển lại không. Nếu các tầng chỉ ghi “có báo cáo”, những câu hỏi này dễ bị bỏ.

## 7. Tổ chức buổi rà soát và xử lý kết quả

Chuẩn bị các phiên bản đang dùng cùng căn cứ quy tắc. Mời người có hiểu biết và quyền phù hợp cho từng câu hỏi: nghiệp vụ, người dùng, dữ liệu, hệ thống, kiểm tra và điều phối theo phạm vi. Không cần mọi bên dự mọi phút, nhưng không giao quyền quyết định cho người chỉ có mặt thuận tiện.

Trong buổi:

1. Thống nhất kịch bản, dữ liệu và kết quả mong đợi theo căn cứ.
2. Đi qua từng tầng, ghi nội dung đang chỉ dẫn kết quả nào.
3. Dùng biến thể để kiểm tra ranh giới, thứ tự và ngoại lệ.
4. Đối chiếu sự khác nhau, chưa vội chọn một câu chữ để “chốt nhanh”.
5. Ghi lỗi, nguồn, tác động, người xử lý và trạng thái.
6. Tóm tắt quyết định có đúng quyền, phần còn mở cùng bước tiếp.

Không bỏ một mâu thuẫn bằng cách sửa quy tắc chuẩn theo hiện trạng lỗi. Nếu có đề nghị thay chính sách trong bối cảnh thật, phân tích và chuyển đúng thẩm quyền; dữ kiện của bài vẫn giữ nguyên.

### Hồ sơ sai lệch có thể dùng

```text
Mã sai lệch, kịch bản và biến thể:
Tầng/đối tượng, phiên bản liên quan:
Căn cứ và kết quả mong đợi:
Nội dung mâu thuẫn, thiếu hoặc khác nghĩa:
Tác động đến thực hiện, kiểm tra, dữ liệu, mục tiêu:
Cách sửa/việc kiểm chứng đề xuất:
Người xử lý, người xác nhận phù hợp:
Quyết định, bằng chứng và kết quả rà lại:
```

Sửa một câu chi tiết có thể phải cập nhật tên tính năng, bảng quy tắc, ca kiểm tra, hướng dẫn và dữ liệu báo cáo. Rà lại chuỗi bị ảnh hưởng, không chỉ đánh dấu một ô “đã sửa”.

## 8. Ba loại kết luận cần giữ riêng

| Hoạt động | Có thể kết luận trong phạm vi | Chưa tự chứng minh |
|---|---|---|
| Walkthrough kịch bản trên tài liệu | Các tầng đã được đối chiếu và những sai lệch được ghi/sửa theo căn cứ. | Mã hoặc cấu hình giải pháp thực thi đúng. |
| Kiểm tra giải pháp trên bản xác định | Hành vi quan sát trong các ca và điều kiện đã thử. | Đã phát hành, mọi ca đều đúng hoặc kết quả nghiệp vụ đã đạt. |
| Đánh giá sau sử dụng | Chỉ số và tác động trong phạm vi/kỳ đo. | Toàn bộ thay đổi do một tính năng hoặc BA tạo ra. |

Một nhóm có thể chuyển từ walkthrough sang chạy thử ngay trong cùng buổi, nhưng bằng chứng cần nhận diện đúng loại, bản giải pháp và điều kiện. Không gọi một thảo luận đáp án là kết quả nghiệm thu hệ thống.

Khi đánh giá giá trị, kiểm tra tải, người sử dụng, năng lực duyệt và những thay đổi khác. Phân cấp đúng hơn có thể giảm chuyển lại, nhưng chờ còn do nhiều yếu tố. Liên kết yêu cầu giúp giải thích đóng góp; dữ liệu sau vận hành giúp đánh giá kết quả.

## 9. Bài thực hành: một bộ tài liệu, ba cách hiểu

### Đề bài và bộ yêu cầu nháp

Dùng nguyên quy tắc cùng phép đo mục 4, 6. Đơn vị A muốn cải thiện tính kịp thời và đúng thẩm quyền; chưa có mục tiêu số phút hay kỳ đánh giá đã được xác nhận. Bộ nháp giả lập:

| Mã/tầng | Nội dung |
|---|---|
| G01 — mục tiêu | Phiếu đủ điều kiện được xử lý kịp thời, đúng thẩm quyền; giữ kiểm soát số tiền/chứng từ. |
| C01 — năng lực | Kiểm soát đầu vào, phân công theo thẩm quyền, theo dõi hàng chờ. Chưa ghi người theo dõi hoặc xử lý sai lệch. |
| F01 — tính năng | “Tự động duyệt và chấp thuận mọi phiếu theo số tiền.” Chưa có nguồn cho tự chấp thuận. |
| R01 — chi tiết | Số tiền có phần lẻ được tự làm tròn để gửi tiếp; số tiền 0 được mặc định thành 1 đồng. |
| R02 — chi tiết | Chọn cấp duyệt theo số tiền, sau đó kiểm tra chứng từ. |
| R03 — chi tiết | Chỉ số tiền trên 20 triệu thuộc giám đốc; các giá trị còn lại thuộc trưởng bộ phận. |
| R04 — dữ liệu | Chỉ ghi cấp cuối cùng và thời điểm có quyết định; gọi là dữ liệu đủ tính chờ và sai cấp. |
| T01 — kiểm tra | Thử phiếu 10 triệu và 30 triệu, đều đủ chứng từ; nếu đúng hai ca thì đánh dấu toàn bộ phân cấp đã nghiệm thu. |

Một nguồn dữ liệu **độc lập với các thiếu sót của R04** được cung cấp để luyện tính. Có 12 phiếu của mẫu D1 đã được đối chiếu đúng số tiền, chứng từ tại phân đầu và cấp phân lần đầu:

- Tám phiếu đủ điều kiện, đã phân lần đầu và đều bắt đầu xem xét. Trong đó hai phiếu đúng 20 triệu đến trưởng bộ phận, sáu phiếu khác đúng cấp.
- Thời gian chờ tám phiếu, được nguồn độc lập xác nhận đúng hai mốc: **60, 120, 180, 240, 60, 120, 180, 240 phút**.
- Hai phiếu số tiền nguyên dương nhưng thiếu chứng từ vẫn bị phân cấp.
- Một phiếu số tiền 0 và một phiếu số tiền có phần lẻ cũng bị phân cấp.
- Mỗi phiếu chỉ tính một lần phân đầu; dữ liệu chưa đại diện toàn tổ chức. Không có bằng chứng nguyên nhân chờ hay lượt chuyển lại.

Thực hiện:

1. Đi qua kịch bản cơ sở cùng các biến thể 25 triệu thiếu chứng từ, đúng 20 triệu đủ chứng từ, số tiền 0, số có phần lẻ. Tìm sai lệch ở từng tầng.
2. Viết nội dung sửa cho F01 và R01–R04, giữ quy tắc và phạm vi; nêu câu hỏi mở ở G01/C01.
3. Bổ sung bộ kiểm tra thay cho T01 và giải thích giới hạn của walkthrough so với chạy giải pháp.
4. Tính tỷ lệ sai cấp và thời gian chờ trung bình của nhóm đủ điều kiện; báo riêng bốn lỗi đầu vào.
5. Giải thích vì sao không dùng 12 làm mẫu số sai cấp và vì sao không quy toàn bộ thời gian chờ cho lỗi ngưỡng.
6. Lập một chuỗi truy vết ngắn từ mục tiêu đến tiêu chí, dữ liệu và người theo dõi kết quả.

Hãy tự rà chuỗi trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Những sai lệch xuyên tầng**

G01 muốn giữ kiểm soát nhưng R01 làm sai dữ liệu, R02 phân cấp trước chứng từ. C01 nêu năng lực theo dõi nhưng thiếu phân công vận hành và R04 chưa có dữ liệu đúng. F01 thêm tự chấp thuận không có căn cứ, khác phạm vi phân công. R03 dùng `>` thay vì từ ngưỡng. T01 không bao phủ lỗi đầu vào, thứ tự hoặc đúng ranh giới.

G01 còn cần làm rõ “kịp thời”: đoạn nào, mức nền, mức mục tiêu, phạm vi, kỳ và người xác nhận. C01 cần người nhận trách nhiệm theo dõi, phản ứng cùng nguồn hỗ trợ. Một bảng điều khiển chưa tự tạo năng lực hành động.

**2. Sửa nội dung theo căn cứ**

F01: “Tiếp nhận, kiểm tra đầu vào và tự động phân công cấp duyệt khi đủ điều kiện; người có thẩm quyền thực hiện xem xét, không tự chấp thuận khoản chi trong phạm vi này”.

R01: kiểm tra số tiền nguyên dương trước; nếu 0, âm hoặc có phần lẻ, báo không hợp lệ và chưa phân cấp, không tự đổi/làm tròn. R02: sau tiền hợp lệ, nếu thiếu chứng từ trả bổ sung trước chọn cấp. R03: sau đủ hai điều kiện, dưới 20 triệu đến trưởng bộ phận; từ 20 triệu đến giám đốc.

R04: giữ mã phiếu, số tiền/chứng từ tại lần phân đầu, cấp phân đầu, mốc giao hàng đợi và bắt đầu xem xét đúng nghĩa, cùng dấu vết thay đổi cần thiết theo quyền. Cần đặc tả nguồn, cách liên kết, chất lượng dữ liệu và xử lý thiếu. Cấp cuối cùng không thay cho cấp đầu; quyết định không thay bắt đầu xem xét.

Không xóa các dữ liệu cuối hoặc quyết định nếu chúng còn phục vụ nhu cầu khác đã được xác nhận. Cần quản lý ý nghĩa riêng, không dùng nhầm cho phép đo đang xét.

**3. Bộ kiểm tra và giới hạn**

Bổ sung ca 0, âm, phần lẻ; ca tiền không hợp lệ đồng thời thiếu chứng từ để kiểm tra tiền trước; 25 triệu thiếu chứng từ chưa phân cấp; 19.999.999 và 20.000.000 đủ chứng từ đi đúng hai cấp; ca trên ngưỡng và dấu vết lần phân/mốc. Kiểm tra các kênh liên quan theo phạm vi.

Walkthrough xác minh cách tài liệu dự kiến xử lý ca; chạy giải pháp cần bản, môi trường, dữ liệu và kết quả thực tế. Hai ca đúng chỉ hỗ trợ chính các ca đó, không nghiệm thu mọi nhánh. Cần ghi phạm vi được kiểm tra và phần còn mở.

**4. Các phép tính và lỗi riêng**

```text
Phiếu đủ điều kiện đã phân đầu = 8
Phiếu sai cấp = 2
Tỷ lệ sai cấp = 2 / 8 × 100 = 25%

Tổng thời gian chờ = 1.200 phút
Thời gian chờ trung bình = 1.200 / 8 = 150 phút
```

Báo riêng hai phiếu thiếu chứng từ, một phiếu số tiền 0 và một phiếu có phần lẻ lọt vào hàng duyệt. Chúng đáng lẽ chưa được phân cấp, không được gọi là đúng cấp dựa theo số tiền hoặc đưa vào mẫu số để hạ tỷ lệ sai cấp.

Nguồn độc lập trong đề đủ dữ liệu để luyện tính, không chứng minh R04 nháp đã đủ. Trong hệ thống thật chỉ ghi như R04 thì cần bổ sung nguồn hoặc nêu giới hạn, không tự tạo dữ liệu.

**5. Giới hạn nguyên nhân và mức đạt mục tiêu**

Hai phiếu phân sai và các khoảng chờ không cho biết phần chờ do chuyển sai, tải hoặc nguyên nhân khác. Chưa có lượt chuyển lại và dữ liệu phân tách, nên chưa quy toàn bộ 1.200 phút cho lỗi ngưỡng. Cũng chưa có mục tiêu số phút được xác nhận để kết luận 150 phút đạt/không đạt một cam kết cụ thể.

Mẫu cho tỷ lệ 25% trong tám phiếu đủ điều kiện đã xem, chưa đại diện toàn tổ chức. Giữ mẫu số cùng phạm vi, không trộn bốn phiếu chưa đủ điều kiện hoặc suy rộng kết luận.

**6. Chuỗi truy vết minh họa**

```text
G01: xử lý kịp thời, đúng thẩm quyền, giữ kiểm soát
→ C01: kiểm soát đầu vào + phân công đúng + theo dõi/ứng phó
→ F01: kiểm tra và phân công; tính năng dữ liệu theo dõi liên quan
→ R01–R03: trình tự tiền/chứng từ/ngưỡng; R04: dữ liệu đúng nghĩa
→ Tiêu chí: ca lỗi, thiếu chứng từ, sát/đúng ngưỡng và dấu vết
→ Bằng chứng: kết quả trên đúng bản cùng nguồn dữ liệu đã xác minh
→ Sau dùng: người được giao theo dõi chờ, sai cấp, lỗi đầu vào, việc còn chờ
```

Người theo dõi và người quyết định điều chỉnh cần được giao rõ qua cơ chế tổ chức, không tự điền một chức danh là đã hoàn tất. Khi phát hiện lỗi ở bất kỳ tầng nào, cập nhật các đối tượng liên quan và rà lại kịch bản. Tính nhất quán có giá trị khi nó giữ cùng ý nghĩa từ nhu cầu đến hành vi cùng bằng chứng, đồng thời cho thấy phần nào vẫn cần dữ liệu sau sử dụng.