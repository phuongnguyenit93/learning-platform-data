# Một nguồn tiền trả cho nhiều khoản vay

Một khách hàng có thể đồng thời có nhiều khoản vay, mỗi khoản có hợp đồng, đồng tiền, ngày đến hạn, dư nợ, lãi, phí và điều kiện trả nợ riêng. Khi ngân hàng nhận một khoản tiền duy nhất từ khách hàng, khoản tiền đó có thể được phân bổ cho nhiều khoản vay nếu hợp đồng, ủy quyền thu nợ và quy tắc sản phẩm cho phép.

Nghiệp vụ này cần quản lý hai cấp phân bổ: cấp thứ nhất xác định khoản tiền được chia cho những khoản vay nào và theo thứ tự nào; cấp thứ hai xác định trong từng khoản vay, tiền được dùng trả phí, lãi, gốc đến hạn, gốc quá hạn hoặc gốc trả trước theo thứ tự nào. Hai cấp này phải có căn cứ rõ ràng. Không mặc định mọi khoản vay cùng CIF đều được phép tự động thu từ một tài khoản, và không mặc định ngân hàng có quyền tự chọn thứ tự phân bổ khi khách hàng chưa ủy quyền hoặc hợp đồng chưa quy định.

Mục tiêu là bảo đảm một đồng tiền chỉ được sử dụng một lần, mỗi khoản vay được giảm đúng thành phần nghĩa vụ, dư nợ và trạng thái kỳ trả nợ được cập nhật chính xác, đồng thời có thể truy ngược từ nguồn tiền đến từng bút toán.

## 1. Phân biệt nguồn tiền, lệnh thu và khoản vay được thanh toán

Một giao dịch thu nợ có thể liên quan đến nhiều đối tượng:

| Đối tượng | Ý nghĩa | Thông tin phải xác định |
|---|---|---|
| Nguồn tiền | Tài khoản hoặc kênh mà tiền thực tế được thu. | Chủ tài khoản, đồng tiền, số dư khả dụng, trạng thái và quyền sử dụng. |
| Chỉ thị thanh toán/thu nợ | Yêu cầu khách hàng cho phép trích tiền hoặc chuyển tiền để trả nợ. | Mã chỉ thị, số tiền, thời điểm, phạm vi khoản vay và nội dung ủy quyền. |
| Giao dịch nguồn | Khoản tiền thực tế được ghi nợ ở tài khoản nguồn hoặc ghi có vào ngân hàng. | Mã giao dịch, số tiền, ngày giá trị và trạng thái quyết toán. |
| Khoản vay | Nghĩa vụ tín dụng được thanh toán. | Mã hợp đồng/khoản vay, đồng tiền, dư nợ và các kỳ đến hạn. |
| Dòng phân bổ | Phần tiền nguồn được gán cho một khoản vay và một thành phần nghĩa vụ. | Mã phân bổ, khoản vay, kỳ trả, gốc/lãi/phí và số tiền. |
| Bút toán | Ghi nhận kế toán của việc nhận tiền và thu hồi nghĩa vụ. | Tài khoản Nợ/Có, ngày hạch toán, ngày giá trị và mã tham chiếu. |

Một nguồn tiền 100 triệu có thể tạo nhiều dòng phân bổ, nhưng tổng các dòng phân bổ không được vượt số tiền thực nhận và được phép sử dụng. Mỗi dòng phân bổ phải giữ liên kết với cùng mã giao dịch nguồn; không tạo ra cảm giác rằng ngân hàng đã nhận nhiều khoản tiền riêng biệt.

## 2. Điều kiện được dùng một nguồn tiền trả nhiều khoản vay

Trước khi phân bổ, ngân hàng phải xác định:

- Chủ tài khoản nguồn có phải bên vay hoặc chủ thể được phép thanh toán thay không.
- Tài khoản có đủ số dư khả dụng và không bị phong tỏa/hạn chế.
- Khách hàng đã ủy quyền trích tiền cho phạm vi khoản vay nào.
- Ủy quyền có cho phép phân bổ một khoản tiền cho nhiều hợp đồng không.
- Các khoản vay có cùng khách hàng pháp lý hay thuộc các pháp nhân khác nhau.
- Hợp đồng có quy định thứ tự thu nợ giữa các khoản vay không.
- Có nghĩa vụ bắt buộc phải ưu tiên theo hợp đồng hoặc quy định áp dụng không.
- Đồng tiền nguồn có phù hợp với đồng tiền của từng khoản vay không.
- Có khoản trả nợ đang chờ, tranh chấp, hoàn tiền hoặc chỉ thị khác đã chiếm dụng số tiền không.
- Người phê duyệt có đủ thẩm quyền cho ngoại lệ hoặc phân bổ khác chỉ thị không.

Cùng một CIF không tự động chứng minh khách hàng đã đồng ý trích tiền cho mọi hợp đồng. Tài khoản chung, tài khoản của bên bảo lãnh, tài khoản của công ty liên quan hoặc tài khoản của người thân cần căn cứ ủy quyền riêng. Ngân hàng không được lấy tiền của một pháp nhân trong nhóm để trả nợ pháp nhân khác chỉ vì hai bên có quan hệ sở hữu hoặc dùng chung người đại diện.

## 3. Hai cấp thứ tự phân bổ

Cần tách thứ tự giữa các khoản vay và thứ tự trong từng khoản vay.

**Cấp 1 — phân bổ giữa các khoản vay**

Có thể dựa trên:
- Chỉ thị cụ thể của khách hàng, nếu hợp đồng cho phép.
- Thứ tự thu nợ tự động đã được khách hàng chấp thuận.
- Quy tắc ưu tiên khoản quá hạn hoặc khoản có ngày đến hạn sớm hơn trong hợp đồng.
- Quyết định thu nợ/thu hồi nợ có thẩm quyền.
- Thỏa thuận xử lý nhiều nghĩa vụ được ký với khách hàng.

**Cấp 2 — phân bổ trong từng khoản vay**

Có thể phải phân bổ vào:
- Phí và chi phí đến hạn.
- Lãi quá hạn.
- Lãi trong hạn.
- Gốc quá hạn.
- Gốc đến hạn.
- Gốc trả trước hạn.
- Khoản nghĩa vụ khác theo hợp đồng.

Thứ tự cụ thể phụ thuộc sản phẩm, hợp đồng và quy định áp dụng. Ví dụ trong bài này giả định hồ sơ ủy quyền cho phép ưu tiên khoản vay quá hạn trước, sau đó đến khoản đến hạn sớm hơn; trong từng khoản vay, thứ tự là phí, lãi, rồi gốc đến hạn. Đây là giả định của tình huống, không phải thứ tự bắt buộc chung cho mọi ngân hàng.

Nếu chỉ thị khách hàng và hợp đồng mâu thuẫn, phải dừng phân bổ phần đang tranh chấp để xác minh. Không tự chọn cách có lợi cho ngân hàng hoặc tự chuyển tiền sang một khoản vay khác.

## 4. Bộ dữ liệu khoản vay dùng trong ví dụ

Khách hàng X có ba khoản vay bằng VND tại cùng ngân hàng. Một khoản thu nợ duy nhất 100.000.000 đồng được ghi nợ từ tài khoản thanh toán của chính khách hàng X. Hợp đồng và ủy quyền thu nợ cho phép dùng nguồn tiền này trả cả ba khoản vay, với thứ tự ưu tiên khoản quá hạn B, tiếp theo A rồi C.

Tại thời điểm nhận tiền, nghĩa vụ đến hạn được xác định như sau:

| Khoản vay | Dư nợ gốc trước thu (triệu) | Gốc đến hạn (triệu) | Lãi đến hạn (triệu) | Phí đến hạn (triệu) | Tổng đến hạn (triệu) | Tình trạng |
|---|---:|---:|---:|---:|---:|---|
| A | 150 | 30 | 2,0 | 0,5 | 32,5 | Đến hạn |
| B | 90 | 25 | 1,5 | 0,5 | 27,0 | Quá hạn |
| C | 200 | 40 | 3,0 | 0 | 43,0 | Đến hạn |
| **Tổng** | **440** | **95** | **6,5** | **1,0** | **102,5** | |

Nguồn tiền thực nhận là 100.000.000 đồng, thấp hơn tổng nghĩa vụ 102.500.000 đồng. Do đó sẽ còn thiếu 2.500.000 đồng sau phân bổ. Theo thứ tự ưu tiên đã được chấp thuận, ngân hàng thanh toán đủ B, đủ A, sau đó phân bổ phần còn lại cho C.

Các số liệu chỉ là tình huống học tập. Thời điểm đến hạn, số ngày quá hạn, lãi và phí thực tế phải lấy từ hợp đồng, lịch trả nợ và ngày giá trị của khoản tiền.

## 5. Phân bổ nguồn tiền 100 triệu giữa ba khoản vay

Thứ tự cấp 1 là B → A → C:

| Thứ tự | Khoản vay | Nghĩa vụ đến hạn (triệu) | Số phân bổ (triệu) | Còn thiếu sau phân bổ (triệu) |
|---:|---|---:|---:|---:|
| 1 | B | 27,0 | 27,0 | 0 |
| 2 | A | 32,5 | 32,5 | 0 |
| 3 | C | 43,0 | 40,5 | 2,5 |
| **Tổng** | | **102,5** | **100,0** | **2,5** |

Không được ghi nhận 102,5 triệu đồng đã thu chỉ vì đó là tổng nghĩa vụ đến hạn. Ngân hàng chỉ nhận và phân bổ 100 triệu đồng; 2,5 triệu còn thiếu vẫn là nghĩa vụ chưa được thanh toán.

Cũng không được tự phân bổ theo tỷ lệ 100/102,5 cho cả ba khoản vay nếu hợp đồng/ủy quyền đã quy định thứ tự ưu tiên B → A → C. Phương pháp tỷ lệ chỉ dùng khi có căn cứ thỏa thuận hoặc quy tắc được phê duyệt.

## 6. Phân bổ trong từng khoản vay

Giả định thứ tự trong mỗi khoản là phí, lãi, rồi gốc đến hạn.

| Khoản vay | Phí thu (triệu) | Lãi thu (triệu) | Gốc thu (triệu) | Tổng phân bổ (triệu) |
|---|---:|---:|---:|---:|
| B | 0,5 | 1,5 | 25,0 | 27,0 |
| A | 0,5 | 2,0 | 30,0 | 32,5 |
| C | 0 | 3,0 | 37,5 | 40,5 |
| **Tổng** | **1,0** | **6,5** | **92,5** | **100,0** |

Khoản C chỉ nhận 40,5 triệu đồng. Sau khi thu đủ 3 triệu lãi, còn 37,5 triệu được phân bổ vào gốc. Vì gốc đến hạn của C là 40 triệu đồng nên còn thiếu 2,5 triệu gốc đến hạn.

Không ghi giảm gốc C 40,5 triệu đồng; 3 triệu trong số đó là lãi. Không ghi giảm gốc toàn danh mục 100 triệu đồng; số gốc thực thu chỉ là 92,5 triệu đồng.

## 7. Dư nợ sau phân bổ và trạng thái từng kỳ

| Khoản vay | Dư nợ gốc trước (triệu) | Gốc thu (triệu) | Dư nợ gốc sau (triệu) | Gốc kỳ còn thiếu (triệu) | Lãi/phí kỳ còn thiếu |
|---|---:|---:|---:|---:|---|
| A | 150 | 30 | 120 | 0 | 0 |
| B | 90 | 25 | 65 | 0 | 0 |
| C | 200 | 37,5 | 162,5 | 2,5 | 0 |
| **Tổng** | **440** | **92,5** | **347,5** | **2,5** | |

Sau giao dịch:
- Khoản B được thanh toán đủ nghĩa vụ trong ví dụ; trạng thái kỳ quá hạn có thể chuyển sang đã thanh toán đủ sau khi bút toán được ghi nhận.
- Khoản A được thanh toán đủ kỳ đến hạn.
- Khoản C đã trả đủ lãi nhưng còn thiếu 2,5 triệu đồng gốc đến hạn; kỳ C không được đánh dấu đã thanh toán đủ.
- Dư nợ gốc toàn bộ ba khoản giảm từ 440 triệu xuống 347,5 triệu đồng.
- Không có khoản nào được tất toán toàn bộ vì cả ba khoản vẫn còn dư nợ gốc sau kỳ.

Nếu hợp đồng quy định khoản trả thiếu làm phát sinh trạng thái quá hạn, phần gốc 2,5 triệu của C tiếp tục được theo dõi quá hạn theo ngày và quy tắc áp dụng. Không tự chuyển toàn bộ khoản vay C sang trạng thái bình thường chỉ vì đã nhận phần lớn số tiền kỳ.

## 8. Bút toán minh họa khi nguồn tiền là tài khoản thanh toán của khách hàng

Từ góc độ sổ kế toán ngân hàng, khi tài khoản tiền gửi của khách hàng bị ghi nợ 100 triệu đồng, ngân hàng giảm nghĩa vụ tiền gửi và ghi giảm các khoản phải thu tương ứng.

Bút toán minh họa, giả định lãi và phí đã được ghi nhận phải thu trước đó:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản thanh toán khách hàng X | Tiền gửi khách hàng X: 100.000.000 | |
| Thu gốc khoản vay B | | Cho vay khách hàng B: 25.000.000 |
| Thu gốc khoản vay A | | Cho vay khách hàng A: 30.000.000 |
| Thu gốc khoản vay C | | Cho vay khách hàng C: 37.500.000 |
| Thu lãi ba khoản vay | | Lãi phải thu: 6.500.000 |
| Thu phí hai khoản vay | | Phí phải thu: 1.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Nếu lãi/phí chưa được ghi nhận phải thu trước đó, tài khoản Có có thể là thu nhập lãi/thu nhập phí hoặc tài khoản phù hợp theo chính sách kế toán. Không được ghi nhận đồng thời vào khoản phải thu và thu nhập cho cùng một khoản tiền.

Bút toán tổng hợp trên cần có chi tiết phân bổ theo từng khoản vay, kỳ trả và thành phần nghĩa vụ. Một dòng Có tổng hợp 92,5 triệu vào tài khoản cho vay chung không đủ nếu ngân hàng cần truy nguyên dư nợ của từng khoản vay.

Nếu nguồn tiền đến từ ngân hàng khác, bên Nợ có thể là tiền thanh toán/tiền gửi tại ngân hàng khác hoặc tài khoản trung gian nhận tiền thay vì tiền gửi khách hàng X. Bản chất phân bổ bên Có vào gốc, lãi và phí của từng khoản vay vẫn phải rõ.

## 9. Sổ phân bổ chi tiết và liên kết nguồn tiền

Một giao dịch nguồn duy nhất cần có một bản ghi nguồn và nhiều dòng con phân bổ. Ví dụ:

| Mã giao dịch nguồn | Mã phân bổ | Khoản vay | Thành phần | Số tiền |
|---|---|---|---|---:|
| SRC-100 | ALLOC-001 | B | Phí | 500.000 |
| SRC-100 | ALLOC-002 | B | Lãi | 1.500.000 |
| SRC-100 | ALLOC-003 | B | Gốc | 25.000.000 |
| SRC-100 | ALLOC-004 | A | Phí | 500.000 |
| SRC-100 | ALLOC-005 | A | Lãi | 2.000.000 |
| SRC-100 | ALLOC-006 | A | Gốc | 30.000.000 |
| SRC-100 | ALLOC-007 | C | Lãi | 3.000.000 |
| SRC-100 | ALLOC-008 | C | Gốc | 37.500.000 |
| **SRC-100** | **Tổng phân bổ** | | | **100.000.000** |

Điều kiện đối chiếu bắt buộc:
- Tổng số tiền nguồn đã quyết toán bằng tổng số tiền đã phân bổ cộng phần chưa phân bổ/hoàn trả.
- Tổng các dòng con của SRC-100 không vượt 100 triệu đồng.
- Mỗi dòng phân bổ thuộc đúng một khoản vay và một thành phần nghĩa vụ.
- Mỗi dòng có ngày giá trị, đồng tiền, mã kỳ trả và bút toán tương ứng.
- Không dùng cùng một dòng nguồn cho hai khoản vay hai lần.
- Nếu còn 2,5 triệu nghĩa vụ chưa trả, khoản này vẫn nằm ở sổ nghĩa vụ của C, không nằm trong số tiền nguồn đã phân bổ.

## 10. Khi khách hàng không chỉ định thứ tự giữa các khoản vay

Nếu khách hàng chỉ gửi một khoản tiền 100 triệu mà không chỉ rõ khoản vay nào được thanh toán, ngân hàng phải áp dụng điều khoản thu nợ tự động đã được chấp thuận. Nếu không có quy tắc rõ, cần yêu cầu khách hàng xác nhận hoặc chuyển xử lý theo quy trình được phê duyệt.

Các cách xử lý có thể được sản phẩm quy định:
- Ưu tiên khoản vay quá hạn trước.
- Ưu tiên nghĩa vụ có ngày đến hạn sớm nhất.
- Ưu tiên khoản vay theo thứ tự đã đăng ký trong ủy quyền.
- Phân bổ theo tỷ lệ giữa các nghĩa vụ cùng cấp ưu tiên.
- Chỉ trả khoản vay được khách hàng nêu trong nội dung chuyển tiền.
- Tạm giữ phần chưa xác định được đích đến cho đến khi có chỉ thị hợp lệ.

Không tự lấy một khoản tiền gửi vào tài khoản có nội dung chung “trả nợ” để trả bất kỳ khoản vay nào của khách hàng nếu chưa có quyền phân bổ. Nội dung chuyển khoản có thể là thông tin tham khảo, không thay thế ủy quyền hoặc điều khoản thu nợ.

## 11. Nguồn tiền của bên thứ ba, tài khoản chung và khách hàng liên quan

Một nguồn tiền có thể đến từ:
- Tài khoản thanh toán đứng tên chính bên vay.
- Tài khoản chung có nhiều chủ tài khoản.
- Tài khoản của người bảo lãnh hoặc người trả nợ thay.
- Tài khoản của công ty mẹ/công ty con hoặc pháp nhân liên quan.
- Khoản thu từ bên mua hàng hoặc đối tác trả thay.
- Tiền bán tài sản bảo đảm hoặc khoản thu hồi khác.

Ngân hàng phải xác minh người trả tiền có quyền thanh toán nghĩa vụ của từng bên vay và việc sử dụng nguồn tiền không vi phạm thỏa thuận. Nếu một cá nhân muốn dùng tiền trả cho ba khoản vay của ba pháp nhân khác nhau, phải có căn cứ thanh toán thay và xác định rõ phần tiền cho từng pháp nhân. Quan hệ gia đình, sở hữu hoặc bảo lãnh không tự động cho phép trích tiền.

Với tài khoản chung, phải kiểm tra quy tắc chữ ký và quyền định đoạt. Nếu cần hai chữ ký, chỉ một chủ tài khoản yêu cầu thu nợ không đủ để trích toàn bộ số tiền. Với tài khoản của bên bảo lãnh, phải đối chiếu phạm vi nghĩa vụ bảo lãnh và điều kiện gọi bảo lãnh; không tự coi đó là nguồn thu nợ thông thường.

## 12. Nhiều đồng tiền và quy đổi khi trả nhiều khoản vay

Nếu nguồn tiền và các khoản vay khác đồng tiền, ngân hàng phải xác định:
- Đồng tiền nguồn.
- Đồng tiền của từng khoản vay.
- Tỷ giá áp dụng cho từng khoản phân bổ.
- Thời điểm chốt tỷ giá và thời hạn báo giá.
- Phí chuyển đổi, phí ngân hàng trung gian và bên chịu phí.
- Quy tắc làm tròn từng dòng và phần chênh lệch do làm tròn.
- Thứ tự xử lý nếu tỷ giá thay đổi làm nguồn tiền không đủ.

Không dùng một số tiền quy đổi tổng để bỏ qua chênh lệch giữa các khoản vay. Mỗi dòng phân bổ cần lưu số tiền nguyên tệ, tỷ giá, số tiền quy đổi và ngày giá trị. Nếu số tiền nguồn sau quy đổi không đủ cho toàn bộ các khoản đến hạn, xử lý phần thiếu theo thứ tự ưu tiên được phép; không tự ghi nhận đã trả đủ.

## 13. Tiền nhận một phần và xử lý nghĩa vụ còn thiếu

Khi nguồn tiền thấp hơn tổng nghĩa vụ, cần xác định:
- Khoản vay nào được thanh toán trước.
- Kỳ nào được thanh toán đủ.
- Kỳ nào được thanh toán một phần.
- Phần tiền được phân bổ vào phí, lãi và gốc.
- Thành phần còn thiếu và ngày bắt đầu quá hạn.
- Có cho phép trả một phần hay không.
- Có cần thông báo khách hàng và cập nhật lịch thu tự động không.

Trong ví dụ, B và A được trả đủ; C còn thiếu 2,5 triệu đồng gốc. Hệ thống phải lưu:
- Số tiền yêu cầu trả C: 43 triệu.
- Số tiền thực phân bổ C: 40,5 triệu.
- Gốc đã trả: 37,5 triệu.
- Lãi đã trả: 3 triệu.
- Gốc còn thiếu: 2,5 triệu.

Không ghi nhận C đã hoàn thành kỳ chỉ vì dòng phân bổ tổng 40,5 triệu được xử lý thành công. Không chuyển phần 2,5 triệu thiếu sang một khoản vay khác hoặc tự tạo khoản vay mới.

## 14. Tiền dư sau khi thanh toán các khoản đến hạn

Nếu nguồn tiền lớn hơn tổng nghĩa vụ đến hạn, phần dư cần được xử lý theo chỉ thị và hợp đồng. Có thể:
- Giữ lại trong tài khoản thanh toán của khách hàng.
- Hoàn trả khách hàng.
- Phân bổ trả trước gốc cho một khoản vay nếu khách hàng yêu cầu và được chấp thuận.
- Dùng trả kỳ tiếp theo nếu sản phẩm và khách hàng đã đồng ý.
- Chuyển vào tài khoản chờ xử lý trong thời gian xác minh nội dung.

Không tự động trả trước gốc hoặc thu trước lãi của kỳ chưa đến hạn nếu chưa có căn cứ. Nếu khách hàng muốn trả trước cho nhiều khoản vay, cần ghi rõ số tiền từng khoản và phương thức tính phí trả trước nếu có.

Ví dụ nguồn tiền 110 triệu trong khi tổng nghĩa vụ ba khoản chỉ 102,5 triệu: sau khi phân bổ đủ 102,5 triệu, còn 7,5 triệu chưa được tự ý gán. Phần này phải được giữ/hoàn hoặc phân bổ trả trước theo chỉ thị hợp lệ; không ghi giảm gốc một cách mặc định.

## 15. Thứ tự thu gốc, lãi và phí trong từng khoản vay

Thứ tự trong từng khoản vay có thể khác nhau theo sản phẩm và hợp đồng. Ngân hàng phải phân biệt:
- Phí đến hạn và phí quá hạn.
- Lãi trong hạn và lãi quá hạn.
- Gốc đến hạn và gốc quá hạn.
- Gốc trả trước.
- Khoản phạt hoặc chi phí thu hồi nợ nếu có căn cứ.

Nếu hợp đồng quy định thu lãi quá hạn trước gốc, không được áp dụng thứ tự phí → lãi → gốc của ví dụ này. Nếu có nhiều kỳ chưa trả, cần xác định kỳ nào được thanh toán trước và cách phân bổ cho từng kỳ. Phải lưu thứ tự áp dụng trong phiên bản quy tắc có hiệu lực tại ngày nhận tiền.

Khi khách hàng thanh toán thiếu, không được tự phân bổ toàn bộ vào gốc để giảm dư nợ nếu hợp đồng yêu cầu thu phí/lãi trước. Việc ghi giảm gốc sai làm sai lãi kỳ sau, dư nợ, trạng thái quá hạn và số tiền tất toán.

## 16. Ảnh hưởng đến hạn mức và khả năng rút vốn

Thu gốc từ một nguồn tiền cho nhiều khoản vay có thể làm thay đổi dư nợ và phần hạn mức đã sử dụng, nhưng không phải khoản nào cũng khôi phục hạn mức.

- Khoản vay theo món/không quay vòng: thu gốc làm giảm dư nợ, không tự khôi phục quyền rút vốn.
- Hạn mức quay vòng: phần gốc được thu có thể khôi phục khả năng sử dụng nếu hợp đồng cho phép.
- Hạn mức tổng của nhóm: mức sử dụng nhóm giảm theo phương pháp tính phơi nhiễm và thời điểm ghi nhận.
- Cam kết bảo lãnh/thư tín dụng: không tự giảm chỉ vì khách hàng trả một khoản vay khác; phải giải tỏa đúng cam kết.
- Khoản trả trước: có thể làm giảm gốc và thay đổi lịch, nhưng cần xác nhận cách khôi phục hạn mức nếu có.

Trong ví dụ, A, B, C đều là khoản vay theo món nên tổng dư nợ gốc giảm 92,5 triệu đồng. Không có hạn mức quay vòng được khôi phục. Nếu A là khoản vay quay vòng, phần gốc 30 triệu chỉ khôi phục hạn mức khi hợp đồng quy định và khoản thu đã được ghi nhận có hiệu lực.

## 17. Trạng thái nghiệp vụ của nguồn tiền và dòng phân bổ

Nguồn tiền và từng dòng phân bổ cần có trạng thái riêng:

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Giao dịch nguồn | Khởi tạo | Chưa có tiền thực nhận. |
| Giao dịch nguồn | Đang xác thực | Đang kiểm tra chủ tài khoản, số dư và quyền trích tiền. |
| Giao dịch nguồn | Đã ghi nợ/đã nhận tiền | Tiền đã được ghi nhận theo quy tắc. |
| Giao dịch nguồn | Chưa rõ kết quả | Có timeout hoặc thiếu xác nhận cuối. |
| Giao dịch nguồn | Bị từ chối | Không thu được tiền. |
| Giao dịch nguồn | Đã hoàn/đảo | Tiền đã được hoàn hoặc bút toán nguồn được đảo hợp lệ. |
| Dòng phân bổ | Chờ phân bổ | Tiền đã nhận nhưng chưa xác định đủ khoản vay/ưu tiên. |
| Dòng phân bổ | Đã phân bổ | Đã gán số tiền vào khoản vay/thành phần cụ thể. |
| Dòng phân bổ | Phân bổ một phần | Chỉ thanh toán một phần nghĩa vụ. |
| Dòng phân bổ | Chờ đối soát | Nguồn và sổ khoản vay chưa khớp. |
| Dòng phân bổ | Đã đảo/điều chỉnh | Có căn cứ đảo hoặc sửa phân bổ, liên kết dòng gốc. |

Không chuyển giao dịch nguồn sang đã thu nếu mới có thông báo chuyển tiền từ khách hàng nhưng ngân hàng chưa nhận tiền. Không chuyển kỳ trả nợ sang đã thanh toán đủ khi dòng phân bổ mới ở trạng thái chờ hoặc chưa ghi sổ.

## 18. Phân biệt retry một nguồn tiền với hai khoản thanh toán hợp lệ

Một chỉ thị thu nợ có thể được gửi lại do timeout, mất phản hồi hoặc kênh thanh toán chạy lại. Retry phải liên kết với giao dịch nguồn gốc và không tạo thêm tiền hoặc phân bổ thêm lần nữa.

| Tiêu chí | Retry cùng chỉ thị nguồn | Hai khoản thanh toán độc lập |
|---|---|---|
| Mã chỉ thị | Cùng mã nguồn gốc. | Hai mã nguồn riêng. |
| Ý định khách hàng | Một lần trả tiền được gửi lại để tra cứu/tiếp tục. | Hai lần thanh toán riêng, mỗi lần được xác nhận. |
| Số tiền thực nhận | Chỉ một khoản tiền thực nhận. | Có hai khoản tiền thực nhận độc lập. |
| Tổng phân bổ | Chỉ phân bổ một lần. | Mỗi nguồn phân bổ một lần, tổng không vượt tổng tiền thực nhận. |
| Dư nợ | Giảm một lần theo số gốc được phân bổ. | Có thể giảm thêm nếu cả hai khoản hợp lệ. |
| Phí | Không thu trùng chỉ vì retry. | Tính theo biểu phí nếu mỗi giao dịch độc lập phát sinh phí. |
| Đối soát | Mọi lần gửi lại tham chiếu mã nguồn gốc. | Đối chiếu riêng hai mã và hai dòng tiền. |

Ví dụ một lệnh SRC-100 trị giá 100 triệu đã được ghi nợ tài khoản và phân bổ cho B, A, C như bảng trên nhưng phản hồi bị mất. Khi SRC-100 được gửi lại:
- Ngân hàng tra cứu trạng thái nguồn và các dòng ALLOC-001 đến ALLOC-008.
- Nếu đã thành công, trả kết quả của SRC-100.
- Không ghi nợ tài khoản thêm 100 triệu.
- Không phân bổ thêm 100 triệu vào các khoản vay.
- Không giảm dư nợ gốc thêm 92,5 triệu.

Nếu khách hàng thực hiện hai lệnh độc lập SRC-101 và SRC-102, mỗi lệnh 50 triệu và có hai xác nhận riêng, ngân hàng có thể phân bổ tổng 100 triệu theo chỉ thị/ủy quyền có hiệu lực. Mỗi nguồn phải có các dòng con riêng; không gộp hai giao dịch nguồn thành một mã để mất khả năng truy vết. Nếu hai lệnh độc lập cùng trừ tiền một tài khoản, cả hai đều được ghi nhận khi mỗi lệnh hợp lệ và tài khoản đủ điều kiện; điều này khác với retry cùng một lệnh.

Nếu cùng mã SRC-100 được gửi lại với số tiền, tài khoản nguồn hoặc danh sách khoản vay khác, phải báo xung đột nội dung. Không ghi đè chỉ thị gốc; yêu cầu khách hàng tạo chỉ thị mới và phê duyệt lại nếu cần.

## 19. Hoàn tiền, đảo giao dịch nguồn và điều chỉnh phân bổ

Cần phân biệt:
- Giao dịch nguồn bị từ chối trước khi ghi nợ: không có tiền để phân bổ.
- Giao dịch nguồn đã ghi nợ nhưng bị ngân hàng nhận trả lại: ghi nhận tiền hoàn thực tế và xác định các dòng phân bổ có được đảo hay không.
- Một dòng phân bổ ghi nhầm khoản vay: điều chỉnh dòng sai và tạo dòng đúng có liên kết.
- Khách hàng hoàn tất giao dịch nguồn nhưng sau đó yêu cầu chuyển phần tiền thừa: xử lý hoàn tiền theo chỉ thị.
- Một khoản thanh toán bị đảo một phần: chỉ đảo đúng số tiền và thành phần đã xác nhận.

Nếu nguồn SRC-100 đã được phân bổ nhưng sau đó ngân hàng nhận trả lại toàn bộ tiền, không được chỉ hoàn số dư tài khoản khách hàng mà bỏ nguyên trạng thái các khoản vay đã giảm. Phải đảo các dòng phân bổ theo thứ tự và căn cứ phù hợp, khôi phục dư nợ, lãi/phí và trạng thái kỳ nếu điều kiện đảo được đáp ứng. Nếu chỉ hoàn một phần, cần xác định dòng phân bổ nào bị ảnh hưởng theo hợp đồng và quyết định có thẩm quyền.

Không xóa lịch sử phân bổ đã ghi sổ. Dùng bút toán đảo/điều chỉnh có mã tham chiếu đến dòng gốc, lưu số tiền trước/sau và người phê duyệt.

## 20. Giao dịch chưa rõ kết quả và cách xử lý lệch một phía

Nếu tài khoản nguồn đã bị ghi nợ nhưng một hoặc nhiều khoản vay chưa được cập nhật, hoặc sổ khoản vay đã giảm nhưng giao dịch nguồn chưa xác nhận, cần giữ trạng thái tra soát.

Quy trình:
1. Ghi lại mã giao dịch nguồn, mã chỉ thị, tài khoản nguồn, số tiền, đồng tiền và ngày giá trị.
2. Tra cứu kết quả ghi nợ/nhận tiền tại kênh nguồn.
3. Tra cứu tất cả dòng phân bổ con và bút toán của từng khoản vay.
4. Xác định dòng nào đã phân bổ, dòng nào còn chờ và dòng nào bị lỗi.
5. Nếu nguồn đã thành công, tiếp tục xử lý các dòng còn thiếu theo chỉ thị gốc; không thu lại tiền.
6. Nếu nguồn chưa thành công, không tạo phân bổ và không giảm dư nợ.
7. Nếu chỉ một phần phân bổ đã thành công, giữ phần đã ghi sổ và tiếp tục/đảo phần còn lại theo kết quả tra soát; không chạy lại toàn bộ như giao dịch mới.
8. Nếu nguồn bị trả lại, xử lý đảo theo số tiền thực hoàn và các dòng con bị ảnh hưởng.
9. Đối chiếu dư nợ, lãi, phí, trạng thái kỳ và số dư tài khoản nguồn.
10. Lưu kết quả cuối, người xử lý và thời điểm hoàn tất.

Không tạo một giao dịch thu nợ mới chỉ để sửa tình trạng thiếu cập nhật. Không dùng bút toán tổng để làm khớp số dư ba khoản vay mà không xác định dòng phân bổ gây chênh lệch.

## 21. Nhiều nguồn tiền cùng trả một khoản vay hoặc nhiều khoản vay

Một khách hàng có thể trả cùng ngày từ nhiều nguồn:
- Tài khoản thanh toán chính.
- Tài khoản phụ.
- Khoản chuyển đến từ ngân hàng khác.
- Tiền thu hộ hoặc nguồn tiền được ủy quyền.

Mỗi nguồn phải có mã và số tiền riêng. Việc phân bổ phải xét thứ tự thời gian/ngày giá trị và quy tắc ưu tiên. Nếu nguồn thứ nhất đã trả đủ một khoản vay, nguồn thứ hai không được tiếp tục thu cùng nghĩa vụ đó trừ khi khách hàng chỉ thị trả trước hoặc còn nghĩa vụ khác.

Ví dụ A đã được trả đủ bằng SRC-100; sau đó SRC-101 tiếp tục đến. Ngân hàng phải tính lại nghĩa vụ còn lại của A trước khi phân bổ SRC-101. Không sử dụng số dư nghĩa vụ trước SRC-100 để phân bổ lại và làm dư nợ âm.

## 22. Phê duyệt, quyền thao tác và kiểm soát ngoại lệ

Các hành động cần được phân quyền:
- Thiết lập hoặc thay đổi thứ tự phân bổ tự động giữa các khoản vay.
- Cho phép tài khoản nguồn thanh toán thay cho bên vay.
- Phân bổ một nguồn tiền cho nhiều pháp nhân/khoản vay.
- Thay đổi khoản vay nhận tiền sau khi nguồn đã được ghi nhận.
- Miễn/giảm lãi, phí hoặc phạt.
- Đảo một phần/toàn bộ dòng phân bổ đã ghi sổ.
- Hoàn tiền hoặc chuyển tiền thừa.
- Xử lý ngoại lệ khi hợp đồng và chỉ thị khách hàng mâu thuẫn.

Người lập chỉ thị không tự phê duyệt ngoại lệ nếu ma trận yêu cầu tách biệt. Mỗi quyết định cần có căn cứ, người phê duyệt, phạm vi, ngày hiệu lực và dấu vết thông báo khách hàng.

Nếu một khoản vay thuộc pháp nhân khác, không được dùng quyền phê duyệt của người đại diện pháp nhân nguồn để tự động quyết định thanh toán nghĩa vụ của pháp nhân nhận nợ, trừ khi có ủy quyền/điều khoản hợp lệ.

## 23. Tải cao, độ trễ và tính đúng của phân bổ

Ngày đến hạn hàng loạt hoặc ngày khách hàng nhận doanh thu có thể tạo nhiều khoản thu đồng thời. Ngân hàng cần bảo đảm cùng một nguồn tiền không được phân bổ vượt số tiền nhận, và một nghĩa vụ không bị giảm hai lần.

Các chỉ tiêu cần theo dõi:
- Thời gian xác định nghĩa vụ hiện tại của tất cả khoản vay liên quan.
- Thời gian kiểm tra ủy quyền và thứ tự phân bổ.
- Thời gian ghi nhận nguồn tiền và cập nhật các khoản vay.
- Thời gian phản ánh dư nợ, lãi, phí và trạng thái từng kỳ.
- Thời gian xử lý giao dịch chưa rõ kết quả.
- Tỷ lệ xử lý theo p95/p99.
- Số nguồn bị phân bổ trùng, phân bổ sai khoản vay hoặc vượt số tiền nhận.
- Số khoản vay giảm dư nợ nhưng tài khoản nguồn chưa được ghi nợ hoặc quyết toán.

Ngưỡng cụ thể phụ thuộc cam kết vận hành. Ví dụ minh họa: 95% khoản thu nội bộ được phân bổ đến tất cả khoản vay trong 3 giây sau khi nguồn tiền ghi sổ; 99% giao dịch có trạng thái cuối trong 5 giây; giao dịch lệch một phía được đưa vào danh sách đối soát trong chu kỳ vận hành. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, phải bảo đảm:
- Tổng dòng phân bổ của một mã nguồn không vượt tiền thực nhận.
- Một mã nguồn chỉ tạo một bộ phân bổ có hiệu lực.
- Hai mã nguồn độc lập được phân bổ riêng.
- Một khoản vay không bị thu quá số nghĩa vụ, trừ trả trước có chỉ thị.
- Gốc, lãi và phí được ghi đúng thành phần.
- Một khoản tiền không được dùng cho hai khoản vay hoặc hai kỳ.
- Thứ tự ưu tiên không thay đổi giữa chừng khi đang xử lý cùng một nguồn.
- Mọi dòng phân bổ có thể truy ngược đến nguồn tiền và bút toán.
- Sổ tài khoản nguồn, sổ khoản vay và báo cáo thu nợ nhất quán.

## 24. Đối soát cuối ngày

Đối soát phải bắt đầu từ giao dịch nguồn và đi đến từng khoản vay, không chỉ so tổng tiền thu với tổng dư nợ giảm.

Các nội dung cần đối chiếu:
- Số tiền thực ghi nợ tài khoản nguồn hoặc thực nhận từ kênh thanh toán.
- Chủ tài khoản nguồn và phạm vi ủy quyền.
- Mã chỉ thị và trạng thái giao dịch nguồn.
- Tổng các dòng phân bổ theo mã nguồn.
- Khoản vay, kỳ trả và thành phần gốc/lãi/phí của từng dòng.
- Dư nợ trước/sau từng khoản vay.
- Nghĩa vụ còn thiếu sau phân bổ.
- Phần tiền chưa phân bổ, hoàn trả hoặc đang treo.
- Bút toán sổ tiền gửi, sổ khoản vay, lãi phải thu và phí phải thu.
- Giao dịch retry, đảo, hoàn và điều chỉnh.
- Các khoản đang tra soát và tuổi tồn đọng.

Trong ví dụ SRC-100:
- Tiền nguồn: 100 triệu.
- Gốc thu: 92,5 triệu.
- Lãi thu: 6,5 triệu.
- Phí thu: 1 triệu.
- Tổng phân bổ: 100 triệu.
- Nghĩa vụ đến hạn chưa trả: 2,5 triệu gốc của C.
- Dư nợ gốc ba khoản sau thu: 347,5 triệu.

Nếu sổ nguồn ghi nợ 100 triệu nhưng tổng dòng phân bổ chỉ 99 triệu, cần xác định 1 triệu còn treo hoặc thiếu dòng. Nếu tổng phân bổ là 101 triệu, phải chặn/điều tra vì đã sử dụng vượt số tiền nguồn. Không điều chỉnh tổng hợp để ép số liệu khớp mà không xác định giao dịch gây lệch.

## 25. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Nguồn tiền | Mã nguồn, chủ tài khoản, số tiền, đồng tiền, trạng thái, ngày ghi nợ/nhận và ngày giá trị. |
| Ủy quyền | Phạm vi khoản vay, quyền trích tiền, thứ tự phân bổ, thời hạn và người chấp thuận. |
| Khoản vay | Mã hợp đồng, bên vay, dư nợ, lãi/phí, kỳ đến hạn và trạng thái. |
| Quy tắc ưu tiên | Thứ tự giữa khoản vay, thứ tự trong khoản vay, phiên bản và ngày hiệu lực. |
| Dòng phân bổ | Mã phân bổ, mã nguồn, khoản vay, kỳ, thành phần, số tiền và trạng thái. |
| Bút toán | Tài khoản Nợ/Có, số tiền, ngày hạch toán, ngày giá trị và tham chiếu. |
| Phê duyệt | Người lập, người kiểm soát, người duyệt, căn cứ và ngoại lệ. |
| Điều chỉnh | Dòng gốc, lý do đảo/sửa, số tiền, người duyệt và bút toán liên quan. |
| Thông báo | Số tiền thu, khoản vay được trả, phần còn thiếu và kênh/thời điểm thông báo. |
| Đối soát | Số liệu nguồn, tổng phân bổ, dư nợ sau thu, chênh lệch và người xử lý. |

Hồ sơ phải cho phép dựng lại một nguồn tiền đã được chia thành những dòng nào, vì sao từng khoản vay được ưu tiên, bao nhiêu tiền trả gốc/lãi/phí, ai phê duyệt và kết quả cuối cùng của từng nghĩa vụ.

## 26. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Một nguồn trả ba khoản vay | Nguồn 100 triệu, nghĩa vụ A 32,5; B 27; C 43 triệu. | Tổng phân bổ đúng 100 triệu; còn thiếu 2,5 triệu; không ghi nhận thu 102,5 triệu. |
| Ưu tiên khoản quá hạn | Ủy quyền quy định B trước A rồi C. | Phân bổ B đủ 27 triệu, A đủ 32,5 triệu, phần còn lại cho C. |
| Thứ tự trong khoản vay | Quy tắc ví dụ: phí, lãi, gốc. | B/A/C được tách đúng thành phần; tổng gốc thu 92,5 triệu, lãi 6,5 triệu, phí 1 triệu. |
| Phân bổ thiếu ở khoản cuối | C nhận 40,5 triệu trên nghĩa vụ 43 triệu. | Thu 3 triệu lãi và 37,5 triệu gốc; còn thiếu 2,5 triệu gốc. |
| Dư nợ sau thu | Gốc trước A/B/C là 150/90/200 triệu. | Gốc sau là 120/65/162,5 triệu; tổng 347,5 triệu. |
| Không có ủy quyền đa khoản vay | Khách hàng có ba khoản vay nhưng chỉ ủy quyền thu khoản A. | Không tự phân bổ sang B/C; yêu cầu xác nhận hoặc áp dụng điều khoản đã có. |
| Khách hàng không chỉ định đích | Nguồn tiền ghi nội dung chung “trả nợ”. | Áp dụng quy tắc tự động đã được chấp thuận; nếu không rõ thì chờ xác minh. |
| Nguồn từ bên thứ ba | Tài khoản người bảo lãnh chuyển tiền trả ba khoản vay. | Xác minh quyền trả thay và phạm vi; không tự trích/ghi nhận vượt căn cứ. |
| Tài khoản chung | Cần hai chữ ký theo điều khoản tài khoản nhưng chỉ có một người yêu cầu. | Không thực hiện trích tiền cho đến khi đủ quyền. |
| Khác pháp nhân | Một công ty chuyển tiền trả nợ cho hai công ty liên quan. | Cần căn cứ thanh toán thay/ủy quyền cho từng nghĩa vụ; không dựa riêng vào quan hệ nhóm. |
| Nguồn tiền chưa quyết toán | Khách hàng gửi thông báo chuyển tiền nhưng ngân hàng chưa nhận. | Không phân bổ và không giảm dư nợ trước khi có tiền theo quy tắc. |
| Tiền dư | Nguồn 110 triệu, tổng nghĩa vụ đến hạn 102,5 triệu. | Phân bổ 102,5 triệu theo quy tắc; 7,5 triệu còn lại chờ chỉ thị/hoàn/trả trước hợp lệ. |
| Nhiều đồng tiền | Nguồn VND, một khoản vay bằng ngoại tệ. | Lưu tỷ giá, thời điểm, phí, số tiền nguyên tệ và quy tắc làm tròn. |
| Hạn mức quay vòng | Khoản A thuộc hạn mức quay vòng, thu 30 triệu gốc. | Chỉ khôi phục hạn mức nếu hợp đồng cho phép và tiền đã ghi nhận. |
| Hạn mức không quay vòng | Khoản B thu 25 triệu gốc. | Dư nợ giảm; không tự khôi phục quyền rút vốn. |
| Retry cùng nguồn | SRC-100 100 triệu đã phân bổ nhưng phản hồi mất; SRC-100 gửi lại. | Không ghi nợ hoặc phân bổ lần hai; trả trạng thái nguồn gốc. |
| Hai nguồn độc lập | SRC-101 và SRC-102 mỗi nguồn 50 triệu, hai chỉ thị riêng. | Có thể phân bổ tổng 100 triệu; mỗi nguồn có bộ dòng con riêng. |
| Cùng mã đổi nội dung | SRC-100 gửi lại với số tiền hoặc danh sách khoản vay khác. | Báo xung đột; không ghi đè nguồn gốc. |
| Phân bổ vượt nguồn | Dòng con cộng 101 triệu trong khi nguồn chỉ 100 triệu. | Chặn/đưa đối soát; không để tổng phân bổ vượt tiền nhận. |
| Thu trùng một kỳ | Hai dòng phân bổ cùng thanh toán một kỳ nhưng không có hai nguồn tiền. | Phát hiện trùng; chỉ một lần giảm nghĩa vụ. |
| Hai nguồn cùng lúc | Hai khoản tiền độc lập cùng trả khoản vay A. | Tính lại nghĩa vụ sau nguồn đầu; nguồn sau chỉ trả phần còn lại hoặc trả trước theo chỉ thị. |
| Một phần dòng phân bổ lỗi | Nguồn đã nhận, B và A thành công, C chưa cập nhật. | Giữ nguồn và các dòng thành công; tiếp tục/tra soát C; không chạy lại toàn bộ. |
| Nguồn bị hoàn | SRC-100 bị trả lại toàn bộ sau ghi nhận. | Đối chiếu hoàn tiền và đảo các dòng con theo căn cứ; khôi phục dư nợ/trạng thái tương ứng. |
| Hoàn một phần | Chỉ 10 triệu trong nguồn được hoàn. | Đảo đúng phần bị ảnh hưởng; không đảo toàn bộ các khoản vay nếu không có căn cứ. |
| Phí/lãi tách khỏi gốc | Thu 100 triệu gồm 92,5 triệu gốc, 6,5 triệu lãi, 1 triệu phí. | Sổ gốc chỉ giảm 92,5 triệu; lãi/phí ghi nhận riêng. |
| Đối soát nguồn và phân bổ | SRC-100 ghi nợ 100 triệu. | Tổng dòng phân bổ 100 triệu; số chưa phân bổ/hoàn bằng 0 trong ví dụ. |
| Tải cao nhiều nguồn | Nhiều nguồn trả cùng nhóm khoản vay trong ngày đến hạn. | Không phân bổ trùng, không vượt nghĩa vụ/hạn mức; p95/p99 trong ngưỡng. |
| Giao dịch chưa rõ kết quả | Tài khoản nguồn đã ghi nợ nhưng một khoản vay chưa cập nhật. | Giữ trạng thái tra soát, không thu lại; đối chiếu mã nguồn và dòng phân bổ. |
| Đối soát cuối ngày | Có nguồn tiền, nhiều khoản vay, một khoản trả thiếu và một retry. | Khớp nguồn, dòng phân bổ, bút toán, dư nợ, lãi/phí và trạng thái kỳ; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng xác minh được quyền sử dụng nguồn tiền cho từng khoản vay; áp dụng đúng thứ tự phân bổ giữa các khoản và trong từng khoản; tổng dòng phân bổ không vượt tiền thực nhận; gốc, lãi và phí được ghi nhận riêng; dư nợ và trạng thái từng kỳ phản ánh đúng phần đã trả và còn thiếu; retry không tạo lần thu thứ hai; hai nguồn độc lập được xử lý riêng; và mọi khoản lệch một phía đều được tra soát đến kết quả cuối cùng.
