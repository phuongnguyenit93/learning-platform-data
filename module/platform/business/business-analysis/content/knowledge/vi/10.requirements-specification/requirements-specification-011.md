# Sử dụng bảng quyết định, bảng trạng thái và ví dụ dữ liệu thay cho văn bản dài

Một đoạn văn có nhiều “nếu”, “trừ khi” và “sau đó” dễ che mất một tổ hợp điều kiện. Một mô tả như “phiếu được gửi rồi được xử lý” lại chưa cho biết sự kiện nào làm đổi trạng thái hoặc hành vi nào không được phép. Khi dữ liệu có ngưỡng tiền, định danh và thời điểm, ví dụ cụ thể thường làm sai khác lộ rõ hơn nhiều câu giải thích.

BA có thể dùng bảng quyết định để mô tả kết quả theo điều kiện, bảng chuyển trạng thái để mô tả diễn biến theo sự kiện và bảng ví dụ dữ liệu để kiểm tra cách hiểu. Chúng bổ sung cho nhau. Chọn đúng loại bảng giúp giảm lặp và tăng khả năng đối chiếu, nhưng không làm mọi quy tắc tự trở nên đầy đủ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn bảng phù hợp câu hỏi về điều kiện, diễn biến hoặc dữ liệu.
- Lập bảng quyết định với điều kiện rõ, không chồng lấn và không bỏ khoảng quan trọng.
- Lập bảng chuyển trạng thái có sự kiện, điều kiện bảo vệ, kết quả và hành vi liên quan.
- Dùng dữ liệu hợp lệ, không hợp lệ, đúng ngưỡng và đối chiếu để kiểm tra bảng.
- Giữ nguồn, quyền, giả định và phần chưa được quy định khi thay văn bản bằng cấu trúc ngắn gọn.

## 1. Ba loại bảng trả lời ba câu hỏi

| Loại | Câu hỏi chính | Nội dung điển hình | Không tự thay thế |
|---|---|---|---|
| Bảng quyết định | Với tổ hợp điều kiện này, kết quả nào áp dụng? | Điều kiện, khoảng giá trị, kết quả và điều bị ngăn. | Trình tự công việc, sự kiện, quyền và ngoại lệ chưa ghi. |
| Bảng chuyển trạng thái | Khi đối tượng ở trạng thái này và có sự kiện, nó được chuyển đi đâu? | Trạng thái hiện tại, sự kiện, điều kiện, trạng thái sau, hành động. | Toàn bộ bảng điều kiện nghiệp vụ nếu chỉ ghi tên trạng thái. |
| Bảng ví dụ dữ liệu | Những giá trị cụ thể này được hiểu và xử lý ra sao? | Mã, số tiền, chứng từ, thời điểm, kết quả mong đợi/thực tế. | Quy tắc tổng quát, tính đại diện hoặc bằng chứng giải pháp đã chạy. |

Một bảng ngắn không đương nhiên tốt hơn văn bản. Cần một đoạn ngắn nêu phạm vi, cách đọc, nguồn và những điều dùng chung. Tránh rút gọn đến mức người đọc phải tự đoán ký hiệu hoặc ý nghĩa của từng ô.

Ví dụ, bảng có cột “Đúng” chưa nói đúng số tiền, đúng chứng từ hay đúng thẩm quyền. Bảng có dấu “–” chưa nói không quan tâm, không áp dụng, chưa có dữ liệu hay chưa được kiểm tra. Phải định nghĩa ký hiệu trước khi dùng.

## 2. Căn cứ của tình huống duyệt phiếu

Dữ liệu giả lập của mô-đun, số tiền tính bằng đồng Việt Nam. Thực hiện đúng thứ tự:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Số tiền 0, âm hoặc có phần lẻ không đạt điều kiện số nguyên dương. Không tự làm tròn hoặc đổi giá trị để cho qua. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công chưa có nghĩa khoản chi đã được chấp thuận.

Bài dùng các giá trị số, chưa quy định cách chuyển chuỗi người dùng nhập có dấu phân cách thành số. Danh mục chứng từ, sửa phiếu sau phân, ủy quyền và quyết định nội dung chi cũng chưa được cung cấp đầy đủ; phải ghi câu hỏi riêng, không tự tạo chính sách trong bảng.

## 3. Lập bảng quyết định từ quy tắc

### 3.1. Chọn điều kiện cùng kết quả

Đầu tiên xác định câu hỏi: **kết quả kiểm tra và phân cấp của một yêu cầu gửi phiếu là gì?** Các điều kiện cần phân biệt là tiền nguyên dương, chứng từ và khoảng tiền khi đã đủ điều kiện.

Quy ước:

- `Có/Không` là kết quả kiểm tra trong phạm vi quy tắc tương ứng.
- `–` nghĩa điều kiện đó không cần dùng để quyết định dòng này; không phải dữ liệu bằng 0 hoặc một câu trả lời chưa biết.
- Bảng này là đặc tả nghiệp vụ dạng bảng, không phải một bảng DMN thực thi đầy đủ.
- Các dòng được viết loại trừ nhau. Cần giữ riêng thứ tự kiểm tra tiền → chứng từ → cấp; số thứ tự dòng không tự là cơ chế thực thi.

| Mã dòng | Tiền là số nguyên dương? | Đủ chứng từ? | Khoảng tiền dùng khi đủ điều kiện | Kết quả | Phân công duyệt |
|---|---|---|---|---|---|
| D1 | Không | – | – | Số tiền không hợp lệ. | Không tạo. |
| D2 | Có | Không | – | Trả lại để bổ sung chứng từ. | Chưa chọn cấp, không tạo. |
| D3 | Có | Có | Dưới 20.000.000 đồng. | Phân trưởng bộ phận. | Cấp trưởng bộ phận. |
| D4 | Có | Có | Từ 20.000.000 đồng. | Phân giám đốc. | Cấp giám đốc. |

D1 không cần dữ kiện chứng từ để chọn kết quả lỗi tiền. D2 không chọn cấp theo ngưỡng dù số tiền có thể lớn. D3, D4 chỉ dùng khi hai điều kiện trước đã đạt.

### 3.2. Thứ tự vẫn phải được nói rõ

Cách diễn đạt bổ sung:

```text
Khi nhận yêu cầu gửi phiếu:
  1. Kiểm tra tiền nguyên dương; không đạt thì kết thúc nhánh đầu vào không hợp lệ.
  2. Nếu tiền đạt, kiểm tra chứng từ; thiếu thì trả bổ sung, chưa phân cấp.
  3. Chỉ khi đủ cả hai điều kiện, áp dụng ngưỡng để chọn một cấp.
```

Đây là giả mã mô tả ý nghĩa, không phải thiết kế chi tiết. Với dữ liệu không đúng kiểu, không được yêu cầu một phép so sánh tiền trước khi xử lý đầu vào phù hợp. Khi chuyển sang bảng quyết định thực thi hoặc DMN, cần phân tích kiểu dữ liệu, kết quả kiểm tra và chính sách áp dụng đúng ký pháp; không chỉ chép bảng vào công cụ rồi mặc định trình tự đã được bảo vệ.

### 3.3. Kiểm tra không chồng lấn và đủ bao phủ

- Một số nguyên dương đủ chứng từ không thể vừa dưới vừa từ 20 triệu.
- Đúng 20 triệu thuộc D4; không dùng “trên” để bỏ ranh giới.
- Mọi số không nguyên dương thuộc D1 trong dữ liệu số của bài, không cần tự gán vào một cấp.
- Thiếu chứng từ khi tiền hợp lệ thuộc D2, không đồng thời đi D3/D4.
- Nếu một giá trị chưa có nghĩa rõ, ghi câu hỏi về dữ liệu thay vì tạo một dòng “khác: cứ cho qua”.

Một bảng có cùng điều kiện nhưng hai kết quả khác cần được xử lý: có thể sai nội dung, thiếu một điều kiện hoặc đang dùng nhiều quy tắc không đồng nhất. Không lấy dòng xuất hiện trước làm đáp án khi chưa có căn cứ cho cơ chế đó.

## 4. Lập bảng chuyển trạng thái

Trạng thái mô tả tình trạng có ý nghĩa của một đối tượng tại một thời điểm. Sự kiện cùng điều kiện quyết định việc chuyển; hành động đi kèm có thể tạo thông báo, phân công hoặc dấu vết.

### 4.1. Những cột cần thiết

| Cột | Cần nói rõ |
|---|---|
| Trạng thái hiện tại | Đối tượng bắt đầu từ đâu, nghĩa trạng thái là gì? |
| Sự kiện | Người dùng, hệ thống hoặc nguồn nào tạo sự kiện? |
| Điều kiện bảo vệ | Chỉ khi nào chuyển này được phép? |
| Trạng thái sau | Tình trạng có ý nghĩa sau xử lý. |
| Hành động/kết quả | Dữ liệu, thông báo, phân công hoặc điều bị ngăn. |
| Nguồn/câu hỏi | Căn cứ đã có hay nội dung còn cần xác nhận? |

Không dùng “đã duyệt” cho cả đã phân công, đã xem xét và đã chấp thuận. Một từ mơ hồ trong bảng trạng thái có thể làm sai cả giao diện, báo cáo và tích hợp.

### 4.2. Mô hình đề xuất minh họa

Các tên trạng thái cùng cách gửi lại dưới đây là **đề xuất mô hình hóa để luyện tập**, chưa phải toàn bộ chính sách vận hành của mô-đun. Trong bối cảnh thật, cần xác nhận danh tính phiếu/phiên bản khi gửi lại, quyền chỉnh sửa và cách đếm vòng. Các quy tắc tiền/chứng từ/ngưỡng vẫn giữ nguyên.

Định nghĩa nhóm trạng thái chuẩn bị `P` gồm: `Đang chuẩn bị`, `Cần sửa số tiền`, `Cần bổ sung chứng từ`. Khi gửi từ một trạng thái thuộc P trong mô hình này, luồng kiểm tra bắt đầu lại từ tiền; không tự coi chứng từ hoặc số tiền lần trước còn hợp lệ sau khi dữ liệu thay đổi.

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái sau | Hành động/kết quả |
|---|---|---|---|---|
| Thuộc P. | Gửi để kiểm tra và phân cấp. | D1. | Cần sửa số tiền. | Trả lỗi tiền, không tự đổi giá trị, không phân công. |
| Thuộc P. | Gửi để kiểm tra và phân cấp. | D2. | Cần bổ sung chứng từ. | Trả bổ sung trước chọn cấp, không phân công. |
| Thuộc P. | Gửi để kiểm tra và phân cấp. | D3. | Chờ trưởng bộ phận xem xét. | Tạo phân công trưởng bộ phận, ghi mốc giao cùng dữ liệu liên quan. |
| Thuộc P. | Gửi để kiểm tra và phân cấp. | D4. | Chờ giám đốc xem xét. | Tạo phân công giám đốc, ghi mốc giao cùng dữ liệu liên quan. |
| Chờ trưởng bộ phận xem xét. | Người được phân đúng quyền bắt đầu xem xét. | Đúng phân công hiện hành, theo nguồn sự kiện đã xác nhận. | Đang xem xét. | Ghi mốc thực sự bắt đầu xem xét cùng vai trò. |
| Chờ giám đốc xem xét. | Người được phân đúng quyền bắt đầu xem xét. | Đúng phân công hiện hành, theo nguồn sự kiện đã xác nhận. | Đang xem xét. | Ghi mốc thực sự bắt đầu xem xét cùng vai trò. |

`Đang xem xét` không đồng nghĩa chấp thuận. Các chuyển sang chấp thuận/từ chối, sửa tiền sau phân, người thay thế và đóng phiếu chưa được dữ kiện mô tả; cần phân tích riêng. Không tự thêm các chuyển đó chỉ để sơ đồ có một điểm kết thúc đẹp.

Mở danh sách công việc chưa tự là sự kiện bắt đầu xem xét. Nếu hệ thống chỉ ghi mốc mở danh sách, cần xác minh khoảng trống thay vì gọi đó là mốc đúng nghĩa.

### 4.3. Chuyển không có trong bảng nghĩa là gì?

Cần phân biệt **bị cấm theo quy tắc**, **ngoài phạm vi mô hình** và **chưa được phân tích**. Một bảng rút gọn không đủ để mặc định mọi chuyển không liệt kê đều được phép hoặc đều bị cấm.

Ví dụ, “phiếu đang chờ giám đốc được đổi tiền rồi tự chuyển trưởng bộ phận” chưa được đề xuất mô hình này quy định. Cần hỏi quyền sửa, đánh giá lại, lịch sử và trách nhiệm. Không chọn kết quả theo cảm giác để lấp ô trống.

## 5. Dùng ví dụ dữ liệu để kiểm tra hai bảng

Một ví dụ cần dữ kiện đủ ảnh hưởng kết quả: giá trị, đơn vị, trạng thái chứng từ và bối cảnh. Có thể ghi dòng quyết định cùng kết quả mong đợi để truy vết.

| Ví dụ | Số tiền (đồng) | Chứng từ | Dòng | Kết quả mong đợi |
|---|---:|---|---|---|
| V1 | `0` | Thiếu | D1 | Cần sửa số tiền, chưa phân công; kiểm tra tiền trước. |
| V2 | `-1` | Đủ | D1 | Cần sửa số tiền, chưa phân công. |
| V3 | `1000.5` | Đủ | D1 | Cần sửa số tiền, không làm tròn, chưa phân công. |
| V4 | `25000000` | Thiếu | D2 | Cần bổ sung chứng từ, chưa chọn cấp. |
| V5 | `19999999` | Đủ | D3 | Chờ trưởng bộ phận xem xét. |
| V6 | `20000000` | Đủ | D4 | Chờ giám đốc xem xét. |
| V7 | `1` | Đủ | D3 | Chờ trưởng bộ phận xem xét. |
| V8 | `25000000` | Đủ | D4 | Chờ giám đốc xem xét. |

Dấu chấm ở `1000.5` biểu diễn phần thập phân. Một đồng là số nguyên dương, chưa có quy tắc mức tối thiểu khác trong bài.

V4 và V8 cùng số tiền, khác chứng từ, giúp kiểm tra việc chưa chọn cấp trước khi đủ đầu vào. V5/V6 kiểm tra ranh giới. V1 kiểm tra thứ tự khi hai điều kiện không đạt. Mỗi ví dụ trả lời một câu hỏi cụ thể, không chỉ làm bảng dài hơn.

### Ví dụ diễn biến

Theo mô hình đề xuất, phiếu đang `Cần bổ sung chứng từ` được gửi lại với tiền 0 phải đi D1 về `Cần sửa số tiền`, chưa phân công. Không được mặc định chỉ kiểm tra chứng từ vì lần trước phiếu thiếu chứng từ.

Đây là kiểm tra tính nhất quán của mô hình gửi lại đã đề xuất; trước áp dụng thật phải chốt quy tắc vòng gửi, phiên bản và lịch sử. Ví dụ không tự quyết định mỗi lần gửi là một phiếu mới hoặc cách tính các chỉ số cho nhiều vòng.

## 6. Liên kết bảng với phép đo và bằng chứng

Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu trong phạm vi đã chốt; sửa lại không xóa sai ban đầu. Nếu mẫu số bằng 0, tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc quyết định còn gồm xử lý, không thay cho bắt đầu xem xét; chuẩn bị/bổ sung nằm ngoài hàng đợi và cần đo riêng nếu liên quan mục tiêu.

Bảng quyết định cho biết cấp đúng và việc chưa được phân công. Bảng trạng thái cho biết những chuyển có thể phát sinh mốc. Bảng dữ liệu giúp tính cùng đối chiếu. Cả ba phải cùng dùng định nghĩa, mã phiếu, điều kiện tại phân đầu và nguồn thời gian đúng nghĩa.

Khi chạy kiểm tra, ghi phiên bản quy tắc/yêu cầu, bản giải pháp, môi trường, vai trò, đầu vào, hành động, kết quả mong đợi và thực tế. Bảng đáp án được thảo luận đúng chưa là bằng chứng phần mềm thực thi đúng hoặc đã được phát hành.

## 7. Ví dụ độc lập: bảng giao dịch khác bảng thông điệp

Đơn hàng giả lập **900.000 đồng** có hai yêu cầu hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Giả sử hai yêu cầu độc lập đã thành công một lần, bản gửi lại không tạo khoản hoàn mới:

| Lần gửi | Mã yêu cầu | Số tiền | Đóng góp vào tổng hoàn thành công |
|---|---|---:|---:|
| S1 | R01 | 300.000 | 300.000 |
| S2 | R02 | 200.000 | 200.000 |
| S3 | R02 | 200.000 | Không cộng thêm. |

Tổng đúng 500.000 đồng, phần giá trị đơn hàng chưa hoàn 400.000 đồng. Bảng phải giữ định danh, không khử trùng theo số tiền; hai yêu cầu khác có thể cùng giá trị. Cần tách trạng thái `đã nhận yêu cầu` khỏi `hoàn thành công`, cùng cách tra cứu khi kết quả chưa rõ và xử lý gửi đồng thời.

Với API giao hàng, bảng đối soát dùng **mã vận đơn và mã sự kiện**. Cần cột thời điểm xảy ra, thời điểm nhận, lần nhận và nguồn tham chiếu để nhìn thấy sai thứ tự, trùng, thiếu. Không lấy số dòng nhận làm số sự kiện khác nhau, không tự tạo sự kiện thất lạc chỉ vì chuỗi mẫu thường có bước đó.

Các bối cảnh này độc lập với duyệt phiếu. Cùng kỹ thuật lập bảng không có nghĩa áp chung quy tắc tiền, trạng thái hoặc mã định danh.

## 8. Những lỗi bảng cần rà soát

| Lỗi | Dấu hiệu | Cách xử lý |
|---|---|---|
| Khoảng chồng lấn. | Một dòng “đến 20 triệu”, dòng khác “từ 20 triệu”. | Xác nhận ngưỡng và dùng điều kiện loại trừ đúng. |
| Khoảng trống. | Dưới 20 triệu và trên 20 triệu, thiếu đúng ngưỡng. | Bổ sung theo căn cứ, dùng ví dụ đúng 20 triệu. |
| Ký hiệu mơ hồ. | Ô trống hoặc dấu gạch có nhiều nghĩa. | Viết chú giải, tách không áp dụng với chưa biết. |
| Trình tự ngầm. | Có đủ dòng nhưng phân cấp chạy trước chứng từ. | Đặc tả cổng điều kiện và thứ tự rõ. |
| Trạng thái trộn nghĩa. | “Đã duyệt” dùng cho phân công và chấp thuận. | Tách nghĩa, nguồn và sự kiện chuyển. |
| Mất điều kiện trong ví dụ. | Số tiền có nhưng không biết chứng từ. | Ghi đủ dữ kiện trước xác định đáp án. |
| Tạo chính sách ở ô còn thiếu. | Người bận thì chuyển bất kỳ người khác. | Ghi câu hỏi cùng nguồn có thẩm quyền. |
| Đếm trùng. | Bản gửi lại hoặc thẻ ví dụ bị coi là giao dịch mới. | Giữ mã cùng đơn vị phân tích rõ. |
| Đồng bộ không đủ. | Bảng sửa, văn bản và ca kiểm tra còn quy tắc cũ. | Quản lý phiên bản, liên kết và rà đối tượng bị ảnh hưởng. |

Không cần xóa toàn bộ văn bản. Giữ phần giải thích về mục đích, phạm vi, cách đọc, nguồn và ngoại lệ; dùng bảng cho phần có cấu trúc. Một nhóm có thể kết hợp bảng, sơ đồ và ví dụ, miễn không tạo nhiều nguồn chính thức mâu thuẫn.

## 9. Bài thực hành: bảng ngắn nhưng sai ở đâu?

### Đề bài

Dùng căn cứ mục 2. Một bản nháp:

| Dòng | Điều kiện | Kết quả |
|---|---|---|
| X1 | Số tiền đến 20 triệu. | Trưởng bộ phận. |
| X2 | Số tiền từ 20 triệu. | Giám đốc. |
| X3 | Thiếu chứng từ. | Cấp đã chọn nhắc bổ sung sau. |
| X4 | Số tiền có phần lẻ. | Làm tròn rồi tiếp tục. |

Bảng trạng thái nháp chỉ ghi `Mới → Đã duyệt → Xong`, không có sự kiện, điều kiện hoặc định nghĩa. Một thành viên nói: “Cứ xử lý theo thứ tự dòng, bảng đủ ngắn là đủ đặc tả”.

Các yêu cầu thực hành:

1. Chỉ ra chồng lấn, thiếu bao phủ, sai thứ tự và thay đổi dữ liệu không có căn cứ.
2. Thay X1–X4 bằng bảng quyết định giữ đủ quy tắc; giải thích ký hiệu và thứ tự.
3. Dùng mô hình trạng thái đề xuất ở mục 4, xác định kết quả V1–V8 và một ca gửi lại từ `Cần bổ sung chứng từ` nhưng tiền mới bằng 0. Ghi rõ giới hạn mô hình.
4. Nêu ít nhất ba câu hỏi còn mở trước áp dụng mô hình trạng thái vào hệ thống thật.
5. Tính chỉ số từ nhật ký độc lập dưới đây; so cấp thực tế với bảng quyết định.

Nhật ký giả lập thuộc V5–V8. Mỗi phiếu chỉ có một lần phân cấp đầu, tất cả đã bắt đầu xem xét, cùng ngày D1 và múi giờ. Không có phiếu khác trong bộ đo này. Dữ liệu tiền/chứng từ của V5–V8 đúng bảng mục 5.

| Phiếu | Cấp phân lần đầu thực tế | Giao hàng đợi | Bắt đầu xem xét |
|---|---|---|---|
| V5 | Trưởng bộ phận | 08:00 | 09:00 |
| V6 | Trưởng bộ phận | 08:30 | 10:30 |
| V7 | Trưởng bộ phận | 09:00 | 12:00 |
| V8 | Giám đốc | 09:30 | 13:30 |

Không có dữ liệu nguyên nhân chờ, việc chuyển lại, toàn bộ tổ chức hoặc vận hành sau sửa. Không gán thời gian từ bảng này cho V1–V4.

Hãy tự lập bảng và tính trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Lỗi của bản nháp**

X1 và X2 cùng bao gồm đúng 20 triệu, cho hai kết quả khác; X1 còn có thể chứa 0, số âm hoặc phần lẻ nếu không giới hạn. X3 phân cấp trước bổ sung, trái quy tắc. X4 làm tròn trái điều kiện số nguyên. Bảng chưa có kết quả chặn tiền không hợp lệ và chưa gắn điều kiện đủ chứng từ vào việc phân cấp.

Chọn dòng đầu không sửa được căn cứ sai. Nếu dùng X1 trước, đúng 20 triệu vẫn sai cấp; nếu dùng X2 trước, thiếu chứng từ vẫn có thể được phân. Cần sửa điều kiện cùng thứ tự, không chỉ đổi thứ tự hàng.

`Mới → Đã duyệt → Xong` không cho biết phân công, xem xét hay chấp thuận, cũng không có nhánh lỗi/thiếu. Nó chưa đủ làm bảng chuyển trạng thái có thể đối chiếu.

**2. Bảng sửa và kết quả**

D1–D4 ở mục 3 là một bảng sửa phù hợp. Giữ thứ tự tiền → chứng từ → cấp bằng phát biểu bổ sung, không dựa riêng số dòng. Dấu “–” là điều kiện không dùng ở nhánh đó, không phải giá trị rỗng cần đoán.

V1–V3 về cần sửa tiền, chưa phân công; V1 còn chứng minh kiểm tra tiền trước khi xét thiếu chứng từ. V4 cần bổ sung, chưa chọn cấp. V5/V7 chờ trưởng bộ phận; V6/V8 chờ giám đốc theo mô hình đề xuất. Ca gửi lại tiền 0 quay về cần sửa tiền sau kiểm tra đầu tiên, không chỉ kiểm tra lại chứng từ.

Tên trạng thái và cách gửi lại là đề xuất học tập đã nêu; quy tắc tiền/chứng từ/ngưỡng là căn cứ bắt buộc. Không tự coi mô hình đã xác nhận chính sách toàn bộ vòng đời.

**3. Câu hỏi trước áp dụng thật**

Cần làm rõ ai xác nhận đủ chứng từ và danh mục nào áp dụng; gửi lại giữ mã/phiên bản nào, kiểm tra lại và đếm vòng thế nào; ai có quyền sửa tiền sau phân, khi nào đánh giá lại cấp; ủy quyền khi người duyệt vắng; sự kiện bắt đầu xem xét lấy từ đâu; các chuyển chấp thuận/từ chối và quyền tương ứng. Chuyển câu hỏi đến đúng chủ quy trình, dữ liệu hoặc nhóm hệ thống theo nội dung.

Không tự điền một cơ chế để bảng có mọi ô. Điều chưa biết phải có người theo dõi và mốc trước quyết định liên quan.

**4. Tính và đối chiếu nhật ký**

```text
V5: 09:00 − 08:00 = 60 phút, đúng cấp.
V6: 10:30 − 08:30 = 120 phút, sai cấp; đúng 20 triệu phải giám đốc.
V7: 12:00 − 09:00 = 180 phút, đúng cấp.
V8: 13:30 − 09:30 = 240 phút, đúng cấp.

Thời gian chờ trung bình = (60 + 120 + 180 + 240) / 4 = 150 phút.
Tỷ lệ sai cấp = 1 / 4 × 100 = 25%.
```

Cả bốn đủ điều kiện. Thời gian V6 là chờ thực tế tại cấp đã phân, vẫn được tính trong phạm vi; không bỏ phiếu vì phân sai. V1–V4 không thuộc bộ đo hàng đợi này, không thêm vào mẫu số hoặc gán bằng 0. Bảng ví dụ thể hiện kết quả mong đợi cho V1–V4, không phải bằng chứng chúng đã lọt vào hàng duyệt.

Mẫu cho một sai lệch đã có căn cứ, chưa chứng minh tỷ lệ toàn tổ chức hoặc phần chờ nào do sai cấp. Chưa có mức mục tiêu trong đề để khẳng định 150 phút vi phạm một cam kết. Bảng có ích khi giữ rõ điều kiện, diễn biến và dữ liệu, đồng thời giới hạn kết luận đúng với nguồn đang có.