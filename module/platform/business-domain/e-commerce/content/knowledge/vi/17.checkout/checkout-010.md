# Xử lý khách xác nhận khi giá, phí hoặc lịch giao đã thay đổi

> **Trọng tâm bài học:** Phân tích một lần xác nhận gắn với đúng bản giá, phí, phần hàng và lịch giao mà khách đã xem. **Nguyên tắc cốt lõi:** Không dùng sự đồng ý cũ để nhận điều kiện mới; phải kiểm phạm vi bảo lưu, khả năng giữ nguồn và kết quả của chính ý định trước khi tạo cam kết hoặc xử lý tiền.

## Mục tiêu học tập

- Phân biệt bản đề nghị mua, hành động khách xác nhận và quyết định cửa hàng chấp nhận; chỉ ra mốc hiệu lực của từng cam kết.
- Lập bảng đối chiếu giá, phân bổ ưu đãi, phí và lịch cũ/mới để xác định trường hợp phải xin đồng ý lại.
- Tính tiền phải trả và quyền hoàn từng đơn vị theo bản thực sự được chấp nhận, kể cả khi hai bản có tổng bằng nhau.
- Thiết kế kết quả cho xác nhận lặp, kết quả chưa rõ và cạnh tranh hàng hoặc suất giao cuối mà không nhân đơn, giữ hay khoản thu.
- Viết tiêu chí nghiệm thu cho biên hết hạn, thu muộn và thay đổi sau chấp nhận; đối chiếu được tiền, lượng và lịch theo từng nhánh.

## 1. Một lần bấm xác nhận chỉ có nghĩa với nội dung khách đã thấy

Khách đọc bản tổng kết, thấy tổng phải trả 1.120.000đ và lịch giao sáng mai, rồi bấm **Xác nhận mua**. Trong khoảng từ lúc màn hình được dựng đến lúc cửa hàng tiếp nhận đề nghị, giá một sản phẩm có thể đã đổi, phí giao được tính lại hoặc suất giao sáng mai vừa hết. Không thể coi nút bấm ấy là sự đồng ý với bất kỳ kết quả nào hệ thống tính ra sau đó.

Bài toán không chỉ là phát hiện “giá cũ”. Cần xác định bốn việc: khách xác nhận bản nào, cửa hàng đang có quyền nhận bản nào, những nguồn hữu hạn nào đã được cam kết và kết quả nào phải trả lại nếu đề nghị không còn phù hợp. Đơn được tạo trên bản lai có thể đúng tổng tiền nhưng sai lịch giao, sai phân bổ hoàn hoặc sai số lượng đã giữ.

Ba khái niệm phải được tách rõ:

- **Nội dung đề nghị mua:** tập hàng, cấu hình, lượng, từng lớp giảm, phí, tổng, nơi nhận, phương thức trả và nội dung lịch giao mà khách chuẩn bị đồng ý.
- **Sự xác nhận của khách:** hành động gắn với đúng bản nội dung, không phải quyền sửa tùy ý các điều kiện trong tương lai.
- **Sự chấp nhận của cửa hàng:** quyết định nhận đề nghị theo chính sách đã công bố và khả năng đáp ứng thực tế. Chấp nhận không mặc nhiên đồng nghĩa đã thu đủ tiền hoặc đã giao.

Chính sách có thể cho phép bảo lưu một số điều kiện trong một khoảng thời gian. Khi đó, “dữ liệu hiện tại khác” không đủ để từ chối bản cũ: phải kiểm tra phạm vi bảo lưu. Ngược lại, còn nhìn thấy một mã báo giá chưa chứng minh mọi giá, phí, lượt ưu đãi, hàng và suất giao đều đã được bảo đảm.

Đầu ra cần thiết là một kết quả mua có thể giải thích: **đã nhận đúng bản**, **cần xác nhận lại bản thay thế**, **không thể tiếp tục với tập hiện tại**, hoặc **chưa xác định được kết quả của chính đề nghị đã gửi**. Mỗi kết quả kéo theo cách xử lý tiền, tồn và quyền khác nhau.

## 2. Xác định chính xác điều gì đã thay đổi

Không dùng một cờ `checkout_changed` để thay cho toàn bộ phân tích. Sự khác biệt phải có đối tượng, phạm vi và tác động cụ thể.

| Nhóm điều kiện | Ví dụ thay đổi | Câu hỏi nghiệp vụ phải trả lời |
|---|---|---|
| Giá hàng | Bình tăng từ 300.000đ lên 320.000đ | Giá có được bảo lưu? Áp cho một hay mọi đơn vị? Có đổi nền ưu đãi? |
| Ưu đãi | Mã hết kỳ, đổi tập được giảm hoặc hết lượt | Quyền đã được giữ chưa? Mức giảm mới phân bổ vào dòng nào? |
| Phí | Phí giao tăng, thêm phụ phí hoặc mất hỗ trợ giao | Cấu phần nào tăng, ai chịu và có phương án không phát sinh phần đó không? |
| Lịch giao | Hết suất sáng, ngày dự kiến lùi hoặc đổi khoảng hẹn | Đó là dự kiến hay lịch được hứa? Khách có thể chọn lại hay nhận từng phần? |
| Nguồn hàng | Kho đang chọn không còn đủ lượng | Có phương án khác tương đương không? Đổi kho có đổi phí/lịch hay tập mua không? |
| Phạm vi mua | Một dòng không còn được nhận hoặc cấu hình bị đổi | Khách có chấp nhận mua phần còn lại hoặc thay thế không? |
| Nguồn trả | Số dư hoặc điểm không còn đủ | Số tiền cần trả bằng nguồn khác có đổi dù nghĩa vụ tổng không đổi? |

Chỉ số “tổng tiền không đổi” không chứng minh đề nghị không đổi. Bớt 20.000đ ở hàng nhưng thêm 20.000đ vào phí có thể giữ nguyên tổng trong khi quyền hoàn khi trả hàng đã khác. Tương tự, cùng 45.000đ phí nhưng một phương án giao thứ Sáu, phương án khác giao thứ Hai là hai nội dung thực hiện khác nhau.

Đối với lịch giao, cần ghi rõ đơn vị được hẹn: toàn tập mua, nhóm nhà bán, phần lượng lấy từ một nguồn hay từng kiện. Nếu chỉ một phần đổi lịch, đừng mô tả “đơn đổi sang chiều thứ Hai” khi các món còn lại vẫn được giao đúng sáng thứ Bảy. Nhưng cũng không được dùng dòng “một sản phẩm đổi lịch” để che việc khách không còn nhận đủ bộ vào thời điểm họ cần.

Cùng một SKU có thể có nhiều dòng khác nhà bán hoặc cấu hình. So sánh theo định danh dòng và đơn vị đã chọn, không theo tên sản phẩm hoặc vị trí hiển thị. Nếu cửa hàng đề xuất thay hàng, phải thể hiện đó là một phương án mới, không sửa âm thầm mã hàng trong bản khách đã xác nhận.

## 3. Chọn mốc quyết định và tách các đồng hồ

Một hành trình có thể có các mốc: dựng nội dung, khách xem, khách bấm, đề nghị tới nơi nhận, kiểm tra điều kiện, giữ nguồn lực, chấp nhận, thu tiền và giao. Phải chỉ rõ mốc nào quyết định hiệu lực trong chính sách mẫu, thay vì dùng từ mơ hồ “lúc đặt”.

Trong các ca chính của bài, cửa hàng kiểm tra điều kiện tại **mốc chấp nhận được ghi nhận bởi cửa hàng**. Thời gian bấm trên thiết bị chỉ là dữ kiện hành trình; không dùng đồng hồ trình duyệt làm bằng chứng còn hạn. Đây là lựa chọn của ca mẫu, không phải khẳng định mọi cửa hàng đều phải chọn cùng một mốc.

| Đồng hồ | Điều nó giới hạn | Điều nó không tự quyết định |
|---|---|---|
| Hạn sử dụng bản đề nghị | Khoảng được gửi hoặc xin nhận theo hợp đồng của bản | Không tự giữ hàng, lượt mã hoặc suất giao |
| Hiệu lực giá/quyền | Khi nào được xét giá và ưu đãi; điều kiện bảo lưu | Không chứng minh đã thu tiền hoặc đã xuất hàng |
| Hạn giữ nguồn lực | Thời gian lượng hàng/lượt/suất được dành cho một ý định | Không cho phép tự thay giá của đơn đã nhận |
| Hạn chờ trả tiền | Khi nào một đơn chưa thu được xử lý hết chờ | Không phải hạn giao, hạn báo giá hoặc hạn của mọi cam kết |

Quy định rõ biên. Nếu bản được dùng trong khoảng `[09:00, 09:15)`, 09:15:00 không còn nằm trong khoảng đó. Nếu một đề nghị đã được chấp nhận hợp lệ lúc 09:14:59, đọc lại kết quả lúc 09:15:01 không phải tạo đề nghị mới và không được từ chối chỉ vì bản nguồn vừa hết hạn.

Lịch giao cũng có ít nhất hai loại thời gian. **Ngày khách muốn nhận** là đầu vào nhu cầu; **khoảng cửa hàng đã chấp nhận giao** là đầu ra cam kết. Cần phân biệt ngày dự kiến, khoảng giờ hẹn, thời hạn giao chậm nhất và điều kiện phụ thuộc như chờ thanh toán đúng hạn. Không tự biến “dự kiến 1–2 ngày” thành hẹn chắc 09:00 ngày hôm sau.

Nếu đã thu đủ đúng hạn và chuyển đơn sang phục vụ, tác vụ hết hạn chờ thu cũ không được giải phóng hàng hoặc suất giao đang phục vụ. Việc giữ chuyển sang nghĩa vụ thực hiện phải được thể hiện như một lần chuyển, không đồng thời tính cả giữ tạm lẫn nghĩa vụ đơn thành hai lần chiếm cùng một hàng.

## 4. Viết hợp đồng xử lý thay đổi trước khi thiết kế nút xác nhận

Một hợp đồng nghiệp vụ tối thiểu cần trả lời:

1. Những thành phần nào của đề nghị được bảo lưu, đến lúc nào và dưới điều kiện nào?
2. Mốc nào dùng để quyết định bản có thể được nhận?
3. Thay đổi nào buộc dựng bản mới và xin khách đồng ý lại?
4. Khi có nhiều phương án, có cho mua phần đủ, đổi dịch vụ, đổi lịch hoặc quay về sửa giỏ không?
5. Cửa hàng nhận toàn bộ tập khách chọn hay cho chấp nhận một phần? Nếu một phần thì khách đã chọn cơ chế đó ở đâu?
6. Cách xử lý giữ cũ khi dựng bản thay thế, khi khách không tiếp tục và khi đề nghị trước còn chưa rõ kết quả là gì?
7. Nếu đã có tiền thực nhận nhưng không thể tiếp tục, nghĩa vụ tiền được ghi nhận và đối soát thế nào?

Ca mẫu trong bài dùng chính sách thận trọng: mọi thay đổi có ý nghĩa về hàng, phân bổ tiền, phí, nguồn trả hoặc cam kết giao đều cần một bản khách đồng ý rõ ràng trước khi nhận. Không coi việc giá giảm, tổng giảm hoặc lịch sớm hơn là quyền tự thay đề nghị. Một doanh nghiệp có thể chọn cách tự áp thay đổi có lợi trong phạm vi đã được khách cho phép, nhưng phải đặc tả chính phạm vi đó; không suy ra quyền này từ việc khách từng bấm xác nhận.

Bảo lưu không phải một thuộc tính có/không cho cả checkout. Ví dụ, hợp đồng có thể bảo lưu giá hàng và mã M100 nhưng không bảo lưu phí giao hoặc suất giao. Khi đó, thay phí phải tính lại, còn phần tiền hàng được bảo lưu không được đổi sang bảng giá hiện tại. Nếu mã không nằm trong phạm vi bảo lưu thì phải xét riêng mã, không dùng nhãn “bảo lưu giá” để hứa cả quyền mã.

| Trạng thái đề nghị | Điều kiện phát hiện | Kết quả phù hợp |
|---|---|---|
| Chưa chấp nhận, bản không thay đổi và đủ nguồn | Toàn bộ điều kiện cần nhận khớp | Nhận đúng bản và trả một kết quả ổn định |
| Chưa chấp nhận, có thay đổi được phép đề xuất | Có phương án thay thế đủ dữ kiện | Trả so sánh cũ/mới và yêu cầu chọn, đồng ý lại |
| Chưa chấp nhận, không có phương án đáp ứng | Thiếu nguồn hoặc không thể phục vụ tập yêu cầu | Không nhận tập đó; cho quay lại sửa hoặc kết thúc |
| Đề nghị cũ chưa rõ kết quả | Mất kết nối sau khi gửi | Đối chiếu cùng đề nghị; không tạo mua mới hoặc giải phóng mù |
| Đã chấp nhận | Chỉ bảng giá hoặc lịch quảng bá hiện tại đổi | Đọc cam kết đã nhận; muốn đổi phải có quy trình sửa đơn riêng |

## 5. Sản phẩm mẫu: giá, phí và lịch cùng đổi trước khi nhận đơn

### 5.1. Bộ dữ kiện và bản Q17 khách đã thấy

Khách K17 chọn toàn bộ ba dòng, gồm A × 2, B × 1 và C × 1. Hàng bán theo chiếc. Chương trình M100 giảm 100.000đ khi tiền A/B trước mã đạt ít nhất 1.000.000đ; C không được xét ngưỡng và không nhận giảm. Phân bổ mã theo tỷ trọng tiền A/B, đến đơn vị đồng; phần dư theo số lẻ giảm dần, hòa thì theo định danh đơn vị ổn định.

Toàn bộ giờ của ca Q17/Q18 dùng UTC+7. Q17 được dựng 09:00 ngày 12/05/2027, dùng đến trước 09:15. Trong ca chính, bản này **không bảo lưu** giá, phí hoặc suất giao; cửa hàng phải kiểm lại tại mốc chấp nhận. Lịch được đề xuất là 13/05/2027, 09:00–12:00. Khách chưa có đơn và chưa trả tiền.

| Dòng | Lượng | Đơn giá trước mã | Thành tiền trước mã | M100 phân bổ | Tiền hàng sau mã |
|---|---:|---:|---:|---:|---:|
| L-A | 2 | 300.000đ | 600.000đ | 60.000đ | 540.000đ |
| L-B | 1 | 400.000đ | 400.000đ | 40.000đ | 360.000đ |
| L-C | 1 | 200.000đ | 200.000đ | 0đ | 200.000đ |
| Tổng | 4 | — | 1.200.000đ | 100.000đ | 1.100.000đ |

Phí giao Q17 là 20.000đ. Tổng phải trả **1.120.000đ**. Mỗi A có tiền hàng ròng 270.000đ. Đây là phân bổ của Q17, chưa phải lịch sử của một đơn được nhận.

### 5.2. Thay đổi xảy ra khi màn hình cũ còn mở

Lúc 09:03, giá A đổi thành 320.000đ. Phí giao theo cùng địa chỉ và dịch vụ đổi thành 45.000đ. Suất sáng 13/05 không còn; phương án đáp ứng được là 14/05/2027, 14:00–18:00. Giá B/C và chính sách M100 không đổi. Cửa hàng vẫn có thể giữ đủ A:2/B:1/C:1 khi đề nghị mới được chấp nhận, nhưng chưa dành riêng cho K17.

Khách bấm xác nhận Q17 lúc 09:04. Yêu cầu đến cửa hàng 09:04:01. Q17 chưa hết hạn thời gian, nhưng các điều kiện không bảo lưu của nó đã khác. Không được nhận bản cũ rồi âm thầm tạo đơn giá mới; cũng không thể lấy một mình tổng 1.120.000đ làm sự đồng ý với lịch mới.

Bản Q18 thay thế có phép tính:

```text
Nền A/B mới                  640.000 + 400.000 = 1.040.000đ
M100 cho hai A lý tưởng       100.000 × 640.000 / 1.040.000
                             = 61.538,461538...đ
M100 cho B lý tưởng           38.461,538461...đ
Phân bổ nguyên đồng          Hai A 61.538đ; B 38.462đ
Mỗi A                        Giảm 30.769đ; ròng 289.231đ
B                            Giảm 38.462đ; ròng 361.538đ
C                            Ròng 200.000đ
Tiền hàng ròng Q18           578.462 + 361.538 + 200.000
                             = 1.140.000đ
Phí giao mới                 45.000đ
Tổng Q18                     1.185.000đ
```

Chênh lệch tổng **65.000đ** gồm tiền hàng trước mã tăng 40.000đ và phí tăng 25.000đ; tổng mã vẫn 100.000đ. Phân bổ mã trên từng món đã đổi theo nền mới. Không cộng 65.000đ vào một dòng “phụ phí điều chỉnh” để giữ các dòng gốc sai.

### 5.3. Khách phải được chọn trên một bản đầy đủ

Màn hình đối chiếu cần nêu đồng thời:

| Nội dung | Q17 đã xem | Q18 được đề xuất |
|---|---|---|
| Giá A mỗi chiếc trước mã | 300.000đ | 320.000đ |
| Tiền hàng sau mã | 1.100.000đ | 1.140.000đ |
| Phí giao | 20.000đ | 45.000đ |
| Tổng cần trả | 1.120.000đ | 1.185.000đ |
| Khoảng giao | 13/05, 09:00–12:00 | 14/05, 14:00–18:00 |
| Mức cam kết hiện tại | Chưa nhận đơn, chưa giữ nguồn | Đề xuất mới, chưa nhận đơn, chưa giữ nguồn |

Các lựa chọn gồm **đồng ý Q18**, **chọn phương án giao khác nếu có**, **quay lại sửa phần mua** và **không tiếp tục**. Chọn xem phương án khác chưa phải đồng ý Q18. Nếu khách không đồng ý, không có đơn Q18, không thu 1.185.000đ và không sinh nghĩa vụ giao lịch mới.

Giả sử Q18 có hạn sử dụng đến trước 09:12. Lúc 09:06, khách đồng ý đúng Q18. Cửa hàng kiểm lại, giữ đủ hàng và một suất giao 14/05 chiều theo chính sách nhận toàn bộ, rồi chấp nhận I18 thành O18. Cửa sổ chờ thu/giữ của O18 là 15 phút từ 09:06 đến trước 09:21. Hết hạn Q18 lúc 09:12 không làm mất một O18 đã được nhận trước đó.

Lúc 09:08, thu đủ 1.185.000đ thành công. Hàng và suất chuyển sang phục vụ O18, không bị tác vụ hết chờ thu cũ giải phóng lúc 09:21. Khi xuất/giao đủ, lượng tương ứng không tiếp tục nằm trong giữ chưa xuất. Đơn lưu đúng tiền A:578.462đ/B:361.538đ/C:200.000đ, phí 45.000đ và lịch đã nhận; không đọc lại giá danh mục để viết lại lịch sử.

### 5.4. Dùng ca trả hàng để kiểm chứng bản chốt

Sau giao đủ và thu đủ, B-1 được nhận trả hợp lệ. Ca này giả định chính sách bảo lưu tiền các món khách giữ, không thu hồi mã của phần giữ và không hoàn phí giao đã thực hiện. Quyền hoàn B là **361.538đ**, không phải 400.000đ giá trước mã hoặc 360.000đ theo Q17.

Khi RF18-B1 đang chờ, quyền 361.538đ đã bị chiếm bởi nghĩa vụ đó. Yêu cầu lại cùng hồ sơ hoặc hồ sơ khác nhắm cùng B-1 không được cấp thêm một quyền tương tự. Sau hoàn thành công:

```text
Thực thu                     1.185.000đ
Hoàn B thành công              361.538đ
Tiền ròng còn giữ               823.462đ
Đối chiếu phần còn lại        A 578.462 + C 200.000 + phí 45.000
                             = 823.462đ
```

Nhận B về khu kiểm tra không làm B tự trở lại lượng hứa bán; kết quả kiểm nhận tồn là một quyết định khác. Hai thông báo thành công cho RF18-B1 cũng không tạo hai khoản hoàn.

### 5.5. Hồ sơ quyết định đầu-cuối có thể bàn giao

Bảng sau là sản phẩm đầu ra của ca chính, dùng cùng bảng tiền ở mục 5.1–5.4 để kiểm tra một lịch sử mua hoàn chỉnh. Các mã trạng thái là nhãn nghiệp vụ của ví dụ; không ép mọi nền tảng dùng cùng tên. Hàng A được định danh A-1/A-2, B là B-1 và C là C-1; lịch của Q18 bao phủ đủ bốn đơn vị.

| Mốc/sự kiện | Hồ sơ và quyết định phải lưu | Tồn/quyền/lịch | Tiền và đối chiếu |
|---|---|---|---|
| 09:00 dựng Q17 | Q17 chưa có đơn; phạm vi bảo lưu giá/phí/suất đều không có | Chưa giữ A:2/B:1/C:1 hoặc suất riêng cho K17 | Nội dung khách xem là 1.120.000đ; thực thu 0đ |
| 09:04:01 xử lý I17/Q17 | I17 kết thúc bằng kết quả cần xác nhận Q18; lưu chênh lệch và liên kết thay thế | Không biến Q17 thành giữ theo lịch mới | Không thu theo tổng Q18 khi chưa có đồng ý Q18 |
| Dựng và hiển thị Q18 | Ghi đủ A:578.462đ/B:361.538đ/C:200.000đ, phí 45.000đ, tổng 1.185.000đ, lịch 14/05 chiều và hạn trước 09:12 | Đây vẫn là đề xuất, chưa hứa chắc có hàng/suất | Thực thu vẫn 0đ; mở bảng so sánh không tạo nghĩa vụ thu mới |
| 09:06 I18/Q18 được nhận | Lưu đồng ý đúng Q18, liên kết thay thế I17, kết quả O18 và hạn chờ thu trước 09:21 | Giữ A:2/B:1/C:1 và đúng một suất đủ phạm vi Q18 | Nghĩa vụ phải trả 1.185.000đ; chưa có thực thu |
| 09:08 thu thành công | Gắn giao dịch thu đã xác nhận vào O18 | Chuyển giữ sang phục vụ, không cộng thêm cùng lượng; giữ lịch đã nhận | Thực thu 1.185.000đ, còn phải thu 0đ |
| Giao đủ rồi nhận trả B-1 | Lưu phần thực giao, hồ sơ trả và RF18-B1 đang chờ | Hàng đã giao không còn là giữ chưa xuất; B trả về chờ kiểm nhận riêng | Quyền hoàn B-1 361.538đ bị chiếm; chưa ghi khoản đang chờ là đã hoàn |
| RF18-B1 thành công | Ghi đúng một kết quả hoàn; thông báo lặp đọc cùng kết quả | Không tự đưa B-1 trở lại lượng có thể hứa bán | Đã hoàn 361.538đ; ròng 823.462đ = A 578.462đ + C 200.000đ + phí 45.000đ |

**Nhánh biên độc lập tại lúc nhận:** Nếu I18/Q18 được xét đúng 09:12:00 mà trước đó chưa được nhận, Q18 đã ngoài hiệu lực theo quy tắc của ca. Không tự gia hạn Q18 hoặc dùng cú bấm trước đó để nhận; dựng bản mới còn hiệu lực nếu khách muốn tiếp tục. Ngược lại, đọc lại I18 đã nhận O18 lúc 09:06 phải trả O18 ngay cả khi lúc đọc đã qua 09:12. Nếu I18 đang chưa rõ kết quả, đối chiếu nó trước khi kết luận thuộc nhánh nào.

### 5.6. Vì sao chọn bốn quyết định thiết kế này?

| Quyết định | Lý do nghiệp vụ | Ngoại lệ/biên cần giữ rõ |
|---|---|---|
| Lưu Q17/Q18 bất biến và đồng ý theo từng bản | Có thể chứng minh khách đã đồng ý tổng nào, phân bổ nào và lịch nào; không tạo một bản lai chưa từng được đồng ý | Bảng giá đổi sau O18 không viết lại O18; sửa cam kết phải là hồ sơ riêng |
| Tách bảo lưu giá khỏi giữ hàng và suất | Thời hạn nhìn thấy báo giá không tự tạo quyền lấy hàng cuối; khả năng đáp ứng phải khớp đủ tập được nhận | Giữ được B nhưng thiếu suất đã chọn vẫn chưa đủ; không âm thầm chuyển lịch |
| Nhận diện I18 trước tái kiểm giá và hạn | Mất phản hồi không phải mua thất bại; đọc lại đúng kết quả tránh giữ, mã và tiền bị chiếm hai lần | Cùng I18 nhưng đổi sang bản khác là xung đột, không phải lần gửi lại hợp lệ |
| Lưu phân bổ đến đơn vị và tách nghĩa vụ tiền khỏi thực thu | Quyền hoàn B theo Q18 là 361.538đ; từ phân bổ ấy mới đối chiếu được phần A/C/phí còn giữ | COD chưa thu không có tiền để hoàn; thực nhận muộn ở nhánh L phải xử lý riêng, không cộng vào lịch sử trả B |

## 6. Luồng xử lý tại ranh giới xác nhận

Trước tiên phải nhận diện yêu cầu đã biết, sau đó mới phân xử điều kiện hiện tại cho một ý định mới. Nếu kiểm tra bản hết hạn trước khi đọc kết quả của đề nghị đã nhận, hệ thống có thể trả “giá đổi” cho một lần mua thực ra đã thành công.

```mermaid
flowchart TD
    A["Nhận xác nhận kèm ý định và bản nội dung"] --> B{"Đã biết ý định này?"}
    B -->|"Có"| C{"Nội dung gửi lại khớp?"}
    C -->|"Không"| D["Trả xung đột; không tạo mua mới"]
    C -->|"Có"| E["Đọc kết quả hoặc đối chiếu trạng thái chưa rõ"]
    B -->|"Chưa"| F["Kiểm phạm vi, hiệu lực và mức bảo lưu"]
    F --> G{"Có thay đổi cần đồng ý lại?"}
    G -->|"Có"| H["Dựng bản so sánh và phương án thay thế"]
    H --> I["Chờ khách chọn và xác nhận đúng bản"]
    G -->|"Không"| J["Xin giữ đủ hàng, quyền và suất theo chính sách"]
    J --> K{"Kết quả giữ và nhận?"}
    K -->|"Đủ và xác định"| L["Nhận đúng bản; trả kết quả ổn định"]
    K -->|"Không đủ"| M["Không nhận đủ tập; giải quyết giữ thừa và đề xuất lại"]
    K -->|"Chưa rõ"| N["Đối chiếu chính ý định; không cấp kết quả thành công giả"]
```

Bản thay thế phải có mã và nội dung riêng. Trong ca chính, I17 xác nhận Q17 được trả kết quả “cần xác nhận lại Q18”. Khách đồng ý Q18 bằng ý định I18 mới, có liên kết thay thế I17. Gửi lại I17 vẫn đọc kết quả của I17, không biến thành lần nhận Q18. Nếu gửi I17 nhưng đổi nội dung thành Q18, trả xung đột; không lấy cùng khóa làm cách ép lần mua khác đi qua.

Một thiết kế khác có thể dùng một hồ sơ checkout với nhiều vòng đề nghị được định danh riêng. Điều kiện cần giữ là từng vòng có nội dung bất biến và kết quả rõ. Không dùng “mã phiên giống nhau” để bỏ qua việc một vòng trước chưa biết đã nhận hay chưa.

Nếu giữ được A nhưng B hoặc suất giao thất bại, kết quả chưa phải “đủ”. Theo chính sách nhận toàn bộ của ca chính, không được nhận A/C và thu toàn tổng rồi hẹn xử lý B sau. Phải giải quyết những giữ tạm không dùng theo cùng ý định; khi chưa rõ một giữ đã thành công, đối chiếu nó thay vì tạo giữ bù có thể nhân cam kết.

## 7. Giá và phí thay đổi: đối chiếu từng lớp, không chỉ trừ hai tổng

### 7.1. Phạm vi bảo lưu quyết định phép tính nào được phép đổi

Một nhánh độc lập từ Q17 giả định hợp đồng đã bảo lưu **tiền hàng và M100 như Q17**, nhưng không bảo lưu phí hoặc suất giao. Khi phí thành 45.000đ và lịch đổi, tiền hàng vẫn 1.100.000đ; tổng được đề xuất là **1.145.000đ**. Khách vẫn cần đồng ý phí/lịch mới theo ca này. Không áp giá A mới chỉ vì hệ thống đang có bảng giá 320.000đ.

Đây không phải một mức giá thứ ba của ca chính và không được cộng tiếp vào O18. Nó chứng minh vì sao phải lưu phạm vi bảo lưu: cùng thời điểm và cùng danh mục, các khách có căn cứ được hứa khác nhau có thể được tính khác nhau một cách đúng đắn.

### 7.2. Tổng giảm không bảo đảm khách nhận điều họ muốn

Giả sử một phương án có tổng thấp hơn vì bỏ dịch vụ giao đúng giờ, hoặc giảm lượng một món thiếu hàng. Đừng gọi chung là “giá tốt hơn”. Khách có thể cần đủ bộ để tặng trong một ngày cụ thể. Phải nêu phần đánh đổi, số lượng không còn mua và lịch thực tế rồi để khách quyết định.

Với phí, trình bày tách phí gốc, hỗ trợ và phụ phí. Nếu Q17 có phí gốc 40.000đ, hỗ trợ 20.000đ nên trả 20.000đ, còn Q18 có phí gốc 45.000đ không còn hỗ trợ, phần tăng 25.000đ đến từ hai thay đổi, không phải chỉ người giao tăng 25.000đ. Lý do đúng giúp tránh chọn phương án khắc phục sai.

### 7.3. Tổng bằng nhau vẫn có thể đổi quyền hoàn

Ca độc lập S có A:600.000đ và B:400.000đ trước mã; mã 100.000đ phân bổ tỷ trọng, nên A ròng 540.000đ, B ròng 360.000đ. Phí 30.000đ, tổng 930.000đ. Bản thay thế có A:620.000đ và B:380.000đ, cùng tổng hàng 1.000.000đ và cùng mã. A ròng 558.000đ, B ròng 342.000đ; tổng vẫn 930.000đ.

Nếu nhận bản mới, tiền hoàn B theo chính sách bảo lưu phần giữ là 342.000đ. Do đó, cùng tổng không được coi là cùng nội dung. Bản so sánh cần chỉ ra thay đổi phân bổ ở mức khách có thể hiểu, nhất là với sản phẩm có khả năng trả riêng, combo và ưu đãi chỉ nhận trên một phần tập mua.

Không chuyển khoản giảm hàng sang dòng phí để làm tổng khớp. Những khoản trông giống “trừ tiền” có thể ảnh hưởng khác nhau đến ngưỡng mã, nền tích điểm, hạn mức hoàn và nguồn trả. Số tiền cần chuyển thêm cũng không thay cho tổng nghĩa vụ khi khách dùng số dư mua hàng hoặc điểm.

## 8. Lịch giao thay đổi: mô tả đúng lời hứa và phạm vi

Một lịch giao có thể chứa ngày, khoảng giờ, múi giờ, địa chỉ hoặc điểm nhận, dịch vụ, phần hàng được bao phủ và điều kiện như trả trước trước giờ cắt. Cần lưu đúng các thành phần có ý nghĩa, không chỉ chuỗi hiển thị “ngày mai”. Khi xem lại sau nhiều ngày, chuỗi đó không còn chỉ ra một ngày xác định.

Nếu một suất giao hữu hạn được hứa chắc sau chấp nhận, quyền suất phải được phân xử cùng khả năng nhận đơn. Hai khách cùng thấy một lịch khả dụng không đồng nghĩa cả hai đã có suất. Nếu lịch chỉ là dự kiến và không có tài nguyên đặt chỗ, vẫn phải thể hiện mức chắc chắn đúng; không bịa ra cơ chế giữ suất cho mọi mô hình giao.

| Tình huống | Cách phân tích cần có |
|---|---|
| Dời cả tập mua | Khách thấy ngày/khung cũ và mới, tổng phí mới, lựa chọn không tiếp tục |
| Chỉ B bị chậm | Chỉ rõ A/C giao khi nào, B giao khi nào, có được chọn chờ đủ rồi giao không |
| Giao tách làm tăng phí | Phân biệt quyết định của khách với phân tách vận hành; không tự thu thêm vì chia kiện nội bộ |
| Giao nhanh hết suất | Đề xuất dịch vụ thường nếu đáp ứng; đổi dịch vụ không mặc nhiên được đồng ý |
| Nhận tại điểm thay cho giao nhà | Đó là đổi phương án; xét lại nguồn, phí, lịch nhận và người được nhận |
| Qua giờ cắt | Dùng mốc và múi giờ đã quy định; không chỉ so ngày trên thiết bị |

Một lựa chọn “chấp nhận giao từng phần” không phải giấy phép dời mọi phần vô hạn. Cần biết khách đồng ý những ngày hoặc giới hạn nào, phần phí nào và việc gì xảy ra nếu vẫn không đáp ứng được. Nếu khách yêu cầu nhận đồng thời một bộ, không được suy ra rằng các linh kiện giao riêng tương đương chỉ vì đủ tổng số món.

Sau khi O18 đã được nhận, lịch trên trang sản phẩm đổi không viết lại lịch O18. Nếu vận hành buộc phải đề nghị đổi, đó là quy trình sửa cam kết của đơn: giữ lịch cũ, lý do, bản đề xuất mới, phản hồi của khách và trạng thái những phần chưa giải quyết. Không mở lại checkout như thể khách chưa từng có đơn.

## 9. Đồng thời, hàng cuối và yêu cầu không biết kết quả

Có ba cạnh tranh khác nhau cần nghiệm thu:

1. Khách xác nhận trong khi danh mục, phí hoặc lịch thay đổi.
2. Hai ý định tranh cùng hàng, lượt ưu đãi hoặc suất giao cuối.
3. Hai thiết bị của cùng khách xác nhận các bản khác nhau, trong khi phản hồi có thể tới không đúng thứ tự.

Không chọn người thắng theo màn hình hiển thị sớm hơn hoặc đồng hồ khách bấm. Kết quả phải dựa trên quy tắc nhận có thể kiểm chứng và đảm bảo cùng một nguồn không bị cam kết vượt lượng. Nếu một B cuối đã được dành cho giao dịch khác, Q18 còn thời gian không tự cho phép lấy B lại.

Trong ca chính, cả hàng và suất phải đủ theo phạm vi đã hứa. Giữ được B mà không có suất đã đồng ý vẫn chưa đáp ứng Q18. Nếu cửa hàng có thể giao ngày khác, dựng phương án mới để khách chọn, không nhận Q18 rồi chỉ sửa trường ngày giao.

### Hai tab không có nghĩa hai lần mua

Tab T1 gửi I17/Q17, T2 đã hiển thị Q18. Phản hồi “cần Q18” từ I17 không được ghi đè một kết quả O18 đã thành công của I18. Màn hình cần đọc được chuỗi liên kết ý định và trạng thái hiện tại, không dùng “phản hồi đến cuối” làm sự thật giao dịch.

Nếu I18 đã nhận O18 nhưng khách mất kết nối, gửi lại đúng I18/Q18 trả cùng O18 và trạng thái hiện tại. Không giữ thêm A:2/B:1/C:1, không lấy suất thứ hai, không dùng mã lần hai và không mở một yêu cầu thu mới chỉ vì khách thấy vòng quay.

Nếu I18 chưa rõ kết quả, không cho rằng nó thất bại để khách bấm một I19 mới với cùng tập hàng rồi mua trùng. Có thể cho xem trạng thái đang đối chiếu hoặc hướng dẫn chờ; quan trọng là không đưa ra lời khẳng định thất bại khi cửa hàng chưa biết điều đó. Chỉ kết thúc và giải phóng những nguồn được xác định không còn phục vụ một cam kết.

Một lần sửa bản có thể cần thay giữ, nhưng “giải phóng cũ rồi giữ mới” và “giữ bổ sung rồi thay thế” có rủi ro khác nhau. Yêu cầu nghiệp vụ cần kết quả rõ: giữ nào còn hiệu lực, lượng nào thực sự bị chiếm, bản nào được phép nhận và khi không thay được thì khách còn quyền gì. Không yêu cầu người học chọn kỹ thuật hệ thống để che việc chưa quyết định chính sách.

## 10. Thu tiền, COD và thay đổi sau chấp nhận

### 10.1. Không thu số mới bằng sự đồng ý cũ

Nếu cửa hàng chưa nhận Q17, phát hiện Q18 thay đổi, không được thu 1.185.000đ dựa trên cú bấm Q17. Kể cả khách đã cung cấp một phương thức trả, sự tồn tại của phương thức đó không chứng minh họ đồng ý khoản tăng và lịch mới. Nếu một số tiền đã được tạm giữ bởi luồng thanh toán, phải ghi đúng trạng thái tạm giữ, không gọi là đã thu hoặc đã hoàn.

Trong bài, các khoản “thực thu” là khoản đã được xác nhận nhận thành công. Mở trang trả tiền, nhận thông báo trình duyệt hoặc yêu cầu thu đang chờ không đủ để ghi thực thu. Cần tách việc khách đồng ý nội dung mua khỏi kết quả của từng khoản trả.

### 10.2. Nhánh tiền đến sau khi nguồn đã giải phóng

Nhánh L độc lập thay cho lịch sử thành công của O18: O18 chưa thu, hết hạn chờ thu/giữ lúc 09:21 hợp lệ, hàng và suất được giải phóng. Đến 09:24, thực nhận 1.185.000đ; B hoặc suất chiều 14/05 đã thuộc giao dịch khác. Chính sách nhánh này không tiếp tục đơn khi không còn nguồn đã hứa.

Ghi một khoản thực nhận 1.185.000đ và một nghĩa vụ trả lại tương ứng. Không hồi sinh giữ, không chiếm B của khách khác, không tự chuyển sang giao ngày 15/05 và không coi đó là sự xác nhận Q19. Nếu doanh nghiệp muốn đưa phương án tiếp tục, cần sự đồng ý mới và cách xử lý khoản đã nhận rõ ràng; không lặng lẽ biến tiền muộn thành chấp thuận mọi thay đổi.

Khoản trả lại nhánh L khác với hoàn B 361.538đ sau giao đủ ở ca chính. Hai nhánh không được cộng thành “tổng hoàn của O18”. Trong nhánh L, trước khi có hoàn thành công, số tiền phải trả lại còn mở; thông báo thu lặp không nhân nghĩa vụ, thông báo hoàn lặp không nhân tiền đã trả.

### 10.3. COD và thu một phần phải dựa trên tiền thật

Nếu phương án là COD, khách đồng ý một số phải thu và lịch, nhưng chưa có tiền thực nhận. Khi từ chối đề xuất mới trước chấp nhận, không có khoản hoàn COD. Nếu đã nhận đơn COD rồi sửa hoặc hủy hợp lệ, cập nhật nghĩa vụ còn phải thu theo quy trình đơn; không gọi phần giảm nghĩa vụ là “đã hoàn tiền”.

Với trả trước một phần, chênh lệch giữa hai tổng không tự là khoản hoàn hoặc khoản thu bổ sung. Cần so nghĩa vụ đã được chấp nhận với thực thu ròng và các nghĩa vụ tiền đang mở. Nếu thực thu 500.000đ mà phương án được khách đồng ý có tổng 1.185.000đ, phần thiếu là 685.000đ, không được thu lại toàn bộ 1.185.000đ vì vừa có bản mới.

### 10.4. Khi đã có cam kết thì không quay lại quy tắc giỏ dự kiến

Giá, phí hoặc lịch đổi sau chấp nhận phải theo quyền sửa đơn của hai bên và phạm vi đã thống nhất trong tình huống. Bài không suy luận quy định pháp lý cho mọi thị trường. Điều kiện tối thiểu về phân tích dữ liệu là giữ được bản đã nhận, sự kiện đề nghị sửa và kết quả sửa; không ghi đè lịch sử rồi bắt khách chứng minh màn hình cũ.

Nếu sửa chỉ một phần đơn, tiền của phần không đổi và cam kết của những nhóm còn lại phải được đối chiếu riêng. Đổi lịch B không tự cấp quyền tính lại giá A/C. Tăng phí giao ở đơn khác cũng không tự tạo một khoản phải thu của O18.

## 11. Dữ liệu bàn giao và ma trận nghiệm thu

Bộ hồ sơ tối thiểu của một quyết định cần lưu được:

- Ý định mua, mã bản xác nhận, bản trước/thay thế và định danh từng đơn vị mua.
- Những giá, quyền, phí, lượng, nguồn trả và lịch giao có ý nghĩa tại bản khách đồng ý.
- Phạm vi bảo lưu, điều kiện hiệu lực, múi giờ, mốc đánh giá và hạn của từng loại nguồn.
- Chênh lệch cũ/mới, lý do, phương án được đưa ra và hành động lựa chọn/chấp thuận cụ thể.
- Kết quả chấp nhận hay chưa rõ, tập đơn được tạo, nguồn giữ và quan hệ chuyển sang thực hiện.
- Khoản thực thu, tạm giữ nếu có, nghĩa vụ hoàn đang mở và phần hoàn thành công theo đúng nguồn/giao dịch.

Không cần lưu bí mật thanh toán hay sao chép toàn bộ hồ sơ khách để chứng minh một lần đồng ý. Dữ liệu nhận diện giao dịch và nội dung được hứa cần đủ dùng và có quyền truy cập phù hợp. Bản điều khoản có thể được lưu bằng tham chiếu tới nội dung bất biến, miễn là có thể dựng lại chính nội dung đúng ngôn ngữ tại thời điểm đó; liên kết tới trang chính sách hiện tại chưa chắc đủ.

Các ca dưới đây độc lập trừ khi nêu rõ cùng chuỗi. Chúng là kết quả mong đợi để nghiệm thu thiết kế, không phải tuyên bố một hệ thống thật đã chạy đạt.

| Mã | Điều kiện và tác động kiểm tra | Kết quả mong đợi |
|---|---|---|
| XN01 | K17 bấm Q17 sau khi A/phí/lịch đổi như mục 5 | Chưa nhận Q17 theo điều kiện mới; trả đối chiếu Q18 đầy đủ |
| XN02 | Kiểm tiền Q18 | A ròng 578.462đ, B 361.538đ, C 200.000đ, phí 45.000đ; tổng 1.185.000đ |
| XN03 | Khách chỉ mở bảng so sánh Q18 | Chưa có đồng ý Q18, không tự tạo đơn hoặc thu tiền |
| XN04 | Khách từ chối Q18 | Không nhận Q18; giải quyết nguồn tạm của ý định theo chính sách, không hủy đơn khác |
| XN05 | Khách chọn xem dịch vụ khác | Dựng đúng phương án; không coi xem lựa chọn là đồng ý Q18 |
| XN06 | Khách đồng ý Q18 nhưng B hoặc suất đã mất | Không nhận một tập thiếu; đề xuất lại hoặc kết thúc theo lựa chọn |
| XN07 | Nhánh bảo lưu tiền hàng/M100 nhưng không phí/lịch | Tiền hàng 1.100.000đ, phí mới 45.000đ; đề xuất 1.145.000đ và lịch mới |
| XN08 | Ca S tổng vẫn 930.000đ nhưng A/B đổi phân bổ | Phân biệt hai bản; B mới 342.000đ, không coi tổng bằng là cùng nội dung |
| XN09 | Chỉ ngày hẹn đổi, mọi số tiền bằng nhau | Trình bày phạm vi lịch cũ/mới, cần đồng ý lại theo chính sách mẫu |
| XN10 | Chỉ B giao muộn, có thể giao tách | Nêu lịch từng phần và phí; không tự biến cả tập thành ngày giao mới |
| XN11 | Hai khách cùng xin một B và một suất cuối | Không cam kết vượt bất kỳ nguồn nào; kết quả thắng/thua có thể đối chiếu |
| XN12 | Còn hạn bản nhưng không có giữ hàng/suất | Không khẳng định đã giữ; chấp nhận phụ thuộc kiểm đủ nguồn |
| XN13 | Đề nghị mới đến đúng biên kết thúc khoảng `[bắt đầu,kết thúc)` | Không dùng bản đã hết hiệu lực theo mốc quyết định mẫu |
| XN14 | I18 nhận O18 lúc 09:06, đọc lại sau Q18 hết hạn 09:12 | Trả O18, không phủ nhận cam kết vì bản nguồn hết hạn |
| XN15 | Gửi lại I18/Q18 sau mất kết nối | Một O18, một tập giữ, một lần dùng quyền; không tự mở thu trùng |
| XN16 | Gửi I17 nhưng thay nội dung thành Q18 | Trả xung đột nội dung; không coi là gửi lại hợp lệ |
| XN17 | I18 chưa rõ kết quả, thiết bị khác muốn tạo ý định mới | Đối chiếu I18; không khẳng định thất bại và tạo cam kết trùng |
| XN18 | Phản hồi I17 đến sau khi I18 đã nhận O18 | Không kéo màn hình và giao dịch về Q17 hoặc mất dấu O18 |
| XN19 | O18 thu đủ 09:08, tác vụ hết chờ thu cũ chạy 09:21 | Không giải phóng nguồn đang phục vụ; không nhân lượng giữ khi chuyển nghĩa vụ |
| XN20 | Nhánh L thực nhận 1.185.000đ sau hết/giải phóng giữ, không tiếp tục | Ghi đúng một nghĩa vụ trả lại thực nhận; không hồi sinh hàng hoặc tự đổi lịch |
| XN21 | Nhánh COD chưa nhận tiền, khách không tiếp tục với bản thay thế | Không ghi đã hoàn tiền; phân biệt giảm nghĩa vụ với hoàn thực thu |
| XN22 | Ca chính nhận trả B-1, RF18-B1 chưa có kết quả | Một quyền 361.538đ bị chiếm; hồ sơ lặp/khác cùng B-1 không cấp thêm |
| XN23 | RF18-B1 thành công hai thông báo | Hoàn 361.538đ một lần; ròng 823.462đ, khớp A/C/phí; B nhận kiểm tra chưa tự bán lại |
| XN24 | Bảng giá hoặc lịch quảng bá thay sau O18 đã nhận | Không viết lại O18; sửa cam kết phải có hồ sơ riêng và đúng phạm vi |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong giao dịch | Cách sửa yêu cầu |
|---|---|---|
| Chỉ so tổng tiền | Cùng tổng nhưng khác hàng, phí hoặc quyền hoàn vẫn bị nhận như cũ | So nội dung có ý nghĩa theo dòng, nguồn trả và cam kết giao |
| Xem thời điểm bấm là bằng chứng còn hạn tuyệt đối | Thiết bị lệch giờ hoặc mạng chậm làm dùng bản không hợp lệ | Chọn mốc quyết định của cửa hàng, ghi rõ quy tắc biên và dữ kiện thời gian |
| Báo “giá thay đổi” mà không nêu phí/lịch | Khách đồng ý giá nhưng vô tình bị gắn lịch mới | Đưa bản đối chiếu đủ các phạm vi đổi và lựa chọn thực sự |
| Thu tổng mới bằng lần đồng ý cũ | Khoản thu không khớp nội dung khách xác nhận | Chỉ nhận/thu theo đúng bản đã đồng ý và điều kiện phương thức |
| Tự áp bản mới vì giá thấp hơn | Có thể mất giao đúng giờ hoặc giảm lượng không mong muốn | Nêu rõ đánh đổi và áp chính sách chấp thuận đã chọn |
| Dùng một cờ “bảo lưu” cho toàn bộ đề nghị | Bảo lưu giá bị hiểu thành giữ hàng và giữ lịch | Lưu phạm vi, hạn và điều kiện của từng phần được bảo đảm |
| Báo giá còn hạn nên chắc có hàng | Nhận vượt B hoặc suất giao cuối | Phân xử các nguồn hữu hạn tại ranh giới nhận, thể hiện đúng mức cam kết |
| Đổi lịch toàn đơn khi chỉ B bị chậm | Khách không biết phần nào vẫn giao đúng hẹn | Định danh phần hàng được hẹn và tác động lên đủ bộ |
| Kiểm hết hạn trước khi đọc ý định đã biết | Gửi lại sau khi hết hạn bị mua mới hoặc báo sai thất bại | Nhận diện ý định/nội dung và đọc kết quả trước tái đánh giá ý định mới |
| Dùng cùng khóa để xác nhận bản thay thế | Kết quả cũ và mua mới không phân biệt được | Định danh vòng đề nghị hoặc ý định mới, liên kết bản bị thay thế |
| Hết hạn chờ thu thì luôn giải phóng | Hàng của đơn đã thu đủ bị bán cho người khác | Chuyển giữ sang phục vụ và kiểm trạng thái có thẩm quyền trước giải phóng |
| Tiền đến muộn tự khôi phục lịch cũ | Hai người có thể cùng được hứa một suất | Đối chiếu nguồn và chính sách tiếp tục; không có nguồn thì giải quyết tiền thật |
| Trả B theo Q17 hoặc giá danh mục | Hoàn 360.000đ hay 400.000đ thay vì 361.538đ | Dùng phân bổ Q18 đã chốt và hạn mức đơn vị sau các khoản đang mở |
| Ghi đè bản cũ sau mỗi thay đổi | Không giải thích được khách từng đồng ý gì | Lưu nội dung bất biến, chuỗi thay thế và kết quả sửa cam kết |

## Bài thực hành

Bốn bài độc lập, tăng từ tính đối chiếu đến thiết kế một hợp đồng xác nhận. Chỉ dùng giả định của từng bài; không đưa khoản thu, hàng hoặc mã của bài trước vào bài sau. Tất cả số tiền tính bằng đồng, không có thuế/phụ phí ngoài những khoản đã nêu. Các phương án hủy, thu muộn và mua thành công là những nhánh thay thế nếu không nói tiếp nối.

### Bài 1. Giá, phí và lịch đều đổi khi màn hình còn mở

Khách chọn P × 2 giá 250.000đ/chiếc và Q × 1 giá 500.000đ. Mã M100 giảm 100.000đ trên toàn tiền hàng khi đạt 1.000.000đ, phân bổ tỷ trọng. Phí 30.000đ; lịch đề xuất 20/06, 08:00–12:00. Bản không bảo lưu điều kiện, cửa hàng kiểm lúc chấp nhận.

Trước khi nhận xác nhận, P thành 260.000đ; chương trình hiện hành thay M100 bằng M10 giảm 10% toàn hàng nếu đạt 1.000.000đ, không có trần. Phí thành 50.000đ; lịch còn 21/06, 13:00–17:00. Khách mới chỉ bấm bản cũ. Cửa hàng dùng chính sách cần xác nhận lại mọi thay đổi có ý nghĩa.

1. Tính tiền cũ, phân bổ mã cũ và tiền hàng ròng từng đơn vị.
2. Tính bản mới và giải thích tổng tăng do đâu, dù số giảm của chương trình mới lớn hơn.
3. Nêu những nội dung phải đưa vào đối chiếu và ít nhất ba lựa chọn cho khách.
4. Nhánh thành công: khách đồng ý bản mới, được nhận, thu và giao đủ. Sau đó Q được nhận trả; bảo lưu phần giữ và không hoàn phí đã thực hiện. Tính quyền hoàn, tiền ròng và cách xử lý hai thông báo hoàn giống nhau.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Hàng cũ 1.000.000đ; P tổng 500.000đ nhận giảm 50.000đ, mỗi P giảm 25.000đ và ròng 225.000đ. Q giảm 50.000đ, ròng 450.000đ. Hàng ròng 900.000đ, cộng phí 30.000đ thành 930.000đ.
2. Hàng mới 1.020.000đ; M10 giảm 102.000đ, P tổng giảm 52.000đ nên mỗi P ròng 234.000đ; Q giảm 50.000đ, ròng 450.000đ. Hàng ròng 918.000đ, phí 50.000đ, tổng 968.000đ. Chênh 38.000đ gồm tăng giá hàng 20.000đ, giảm nhiều hơn 2.000đ và tăng phí 20.000đ. Không nói đơn giản “đã giảm thêm nên không cần hỏi”.
3. Đối chiếu đơn giá P, tên/cơ chế mã, tổng giảm và phân bổ, phí, tổng, lịch cũ/mới, mức chưa có cam kết. Có thể chọn đồng ý bản mới, chọn dịch vụ/lịch khác nếu được cung cấp, quay lại sửa phần mua hoặc không tiếp tục. Xem bản mới chưa phải đồng ý.
4. Q ròng 450.000đ; hoàn đúng một lần. Ròng sau hoàn 968.000 − 450.000 = 518.000đ, khớp hai P 468.000đ và phí 50.000đ. Trong lúc đang chờ, quyền này không cấp thêm cho hồ sơ khác; hai thông báo thành công cùng khoản chỉ kết sổ một lần. Nhận Q về còn cần kiểm nhận tồn trước khi hứa bán lại.

</details>

### Bài 2. Tổng không đổi và bản được nhận sát biên

Bản S1 có A:600.000đ, B:400.000đ; mã giảm 100.000đ tỷ trọng toàn hàng và phí 30.000đ, tổng 930.000đ. S1 dùng trong khoảng `[09:45, 10:00)` theo UTC+7, không bảo lưu giá. Bản S2 có A:620.000đ, B:380.000đ, cùng mã, phí và lịch. S2 là phương án thay thế cần đồng ý riêng.

Ca T: khách đã đồng ý S1 và cửa hàng chấp nhận I1 thành O1 lúc 09:59:59, trước khi thay đổi có hiệu lực; thu/giao sau đó vẫn theo O1. Ca U độc lập: thay đổi có hiệu lực 09:59:58, đến mốc nhận lúc 10:00:00 khách mới gửi xác nhận S1, chưa có đơn. Mốc quyết định là chấp nhận của cửa hàng.

1. Tính A/B ròng của hai bản và giải thích vì sao không thể chỉ so tổng.
2. Ca T đọc lại I1 lúc 10:00:02 phải nhận kết quả nào? Nếu cố gửi I1 với nội dung S2 thì sao?
3. Ca U có được tự nhận S2 vì tổng vẫn bằng không? Cần những quyết định nào trước một lần mua thành công?
4. Nhánh U sau đó khách đồng ý S2, được nhận, thu/giao đủ rồi trả B hợp lệ. Bảo lưu phần giữ và không hoàn phí. Tính hoàn B và ròng; đối chiếu với ca T nếu trả B theo cùng chính sách.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. S1: A giảm 60.000đ còn 540.000đ, B giảm 40.000đ còn 360.000đ. S2: A giảm 62.000đ còn 558.000đ, B giảm 38.000đ còn 342.000đ. Cả hai có hàng ròng 900.000đ và tổng 930.000đ nhưng quyền hoàn B khác 18.000đ; nội dung không tương đương.
2. Ca T đọc lại đúng I1/S1 trả O1 và trạng thái hiện tại; không phủ nhận O1 vì S1 hết hạn. Gửi cùng I1 nhưng S2 là xung đột nội dung, không phải gửi lại hợp lệ và không được tạo đơn thứ hai.
3. Không. Ca U S1 đã ngoài khoảng hiệu lực tại mốc nhận và điều kiện giá đã đổi. Cần bản S2 đầy đủ/hiệu lực, giải thích thay đổi, khách đồng ý đúng S2 và kiểm đủ nguồn theo chính sách. Nếu đề nghị trước chưa rõ kết quả thì đối chiếu trước, không tự nhảy sang ý định khác.
4. Nhánh U hoàn B 342.000đ; ròng 930.000 − 342.000 = 588.000đ = A 558.000đ + phí 30.000đ. Ca T theo S1 hoàn B 360.000đ, ròng 570.000đ = A 540.000đ + phí 30.000đ. Không chọn kết quả theo thời điểm xử lý trả hoặc giá hiện tại; chọn theo cam kết của từng đơn.

</details>

### Bài 3. Hai nguồn giao, một suất cuối và ba nhánh tiền khác nhau

Khách chọn A × 2 giá 200.000đ/chiếc, B × 1 giá 300.000đ và C × 1 giá 100.000đ. M70 giảm 70.000đ trên A/B khi nền A/B trước mã đạt ít nhất 700.000đ. C không xét ngưỡng và không nhận giảm. Nhóm K1 giao A/C, phí 20.000đ; K2 giao B, phí 20.000đ. Bản được đề xuất có hai nhóm nhận cùng chiều 08/08. Chỉ còn một B và một suất K2 chiều đó; hai khách cùng xác nhận. Chính sách nhận toàn bộ tập đã chọn.

Nhánh S: khách thứ nhất được nhận đủ, thu/giao đủ. Sau đó B được nhận trả hợp lệ; bảo lưu phần giữ, không hoàn phí giao đã thực hiện.

Nhánh L thay cho S: khách có đơn chưa thu, hết giữ hợp lệ và giải phóng, B/suất thuộc người khác. Thực nhận muộn toàn tổng; chính sách không tiếp tục.

Nhánh C độc lập: đơn dùng COD chưa thu đồng nào. Trước giao, khách đồng ý hủy B và bản tính lại; mất M70 vì A/B còn dưới ngưỡng. K2 bị bỏ, chỉ giữ phí K1 20.000đ; chưa có dịch vụ phí nào được thực hiện.

1. Tính toàn bộ tiền ban đầu và phân bổ M70 đến từng đơn vị.
2. Mô tả kết quả cho hai khách tranh B và suất cuối, bao gồm giữ thành công một phần hoặc chưa rõ kết quả.
3. Tính quyền hoàn và tiền ròng nhánh S; giải thích vì sao khoản chờ phải chiếm quyền hoàn.
4. Tính nghĩa vụ tiền nhánh L và số còn phải thu nhánh C. Có được gọi cả hai là “hoàn theo chênh lệch tổng” không?
5. Viết bốn kết quả nghiệm thu quan trọng cho gửi lại, tổng/phân bổ, thu muộn và lịch thay thế. Nêu các chứng cứ tối thiểu để không cộng nhầm S/L/C.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. A/B trước mã 700.000đ, đủ ngưỡng; tổng hàng 800.000đ. A tổng giảm 40.000đ, mỗi A ròng 180.000đ; B giảm 30.000đ, ròng 270.000đ; C ròng 100.000đ. Hàng ròng 730.000đ, phí 40.000đ, tổng 770.000đ. K1 tiền hàng 460.000đ cộng phí 20.000đ = 480.000đ; K2 270.000 + 20.000 = 290.000đ.
2. Cùng nguồn B/suất không được cam kết cho cả hai. Chỉ người có đủ nguồn được xác định mới được nhận toàn tập theo bản đã đồng ý. Giữ được hàng nhưng không có suất chưa phải đủ; giữ tạm không dùng phải được giải quyết theo ý định. Khi kết quả chưa rõ, đối chiếu cùng ý định thay vì nhận thành công giả, giải phóng mù hoặc tạo một lần giữ khác.
3. S hoàn B 270.000đ một lần; ròng 500.000đ, khớp A 360.000 + C 100.000 + phí đã thực hiện 40.000. Khoản đang chờ chưa chứng minh khách đã nhận tiền nhưng đã chiếm chính quyền B để không cấp hoàn trùng; thông báo thành công lặp không nhân số đã hoàn.
4. L ghi một thực nhận 770.000đ và nghĩa vụ trả lại 770.000đ; không hồi sinh B/suất hoặc tự chuyển lịch. C có hàng còn lại A 400.000đ + C 100.000đ, mất mã và bỏ phí K2, nên nghĩa vụ COD mới 520.000đ. Thực thu C bằng 0 nên chưa có tiền hoàn; không được ghi “đã hoàn 250.000đ”. L giải quyết tiền thật đã nhận, C giảm nghĩa vụ chưa thu; không thể dùng chung phép gọi hoàn theo chênh hai tổng.
5. Ví dụ: gửi lại ý định đã nhận trả cùng tập đơn/giữ; tổng 770.000đ phải khớp 480.000/290.000 và từng đơn vị; thu muộn chỉ lập một nghĩa vụ 770.000đ; mất suất phải đề xuất lịch mới để khách đồng ý trước nhận, không sửa lịch âm thầm. Lưu mã nhánh, ý định/bản nội dung, mốc giữ–nhận–hết giữ, phân bổ, tiền thực nhận và nghĩa vụ hoàn, phần giao thực sự đã làm. S có giao đủ và trả B, L chưa giao và không tiếp tục, C chưa thu COD; không cộng các kết quả như một lịch sử liên tiếp.

</details>


### Bài 4. Thiết kế phiên xác nhận có bảo lưu một phần

Cửa hàng bán D × 2 giá 180.000đ/chiếc, E × 1 giá 240.000đ và F × 1 giá 100.000đ. M60 giảm 60.000đ khi nền D/E trước mã đạt 600.000đ; F không xét ngưỡng và không nhận giảm. Mã phân bổ tỷ trọng đến đồng, phần dư theo số lẻ lớn hơn rồi theo định danh đơn vị ổn định. Báo giá R40 dựng lúc 11:00 ngày 10/09/2027 theo UTC+7, phí giao 20.000đ và lịch 11/09, 09:00–12:00. R40 có hiệu lực trong khoảng [11:00,11:10) và bảo lưu **giá hàng và toàn bộ điều kiện M60** trong cùng khoảng đó, không bảo lưu phí, hàng hay suất giao. Mốc đánh giá là lúc cửa hàng chấp nhận; chính sách nhận toàn bộ và cần đồng ý lại mọi thay đổi có ý nghĩa.

Lúc 11:04, giá danh mục D thành 200.000đ; M60 hiện hành vẫn giữ cùng quy tắc. Phí mới 35.000đ; chỉ còn lịch 12/09, 14:00–18:00. Lúc 11:05 khách gửi J40/R40; cửa hàng đề xuất R41, giữ cùng hạn hiệu lực và bảo lưu trước 11:10. Lúc 11:06, khách gửi J41/R41; nhánh S được nhận thành O41. Phản hồi nhận đơn ban đầu bị mất, khách gửi lại J41/R41 lúc 11:10:01. Sau đó O41 được thu đủ, giao đủ theo lịch đã nhận và D-1 được nhận trả hợp lệ. Chính sách trả của S bảo lưu phần giữ, không hoàn phí đã thực hiện.

Hai nhánh độc lập khác: X không có O41, lần xin nhận R41 đầu tiên được xét đúng 11:10:00; Y được xét khi R41 còn hiệu lực nhưng E cuối đã thuộc khách khác. Không cộng S/X/Y vào một lịch sử.

1. Lập hồ sơ tiền R40/R41 theo từng dòng và từng D, chỉ ra tác động của bảo lưu khi giá danh mục D đã tăng.
2. Thiết kế bảng quyết định ít nhất năm dòng bao phủ S, gửi lại đúng, gửi lại khác nội dung, X và Y; chỉ rõ có nhận đơn, giữ nguồn hoặc thu mới hay không.
3. Với X, tính bản R42 theo giá hiện hành và M60 hiện hành, phí 35.000đ, cùng lịch mới; chưa bảo đảm nguồn cho đến lúc nhận. Tính hoàn D-1 và tiền ròng nhánh S.
4. Viết sáu tiêu chí Given–When–Then, kèm dữ kiện chứng minh nhánh, bản, nguồn và tiền đủ để nghiệm thu.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. R40: D tổng 360.000đ nhận giảm 36.000đ, mỗi D giảm 18.000đ còn 162.000đ; E giảm 24.000đ còn 216.000đ; F 100.000đ. Hàng ròng 640.000đ, phí 20.000đ, tổng 660.000đ. R41 vẫn giữ đúng phân bổ này vì giá/M60 được bảo lưu, chỉ phí thành 35.000đ nên tổng 675.000đ; lịch mới là 12/09 chiều. Không dùng giá D 200.000đ ở bản còn được bảo lưu, nhưng vẫn phải xin đồng ý phí/lịch mới.

2. Bảng quyết định mẫu:

| Điều kiện | Kết quả nhận | Nguồn/tiền được phép phát sinh |
|---|---|---|
| J40/R40 lúc 11:05, phí/lịch đã khác | Chưa nhận R40; trả đối chiếu R41 | Không giữ/thu như thể đã đồng ý R41 |
| S: J41/R41 lúc 11:06, khách đồng ý đúng bản, đủ nguồn | Một O41 theo R41, tổng 675.000đ | Giữ D:2/E:1/F:1 và một suất lịch mới; khoản thu phải theo O41 và kết quả thực tế |
| S: gửi lại đúng J41/R41 lúc 11:10:01 | Trả O41 và trạng thái hiện tại | Không giữ thêm hoặc mở khoản thu mới vì gửi lại |
| Gửi J41 nhưng đổi nội dung sang R42 | Xung đột nội dung | Không thay O41, không tạo đơn hoặc thu mới |
| X: R41 chưa từng được nhận, xét đúng 11:10:00 | Hết bảo lưu/hiệu lực; dựng R42 nếu có phương án | Chưa nhận R42 cho đến khi khách đồng ý, bản còn hiệu lực và đủ nguồn |
| Y: R41 còn hiệu lực nhưng E đã hết | Không nhận tập thiếu theo chính sách toàn bộ | Không lấy E của người khác; giải quyết giữ tạm D/F của chính ý định, đối chiếu nếu chưa rõ kết quả |

3. R42: D tổng 400.000đ, E 240.000đ, nền đủ mã 640.000đ. D nhận giảm 37.500đ (18.750đ/chiếc), E nhận 22.500đ; D ròng 181.250đ/chiếc, E 217.500đ, F 100.000đ. Hàng ròng 680.000đ, phí 35.000đ, tổng 715.000đ. So với R41 tăng 40.000đ do hết bảo lưu giá, không phải khoản phụ phí tự động của O41. S hoàn D-1 theo R41 là 162.000đ; ròng 675.000 − 162.000 = 513.000đ, khớp D-2 162.000 + E 216.000 + F 100.000 + phí 35.000đ. Khoản hoàn đang chờ chiếm quyền D-1, thông báo lặp không nhân hoàn.

4. Sáu tiêu chí mẫu:

| Mã | Given | When | Then |
|---|---|---|---|
| BT4-01 | R40 đang còn bảo lưu, phí/lịch đã đổi, chưa nhận đơn | J40 xác nhận R40 lúc 11:05 | Trả đủ đối chiếu R41 675.000đ và lịch mới; không tự nhận/thu theo R41 |
| BT4-02 | Khách đồng ý R41, bản còn hạn, đủ D:2/E:1/F:1 và suất | J41 được nhận lúc 11:06 | Chỉ một O41, lưu tiền từng đơn vị theo R41 và giữ đủ đúng lịch |
| BT4-03 | J41 đã nhận O41, phản hồi bị mất | Gửi lại đúng J41/R41 sau 11:10 | Trả O41; không áp giá R42, nhân đơn, nguồn hay khoản thu |
| BT4-04 | J41 đã gắn R41 | Một yêu cầu dùng J41 nhưng nội dung R42 tới | Báo xung đột, không sửa bản đã nhận hoặc tạo mua mới |
| BT4-05 | X chưa có kết quả nhận trước đó | R41 được xét lần đầu đúng 11:10:00 | Không nhận R41; R42 715.000đ là đề xuất mới cần đồng ý và kiểm nguồn riêng |
| BT4-06 | S đã thu/giao đủ O41, D-1 được nhận trả đúng chính sách | RF41-D1 đang chờ rồi nhận hai thông báo thành công giống nhau | Quyền 162.000đ chỉ bị chiếm/hoàn một lần; ròng 513.000đ, không tự bán lại hàng chưa kiểm nhận |

Chứng cứ tối thiểu gồm mã S/X/Y, mã bản và nội dung bất biến, phạm vi bảo lưu, mốc UTC+7 có thẩm quyền, ý định và quan hệ thay thế, kết quả nhận, lượng giữ/chuyển phục vụ, phần giao thực tế, giao dịch thu và hồ sơ hoàn theo đơn vị. Y cần thêm kết quả E/suất và cách giải quyết từng giữ tạm để chứng minh không nhận một tập thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã báo giá còn hạn không chứng minh đã giữ hàng và lịch?
2. Hai bản có cùng tổng và cùng tập hàng nhưng phân bổ giảm khác nhau có thể coi là một nội dung không? Vì sao?
3. Khi nào hết hạn bản nguồn không được làm mất một đơn đã nhận?
4. Nếu chỉ B lùi lịch còn A/C không đổi, cần mô tả những phạm vi nào để khách quyết định?
5. Tại sao phải đọc kết quả của ý định đã biết trước khi kiểm lại giá hoặc hạn của một ý định mới?
6. Tiền thực nhận đến sau khi hàng/suất đã giải phóng khác gì việc giảm nghĩa vụ COD chưa thu?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Hạn bản chỉ giới hạn quyền dùng nội dung theo hợp đồng của bản. Hàng, lượt ưu đãi và suất có phạm vi giữ, số lượng và hạn riêng; nếu chưa được giữ, khách khác vẫn có thể lấy nguồn cuối.
2. Không mặc nhiên. Phân bổ khác làm tiền ròng và quyền hoàn từng món khác; bản xác nhận phải chứa các thành phần có ý nghĩa, không chỉ một tổng bằng nhau.
3. Khi cửa hàng đã chấp nhận hợp lệ trước hạn. Đọc lại kết quả nhận là tra cứu cam kết đã có; chỉ ý định mới chưa được nhận mới chịu quy tắc hiệu lực tại mốc quyết định.
4. Nêu phần hàng bị lùi, lịch A/C và lịch B, mức cam kết của từng lịch, tác động lên việc nhận đủ bộ, phương án chờ đủ hoặc giao tách nếu có, cùng phí và các giới hạn mà khách cần đồng ý.
5. Một lần gửi trước có thể đã thành công dù phản hồi mất. Nhận diện ý định/nội dung rồi đọc kết quả giúp không báo sai thất bại, nhận theo bản mới, giữ hoặc thu lặp; nội dung khác cùng ý định phải xử lý xung đột.
6. Thực nhận muộn tạo trách nhiệm giải quyết tiền thật dù không thể tiếp tục đơn; theo nhánh L phải ghi nghĩa vụ trả lại và theo dõi đến kết quả. COD chưa thu chỉ có nghĩa vụ còn phải thu, giảm nghĩa vụ không chứng minh khách đã nhận tiền hoàn.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng bản khách xem, bản khách đồng ý, ý định gửi và kết quả cửa hàng nhận; không dùng chung một cờ cho cả bốn.
- [ ] Mỗi điều kiện bảo lưu có phạm vi, hạn, mốc và múi giờ; phân biệt bảo lưu giá với giữ hàng, quyền mã và suất giao.
- [ ] Bảng đối chiếu cũ/mới bao phủ tiền từng dòng/đơn vị, ưu đãi, cấu phần phí, nguồn trả, lượng và lịch có ý nghĩa.
- [ ] Tổng hàng, phân bổ giảm, tổng phải trả và quyền hoàn cộng khớp đến đơn vị đồng; kiểm cả ca tổng bằng nhưng phân bổ khác.
- [ ] Khách có lựa chọn đồng ý đúng bản mới, xem phương án khác nếu có, sửa phần mua hoặc không tiếp tục; chỉ xem không được coi là đồng ý.
- [ ] Lịch giao lưu ngày/khoảng giờ tuyệt đối, múi giờ, mức chắc chắn và phần hàng bao phủ; không che việc mất quyền nhận đủ bộ.
- [ ] Hai ý định tranh hàng, lượt mã hoặc suất cuối không cùng được cam kết vượt nguồn; thiếu một phần có kết quả đúng chính sách nhận toàn bộ/một phần.
- [ ] Gửi lại đúng ý định/bản trả cùng kết quả; nội dung khác báo xung đột; trạng thái chưa rõ được đối chiếu mà không mở cam kết trùng.
- [ ] Kiểm riêng trước/đúng/sau biên hạn cho ý định mới và đọc lại sau hạn cho ý định đã nhận; kết quả hai nhóm không bị đánh đồng.
- [ ] Nguồn đã chuyển phục vụ đơn thu đủ không bị tác vụ hết chờ thu cũ giải phóng hoặc bị tính chiếm hai lần.
- [ ] Phân biệt tạm giữ tiền, thực thu, nghĩa vụ hoàn đang mở, hoàn thành công và nghĩa vụ COD; kiểm thu muộn/thông báo lặp không nhân tiền.
- [ ] Trả một phần dùng phân bổ bản đã chốt và hạn mức từng đơn vị sau nghĩa vụ đang mở; lịch sử cũ không bị ghi đè bởi giá/lịch hiện tại.

## Tổng kết

Giá trị của một bước xác nhận không nằm ở việc nút bấm phản hồi nhanh, mà ở khả năng chỉ ra khách đã đồng ý điều gì và cửa hàng đã nhận điều gì. Khi giá, phí hoặc lịch đổi, giữ được ranh giới này mới bảo vệ được số tiền phải trả, phần hàng đã cam kết và quyền hoàn của từng món về sau.

## Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra ngày 17/12/2026. Dùng để đối chiếu khái niệm và hành vi sản phẩm cụ thể; Q17/Q18, chính sách phải đồng ý lại, mốc chấp nhận và phép phân bổ trong bài là thiết kế minh họa, không phải khẳng định Shopify áp dụng nguyên bộ quy tắc này.

1. [W3C WAI — Understanding SC 3.3.4: Error Prevention (Legal, Financial, Data)](https://www.w3.org/WAI/WCAG22/Understanding/error-prevention-legal-financial-data.html)  
   Tra cứu cơ chế giúp người dùng rà soát, xác nhận và sửa thông tin trước giao dịch quan trọng, cùng ví dụ xác nhận đơn mua. Tài liệu giải thích tiêu chí khả năng tiếp cận, không quy định công thức giá hoặc thời điểm cửa hàng nhận đơn của ca mẫu.
2. [Shopify Help Center — Creating draft orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/create-orders/create-draft)  
   Đối chiếu hai mục riêng về giữ tồn và khóa giá sản phẩm: tồn chưa giữ vẫn có thể được khách khác mua, còn khóa giá giúp duy trì giá báo. Đây là căn cứ tham khảo để đặt câu hỏi về phạm vi bảo lưu, không suy ra khóa giá đồng thời giữ phí hoặc suất giao.
3. [Shopify Help Center — Getting paid for draft orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/create-orders/get-paid)  
   Tra cứu mục xử lý bản nháp đã cũ khi sản phẩm, giá hoặc phí giao thay đổi; phân biệt cập nhật thông tin trước hoàn tất với nội dung đang hiển thị. Không lấy thao tác của quản trị viên trong nguồn làm sự đồng ý thay khách của bài này.
4. [Shopify Help Center — Setting up manual delivery dates](https://help.shopify.com/en/manual/fulfillment/setup/delivery-expectations/manual-delivery-dates)  
   Tra cứu khoảng ngày giao được tính từ thời gian chuẩn bị và vận chuyển, cùng điều kiện hiển thị. Nguồn giúp phân biệt ngày giao ước tính với suất giờ được giữ theo hợp đồng riêng; không chứng minh mọi lịch hiển thị đều là lịch hẹn chắc.
