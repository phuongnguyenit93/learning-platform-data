# Tra cứu số tiền phải trả trước khi thu tiền

Trong nghiệp vụ thu hộ, ngân hàng cần biết chính xác khách hàng phải trả bao nhiêu trước khi ghi nợ tài khoản hoặc nhận tiền mặt. Số tiền phải trả có thể đến từ kỳ trả nợ khoản vay, dư nợ thẻ, hóa đơn dịch vụ, phí định kỳ hoặc nghĩa vụ thanh toán theo hợp đồng. Số tiền này có thể thay đổi theo ngày tính lãi, khoản đã thanh toán, phí phát sinh, miễn giảm hoặc điều chỉnh từ đơn vị thụ hưởng.

Tra cứu số tiền phải trả là bước lấy thông tin nghĩa vụ tại một thời điểm. Kết quả tra cứu không đồng nghĩa ngân hàng đã thu tiền, không tự làm giảm số dư khách hàng và không tự tất toán nghĩa vụ. Chỉ sau khi khách hàng hoặc bên có thẩm quyền xác nhận thanh toán, ngân hàng mới kiểm tra lại điều kiện ghi nợ, thu tiền, phân bổ vào đúng nghĩa vụ và đối soát với bên thụ hưởng.

Trọng tâm của bài là phân biệt **số tiền đến hạn**, **tổng dư nợ**, **số tiền tối thiểu**, **số tiền tất toán**, **số tiền đã tra cứu** và **số tiền thực thu**. Nếu nhầm các khái niệm này, ngân hàng có thể thu thiếu, thu thừa, cấn trừ sai khoản vay hoặc ghi nhận khách hàng đã hoàn thành nghĩa vụ trong khi vẫn còn tiền phải trả.

## 1. Tra cứu số tiền phải trả dùng trong những nghiệp vụ nào?

Tra cứu số tiền phải trả thường xuất hiện trước bước thu tiền trong các nghiệp vụ:

| Nghiệp vụ | Đối tượng tra cứu | Nội dung cần xác định |
|---|---|---|
| Thu nợ khoản vay | Hợp đồng/khoản vay và kỳ trả nợ | Gốc đến hạn, lãi đến ngày thu, lãi quá hạn, phí phạt và khoản đã thanh toán. |
| Thu dư nợ thẻ | Tài khoản thẻ và kỳ sao kê | Tổng dư nợ sao kê, số tiền tối thiểu, dư nợ hiện tại, phí/lãi phát sinh và hạn thanh toán. |
| Thu hóa đơn dịch vụ | Mã khách hàng/mã hóa đơn | Số tiền hóa đơn, kỳ dịch vụ, phụ phí, khoản đã trả và hạn thanh toán. |
| Thu phí định kỳ | Hợp đồng/gói dịch vụ | Phí kỳ hiện tại, thuế nếu có, miễn giảm và khoản còn thiếu. |
| Thu hộ khoản phải thu của đối tác | Mã khách hàng/mã nghĩa vụ do đối tác cấp | Số tiền đối tác yêu cầu thu, thời hạn, trạng thái và tài khoản nhận tiền. |
| Thu khoản tất toán | Hợp đồng vay/tiền gửi hoặc nghĩa vụ cần đóng | Số tiền tất toán tại ngày dự kiến, gồm gốc, lãi, phí và khoản điều chỉnh. |

Một mã khách hàng có thể có nhiều hợp đồng hoặc nhiều hóa đơn. Tra cứu phải xác định đúng nghĩa vụ cần thu, không mặc định khách hàng chỉ có một khoản phải trả.

## 2. Phân biệt các loại số tiền

Các con số sau có thể cùng xuất hiện trên màn hình nhưng không thể thay thế nhau:

| Khái niệm | Ý nghĩa | Có phải số tiền được thu ngay không? |
|---|---|---|
| Số tiền đến hạn (amount due) | Nghĩa vụ phải thanh toán trong kỳ hoặc tại mốc được tra cứu. | Thường là số tiền cần thu cho nghĩa vụ/kỳ được chọn, theo điều khoản. |
| Tổng dư nợ (total outstanding) | Tổng nghĩa vụ còn lại, có thể gồm gốc chưa đến hạn và các khoản đã đến hạn. | Không mặc nhiên; không được thu toàn bộ nếu khách hàng chỉ chọn trả kỳ hiện tại. |
| Số tiền tối thiểu (minimum due) | Mức tối thiểu cần trả để đáp ứng điều kiện của sản phẩm, thường gặp ở thẻ tín dụng. | Có thể được chọn nếu sản phẩm cho phép; phần còn lại tiếp tục là dư nợ. |
| Số tiền quá hạn (overdue amount) | Phần nghĩa vụ đã đến hạn nhưng chưa được thanh toán. | Có thể được cộng vào số tiền phải trả theo quy tắc, nhưng cần hiển thị riêng. |
| Số tiền tất toán (payoff/settlement amount) | Số tiền cần để đóng toàn bộ khoản vay/nghĩa vụ tại một ngày cụ thể. | Chỉ thu khi khách hàng yêu cầu tất toán và được xác nhận điều kiện. |
| Số tiền đã tra cứu (quoted amount) | Kết quả tại một thời điểm, theo dữ liệu và quy tắc đã dùng. | Chỉ là báo giá/thông tin; phải còn hiệu lực và được xác nhận trước khi thu. |
| Số tiền thực thu (collected amount) | Số tiền ngân hàng đã thu và ghi nhận thành công. | Là số tiền thực tế được phân bổ theo bút toán. |

Ví dụ, khoản vay có tổng dư nợ gốc 80.000.000 VND nhưng kỳ hiện tại chỉ đến hạn 4.000.000 VND gốc và 320.000 VND lãi. Nếu khách hàng chọn trả kỳ hiện tại, ngân hàng không được tự thu toàn bộ 80.000.000 VND.

Với thẻ tín dụng, tổng dư nợ hiện tại, tổng dư nợ sao kê và số tiền tối thiểu có thể khác nhau. Màn hình phải ghi rõ khách hàng đang chọn loại số tiền nào và hậu quả đối với phần dư nợ chưa trả.

## 3. Nguồn dữ liệu và hồ sơ dùng để tra cứu

Số tiền phải trả phải được lấy từ nguồn có thẩm quyền quản lý nghĩa vụ. Với khoản vay, nguồn thường là hồ sơ hợp đồng và sổ theo dõi khoản vay; với hóa đơn, nguồn có thể là hệ thống của đơn vị cung cấp dịch vụ hoặc bên thụ hưởng.

Hồ sơ tra cứu cần có:

- Mã khách hàng/CIF và thông tin xác minh người yêu cầu.
- Mã hợp đồng, mã khoản vay, mã tài khoản thẻ, mã hóa đơn hoặc mã nghĩa vụ.
- Người có nghĩa vụ thanh toán và người có quyền yêu cầu thu.
- Kỳ thanh toán, ngày đến hạn và ngày dự kiến thu.
- Đồng tiền, gốc, lãi, phí, phạt, thuế và các khoản điều chỉnh.
- Các khoản đã thanh toán, đã phân bổ, đang chờ phân bổ hoặc đang tranh chấp.
- Miễn giảm, cơ cấu nợ, gia hạn, khoanh nợ hoặc thỏa thuận đặc biệt còn hiệu lực.
- Thời điểm dữ liệu được chốt và phiên bản quy tắc tính số tiền.
- Mã tham chiếu kết quả tra cứu và thời hạn hiệu lực nếu có.

Không dùng dữ liệu hiển thị cũ trên màn hình hoặc một bản sao kê trước đó làm nguồn duy nhất nếu nghĩa vụ có thể thay đổi sau khi phát hành. Nếu đối tác là bên cung cấp số tiền, ngân hàng cần lưu phản hồi gốc, mã đối tác, thời điểm nhận và trạng thái xác thực.

## 4. Cấu phần số tiền phải trả của một kỳ vay

Trong một khoản vay trả góp, số tiền phải trả tại ngày thu có thể gồm:

\[
\text{Số tiền phải trả} =
\text{Gốc đến hạn}
+ \text{Lãi trong hạn}
+ \text{Lãi quá hạn}
+ \text{Phí/phạt đến hạn}
+ \text{Thuế hợp lệ}
- \text{Khoản đã thanh toán/được miễn giảm}
\]

Đây là cách phân rã khái quát. Hợp đồng và quy tắc sản phẩm quyết định thành phần nào được thu, cách tính và thứ tự phân bổ.

Ví dụ khoản vay của Nguyễn An có kỳ đến hạn ngày 15/12/2026:

| Cấu phần | Số tiền |
|---|---:|
| Gốc đến hạn kỳ 12 | 4.000.000 VND |
| Lãi trong hạn đến ngày 15/12 | 320.000 VND |
| Lãi quá hạn | 0 VND |
| Phí thu nợ | 10.000 VND |
| Khoản đã thanh toán được phân bổ cho kỳ này | 0 VND |
| Miễn giảm/phần điều chỉnh | 0 VND |
| **Tổng phải trả** | **4.330.000 VND** |

Số tiền 4.330.000 VND là số phải trả cho kỳ 12 trong ví dụ, không phải tổng dư nợ còn lại của hợp đồng. Nếu khách hàng muốn tất toán toàn bộ khoản vay, ngân hàng phải tra cứu loại số tiền tất toán tại ngày dự kiến, gồm cả gốc chưa đến hạn và các khoản liên quan theo hợp đồng.

### Lãi tính đến ngày thu

Nếu lãi được tính theo ngày, số tiền lãi có thể tăng giữa ngày tra cứu và ngày thu. Một cách tính minh họa:

\[
\text{Lãi} = \text{Dư nợ tính lãi} \times \text{Lãi suất năm} \times \frac{\text{Số ngày}}{\text{Cơ sở ngày}}
\]

Ví dụ dư nợ tính lãi 40.000.000 VND, lãi suất 9%/năm, một ngày lãi theo cơ sở 365 ngày:

\[
40.000.000 \times 9\% \div 365 \approx 9.863\text{ VND/ngày}
\]

Nếu khoản vay tiếp tục tính lãi đến ngày ghi nhận thu tiền, kết quả tra cứu lúc 09:00 có thể khác kết quả lúc 16:00 hoặc ngày làm việc tiếp theo. Ngân hàng phải nêu rõ ngày chốt lãi và thời hạn hiệu lực của số tiền được báo.

## 5. Tra cứu theo kỳ, theo toàn bộ quá hạn hay tất toán

Một yêu cầu tra cứu phải chỉ rõ phạm vi:

| Phạm vi | Cách hiểu | Ví dụ phản hồi |
|---|---|---|
| Một kỳ cụ thể | Chỉ nghĩa vụ của kỳ được chọn. | Kỳ 12 phải trả 4.330.000 VND. |
| Toàn bộ khoản quá hạn | Tất cả kỳ đã đến hạn nhưng chưa thanh toán, gồm khoản thiếu và phí/lãi liên quan. | Tổng quá hạn 8.750.000 VND tại ngày tra cứu. |
| Kỳ hiện tại và khoản quá hạn | Kỳ hiện tại cộng các nghĩa vụ cũ còn thiếu. | Tổng phải thu 9.100.000 VND. |
| Số tiền tối thiểu | Mức tối thiểu theo quy tắc sản phẩm. | Tối thiểu 1.200.000 VND; phần còn lại tiếp tục dư nợ. |
| Tất toán toàn bộ | Nghĩa vụ cần thanh toán để đóng hợp đồng tại ngày cụ thể. | Số tiền tất toán đến hết ngày 15/12 là 82.450.000 VND. |

Không tự cộng tất cả các phạm vi vào một con số. Nếu khách hàng yêu cầu “trả kỳ này”, ngân hàng không được trả lời bằng tổng dư nợ hoặc số tiền tất toán mà không giải thích.

## 6. Mã tra cứu, thời điểm hiệu lực và thời hạn báo giá

Kết quả tra cứu nên có mã tham chiếu riêng để gắn với lần thanh toán sau đó. Một phản hồi tra cứu tối thiểu gồm:

| Trường | Ý nghĩa |
|---|---|
| Mã kết quả tra cứu | Định danh duy nhất cho lần tra cứu. |
| Mã hợp đồng/khoản phải thu | Xác định nghĩa vụ được hỏi. |
| Người phải trả | Chủ thể có nghĩa vụ theo hợp đồng. |
| Phạm vi | Kỳ hiện tại, khoản quá hạn, số tiền tối thiểu hay tất toán. |
| Ngày tính số tiền | Mốc dùng để tính lãi, phí và nghĩa vụ. |
| Chi tiết cấu phần | Gốc, lãi, phí, phạt, thuế, miễn giảm và khoản đã thanh toán. |
| Tổng phải trả | Số tiền khách hàng cần thanh toán theo phạm vi đã chọn. |
| Đồng tiền | Đơn vị tiền tệ của nghĩa vụ. |
| Hạn hiệu lực | Thời điểm hết hiệu lực nếu số tiền có thể thay đổi. |
| Trạng thái nghĩa vụ | Đang đến hạn, quá hạn, đã trả, đang tranh chấp, tất toán hoặc không còn phải trả. |

Kết quả tra cứu không được dùng vô thời hạn. Nếu lãi tính theo ngày hoặc đối tác có thể cập nhật hóa đơn, ngân hàng cần quy định khoảng hiệu lực phù hợp. Khi hết hạn, khách hàng phải được tra cứu lại trước khi xác nhận thu.

Mã tra cứu không phải mã thanh toán. Khi khách hàng xác nhận thanh toán, ngân hàng tạo mã yêu cầu thu tiền riêng và liên kết với mã tra cứu. Một mã tra cứu có thể được dùng để hiển thị lại thông tin; việc thu tiền phải có định danh riêng để kiểm soát retry và giao dịch độc lập.

## 7. Quy trình tra cứu trước khi thu tiền

Quy trình nghiệp vụ cơ bản:

1. **Xác định người yêu cầu:** kiểm tra khách hàng, chủ thể có nghĩa vụ và quyền truy cập thông tin khoản phải trả.
2. **Nhận diện nghĩa vụ:** tra cứu bằng mã hợp đồng, mã khoản vay, mã hóa đơn hoặc mã khách hàng cùng dữ liệu định danh cần thiết.
3. **Xác định phạm vi:** hỏi khách hàng muốn trả kỳ nào, toàn bộ quá hạn, số tiền tối thiểu hay tất toán.
4. **Lấy dữ liệu có thẩm quyền:** đọc số dư nghĩa vụ, lịch trả nợ, lãi/phí, các khoản thanh toán và miễn giảm đã có hiệu lực.
5. **Tính số tiền tại mốc xác định:** dùng ngày tính lãi, quy tắc làm tròn, đồng tiền và biểu phí đúng.
6. **Kiểm tra trạng thái nghĩa vụ:** không báo số tiền thu nếu khoản đã tất toán, đang tranh chấp hoặc bị chặn theo quy tắc.
7. **Trả kết quả có tham chiếu:** hiển thị chi tiết và tổng số tiền, ngày tính, hạn hiệu lực và phạm vi.
8. **Khách hàng xác nhận:** chỉ khi khách hàng đồng ý mới tạo yêu cầu thu tiền.
9. **Kiểm tra lại trước khi ghi nợ:** xác minh báo giá còn hiệu lực, số tiền không thay đổi, tài khoản nguồn đủ điều kiện và khách hàng có quyền thanh toán.
10. **Thu và phân bổ:** ghi nợ tài khoản nguồn/nhận tiền, phân bổ vào gốc, lãi, phí đúng thứ tự và cập nhật nghĩa vụ.
11. **Trả kết quả:** cung cấp biên nhận, số tiền đã thu, số dư nghĩa vụ còn lại và trạng thái thanh toán.
12. **Đối soát:** khớp giao dịch thu với sổ khoản vay/đối tác và tài khoản tiền đã nhận.

Tra cứu phải là bước chỉ đọc về mặt tài chính. Không được ghi nợ, thu phí hoặc giảm nghĩa vụ chỉ vì khách hàng mở màn hình tra cứu, nhập mã hóa đơn hoặc xem số tiền phải trả.

## 8. Tình huống thực hành: tra cứu và thu kỳ trả nợ

Nguyễn An có khoản vay tại Ngân hàng A, mã hợp đồng LN-2024-0081. An muốn trả kỳ 12 từ tài khoản thanh toán ACC-10025. Dữ liệu tại 09:00 ngày 15/12/2026:

| Dữ kiện | Giá trị giả định |
|---|---|
| Chủ khoản vay | Nguyễn An, CIF CIF-10025 |
| Mã hợp đồng | LN-2024-0081 |
| Kỳ đến hạn | Kỳ 12 |
| Ngày đến hạn | 15/12/2026 |
| Gốc đến hạn | 4.000.000 VND |
| Lãi trong hạn | 320.000 VND |
| Lãi quá hạn | 0 VND |
| Phí thu nợ | 10.000 VND |
| Miễn giảm/đã thanh toán | 0 VND |
| Tổng số tiền tra cứu | 4.330.000 VND |
| Tài khoản nguồn dự kiến | ACC-10025, VND |
| Số dư sổ cái trước thu | 20.000.000 VND |
| Số dư khả dụng trước thu | 20.000.000 VND |
| Mã tra cứu | QRY-LN-20261215-0900 |
| Hạn hiệu lực báo giá | 09:15 ngày 15/12/2026 |
| Mã yêu cầu thu tiền sau xác nhận | COL-20261215-001 |

An là chủ tài khoản nguồn và người vay. Hợp đồng cho phép thu kỳ đến hạn từ tài khoản thanh toán này. Không có phong tỏa, khoản giữ khác hoặc yêu cầu dừng thu.

### Kết quả tra cứu trả cho khách hàng

| Thành phần | Số tiền |
|---|---:|
| Gốc kỳ 12 | 4.000.000 VND |
| Lãi trong hạn | 320.000 VND |
| Lãi quá hạn | 0 VND |
| Phí thu nợ | 10.000 VND |
| Đã thanh toán/miễn giảm | 0 VND |
| **Tổng phải trả kỳ 12** | **4.330.000 VND** |

Kết quả phải nêu rõ đây là số tiền của kỳ 12 tính đến 09:00 ngày 15/12/2026, có hiệu lực đến 09:15 theo giả định. Nó không phải tổng dư nợ khoản vay và không phải số tiền tất toán toàn bộ.

## 9. Kiểm tra tài khoản và quyền trước khi thu

Sau khi An xác nhận trả 4.330.000 VND, ngân hàng kiểm tra lại:

- Người xác nhận có quyền sử dụng tài khoản ACC-10025.
- Tài khoản nguồn còn hoạt động và được phép ghi nợ.
- Số dư khả dụng đủ 4.330.000 VND.
- Không có phong tỏa hoặc khoản giữ mới làm số dư khả dụng giảm dưới số tiền thu.
- Mã hợp đồng và kỳ 12 vẫn còn nghĩa vụ phải trả.
- Mã tra cứu chưa hết hạn và chưa được sử dụng để thu thành công.
- Không có khoản thanh toán khác vừa được ghi nhận cho kỳ 12.
- Hạn mức thu/ghi nợ và quy tắc xác thực giao dịch đáp ứng điều kiện.

Quyền xem số tiền phải trả khác với quyền ghi nợ tài khoản. Người thân có thể cung cấp mã hợp đồng để hỏi số tiền trong phạm vi thông tin được phép, nhưng không mặc nhiên được phép trích tiền từ tài khoản của An. Nếu người trả là bên thứ ba, ngân hàng phải kiểm tra quy tắc chấp nhận thanh toán của sản phẩm, xác định người trả và nguồn tiền theo yêu cầu áp dụng.

Nếu tài khoản bị phong tỏa, bị hạn chế ghi nợ hoặc số dư khả dụng không đủ, ngân hàng không được coi khoản vay đã được trả. Có thể giữ yêu cầu ở trạng thái chưa thu hoặc từ chối, đồng thời hiển thị số tiền nghĩa vụ còn phải thanh toán.

## 10. Thu tiền và phân bổ vào nghĩa vụ

Khi điều kiện đạt và An xác nhận, ngân hàng ghi nợ 4.330.000 VND từ tài khoản thanh toán. Theo giả định phí 10.000 VND là phí thu nợ thuộc ngân hàng:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Thu tiền từ tài khoản An | Tiền gửi thanh toán của khách hàng: 4.330.000 | — |
| Thu gốc kỳ 12 | — | Khoản cho vay phải thu – gốc: 4.000.000 |
| Thu lãi kỳ 12 | — | Lãi phải thu: 320.000 |
| Thu phí dịch vụ | — | Thu nhập phí: 10.000 |
| **Tổng** | **4.330.000** | **4.330.000** |

Tài khoản nguồn thay đổi:

| Chỉ tiêu | Trước thu | Biến động | Sau thu |
|---|---:|---:|---:|
| Số dư sổ cái | 20.000.000 VND | -4.330.000 VND | 15.670.000 VND |
| Số dư khả dụng | 20.000.000 VND | -4.330.000 VND | 15.670.000 VND |

Khoản vay thay đổi:

| Chỉ tiêu | Trước thu | Biến động | Sau thu |
|---|---:|---:|---:|
| Gốc đến hạn kỳ 12 | 4.000.000 VND | -4.000.000 VND | 0 VND |
| Lãi phải thu kỳ 12 | 320.000 VND | -320.000 VND | 0 VND |
| Phí thu nợ | 10.000 VND | -10.000 VND | 0 VND |
| Trạng thái kỳ 12 | Chưa thanh toán | Đã thu đủ | Đã thanh toán |

Nếu phí là khoản thu hộ cho đối tác hoặc bên cho vay khác, phần Có 10.000 VND phải vào khoản phải trả đối tác thay vì thu nhập phí của ngân hàng. Nếu lãi đã được ghi nhận trước đó vào tài khoản lãi phải thu, bút toán thu lãi sẽ tất toán khoản phải thu đó; không ghi nhận doanh thu lãi lần thứ hai.

### Phân bổ tiền thu khi có nhiều cấu phần

Thứ tự phân bổ phải lấy từ hợp đồng và quy tắc sản phẩm. Ví dụ, một sản phẩm có thể ưu tiên phí hợp lệ, lãi quá hạn, lãi trong hạn rồi gốc; sản phẩm khác có thể quy định thứ tự khác. Không áp dụng một thứ tự chung cho mọi khoản vay.

Hồ sơ thu tiền phải lưu:

- Số tiền khách hàng xác nhận.
- Số tiền thực ghi nợ.
- Cấu phần được phân bổ vào gốc, lãi, phí và phạt.
- Thứ tự phân bổ và phiên bản quy tắc.
- Kỳ/hợp đồng được tất toán hoặc còn thiếu.
- Mã giao dịch thu và mã tra cứu liên quan.

## 11. Khi số tiền thay đổi giữa lúc tra cứu và lúc thu

Số tiền có thể thay đổi vì lãi tiếp tục phát sinh, phí mới đến hạn, khoản thanh toán khác vừa được phân bổ, miễn giảm được duyệt hoặc đối tác cập nhật hóa đơn.

Giả sử An tra cứu lúc 09:00 được báo 4.330.000 VND, nhưng xác nhận thanh toán lúc 09:20, sau thời hạn hiệu lực 09:15. Hệ thống không được tự động ghi nợ theo báo giá đã hết hạn nếu số tiền có thể thay đổi. Cần tra cứu lại.

Nếu kết quả mới là:

| Thành phần | Lúc 09:00 | Lúc 09:20 |
|---|---:|---:|
| Gốc đến hạn | 4.000.000 VND | 4.000.000 VND |
| Lãi | 320.000 VND | 325.000 VND |
| Phí thu nợ | 10.000 VND | 10.000 VND |
| Tổng phải trả | 4.330.000 VND | 4.335.000 VND |

Ngân hàng phải hiển thị lại 4.335.000 VND và yêu cầu An xác nhận số tiền mới. Không âm thầm thu thêm 5.000 VND so với số khách hàng đã chấp thuận.

Nếu báo giá còn hiệu lực và điều khoản khóa số tiền trong khoảng đó, ngân hàng phải tôn trọng số tiền đã báo theo điều kiện. Nếu có khoản thanh toán khác vừa được ghi nhận làm nghĩa vụ giảm, phải kiểm tra trạng thái thanh toán trước khi thu; không thu theo báo giá cũ dẫn đến thu trùng.

## 12. Thanh toán một phần, trả thừa và nhiều nghĩa vụ

### Thanh toán một phần

Nếu khách hàng chỉ có 3.000.000 VND nhưng số tiền phải trả là 4.330.000 VND, ngân hàng cần kiểm tra sản phẩm có cho phép thu một phần hay không.

- Nếu không cho phép, từ chối thu và giữ nguyên nghĩa vụ 4.330.000 VND.
- Nếu cho phép, phải xác định thứ tự phân bổ và số dư còn thiếu sau khi thu.
- Nếu khoản thu một phần không đáp ứng điều kiện tối thiểu của sản phẩm, phải thông báo rõ và không ghi nhận kỳ đã hoàn thành.

Ví dụ sản phẩm cho phép thu một phần và quy tắc phân bổ là phí trước, lãi trước rồi gốc:

| Khoản phân bổ | Số tiền |
|---|---:|
| Phí | 10.000 VND |
| Lãi | 320.000 VND |
| Gốc | 2.670.000 VND |
| **Tổng thu một phần** | **3.000.000 VND** |
| Gốc còn thiếu | 1.330.000 VND |

Theo ví dụ này, kỳ 12 vẫn còn thiếu 1.330.000 VND gốc. Hệ thống không được đánh dấu kỳ đã thanh toán đủ.

### Trả thừa

Nếu khách hàng xác nhận trả 5.000.000 VND trong khi số tiền kỳ đến hạn là 4.330.000 VND, ngân hàng phải hỏi khách hàng muốn:

- Chỉ trả đúng nghĩa vụ kỳ hiện tại;
- Dùng phần thừa để trả trước gốc nếu hợp đồng cho phép;
- Cấn trừ vào kỳ tiếp theo nếu sản phẩm và hợp đồng cho phép; hoặc
- Hoàn phần thừa theo quy trình.

Không tự động giữ 670.000 VND như tiền gửi không kỳ hạn, tự cấn trừ sang khoản vay khác hoặc ghi giảm gốc trước hạn nếu chưa có căn cứ/chỉ thị.

### Nhiều nghĩa vụ cùng một khách hàng

Nếu An có hai khoản vay hoặc nhiều hóa đơn, kết quả tra cứu phải gắn từng khoản với mã hợp đồng/kỳ. Khách hàng có thể trả một hoặc nhiều nghĩa vụ trong một phiên, nhưng mỗi nghĩa vụ phải có số tiền, mã tham chiếu, kết quả phân bổ và trạng thái riêng. Không lấy tổng tiền của nhiều hợp đồng rồi ghi có toàn bộ vào một khoản vay.

## 13. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Không tìm thấy mã hợp đồng/hóa đơn | Kiểm tra định dạng và định danh; không tự chọn nghĩa vụ gần giống. |
| Nghĩa vụ đã thanh toán đủ | Trả số tiền còn phải trả bằng 0 hoặc trạng thái đã thanh toán; không tạo yêu cầu thu mới. |
| Hợp đồng đã tất toán/đóng | Không tiếp tục thu kỳ cũ; kiểm tra khoản điều chỉnh hoặc phí còn tồn tại theo hợp đồng. |
| Khoản vay đang cơ cấu/gia hạn | Dùng lịch trả nợ và điều khoản mới đã có hiệu lực; không lấy lịch cũ. |
| Miễn giảm lãi/phí đã được phê duyệt | Trừ đúng khoản miễn giảm có hiệu lực; lưu quyết định và ngày áp dụng. |
| Miễn giảm đang chờ phê duyệt | Không tự trừ trước khi có hiệu lực; thông báo trạng thái nếu ảnh hưởng số tiền. |
| Khách hàng đã trả nhưng thanh toán chưa phân bổ | Tra cứu giao dịch thu đang chờ; không thu lần nữa theo số tiền cũ. |
| Số tiền thay đổi sau khi báo giá hết hạn | Tra cứu lại và yêu cầu xác nhận số tiền mới. |
| Số tiền giảm sau báo giá do có khoản thanh toán khác | Cập nhật số tiền còn phải trả; không thu cả khoản đã được thanh toán. |
| Tài khoản nguồn không đủ số dư | Từ chối hoặc thu một phần nếu sản phẩm cho phép; không đánh dấu nghĩa vụ đã trả đủ. |
| Tài khoản nguồn bị phong tỏa/hạn chế | Không ghi nợ trái phạm vi hạn chế; chuyển xử lý theo căn cứ. |
| Người trả không phải người vay/chủ hóa đơn | Xác minh quy tắc chấp nhận thanh toán bên thứ ba và quyền sử dụng tài khoản nguồn. |
| Sai đồng tiền | Không tự quy đổi; kiểm tra tuyến, sản phẩm, tỷ giá và chấp thuận của khách hàng. |
| Đối tác không phản hồi tra cứu | Trả trạng thái chưa xác định; không tự tính số tiền thay đối tác nếu không có quy tắc dự phòng. |
| Tra cứu trả về nhiều hợp đồng/hóa đơn | Hiển thị danh sách có định danh rõ; yêu cầu khách hàng chọn nghĩa vụ cần trả. |
| Thu tiền thành công nhưng phản hồi bị timeout | Tra cứu mã yêu cầu thu và bút toán; không ghi nợ lại. |

## 14. Phân biệt gửi lại yêu cầu tra cứu với hai khoản thu hợp lệ

Khách hàng có thể gửi lại yêu cầu tra cứu vì ứng dụng chưa nhận được phản hồi. Nếu cùng mã tra cứu và cùng nghĩa vụ, ngân hàng trả lại kết quả của lần tra cứu đó hoặc tạo kết quả mới theo quy tắc hiệu lực; việc tra cứu lại không được tạo bút toán ghi nợ hay thu phí ngoài điều khoản.

Sau khi khách hàng xác nhận thanh toán, một yêu cầu thu tiền có mã riêng được tạo. Nếu kênh timeout sau khi ngân hàng đã ghi nợ và phân bổ thành công, lần gửi lại cùng mã yêu cầu thu phải trả kết quả gốc; không thu thêm lần nữa.

Hai khoản thu độc lập có thể cùng khách hàng và cùng số tiền, ví dụ An trả kỳ 12 của hợp đồng LN-2024-0081 và kỳ đến hạn của hợp đồng LN-2025-0032. Mỗi nghĩa vụ có mã hợp đồng/kỳ, mã tra cứu, mã thu và bút toán phân bổ riêng. Không gộp thành retry chỉ vì cùng tài khoản nguồn và số tiền gần nhau.

| Tiêu chí | Gửi lại cùng yêu cầu thu | Hai khoản thu độc lập |
|---|---|---|
| Mã yêu cầu thu | Cùng mã gốc | Hai mã riêng |
| Nghĩa vụ | Cùng hợp đồng/kỳ | Hai hợp đồng/kỳ hoặc hai hóa đơn khác nhau |
| Ghi nợ tài khoản | Tối đa một lần cho cùng yêu cầu | Mỗi khoản có thể ghi nợ riêng khi được xác nhận |
| Phân bổ | Một lần vào đúng nghĩa vụ gốc | Phân bổ riêng cho từng nghĩa vụ |
| Kết quả | Trả trạng thái giao dịch gốc | Có hai biên nhận và hai trạng thái riêng |

Nếu có hai khoản thu cùng mã nghĩa vụ nhưng hai mã yêu cầu khác nhau, ngân hàng phải kiểm tra khoản đã thanh toán hoặc đang chờ trước khi ghi nợ lần hai. Mã khác nhau không đủ để chứng minh nghĩa vụ là độc lập.

## 15. Tải cao, độ trễ và tính đúng của số tiền

Vào ngày đến hạn, nhiều khách hàng có thể tra cứu và thanh toán cùng lúc. Ngân hàng cần quy định mục tiêu độ trễ cho tra cứu, trả chi tiết cấu phần, xác nhận số tiền, ghi nợ, phân bổ và trả biên nhận. Theo dõi p95/p99 riêng cho tra cứu và thu tiền giúp nhận biết chậm ở nguồn dữ liệu nghĩa vụ khác với chậm ở khâu hạch toán.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi kết quả tra cứu gắn với đúng hợp đồng/kỳ/hóa đơn, đồng tiền, ngày tính và thời điểm tạo.
- Tổng phải trả khớp với các cấu phần gốc, lãi, phí, phạt, thuế và khoản đã thanh toán/miễn giảm.
- Kết quả hết hạn phải được tra cứu lại nếu số tiền có thể thay đổi; khách hàng phải xác nhận mức mới.
- Tra cứu không làm giảm số dư, không tăng doanh thu và không giảm nghĩa vụ.
- Chỉ thu khi có quyền ghi nợ/ủy quyền, tài khoản hợp lệ, đủ số dư khả dụng và nghĩa vụ còn phải trả.
- Việc thu tiền và phân bổ vào nghĩa vụ phải liên kết bằng mã giao dịch; không ghi nợ thành công nhưng bỏ quên phân bổ.
- Một mã yêu cầu thu chỉ được ghi nợ và phân bổ một lần; retry trả lại kết quả gốc.
- Hai nghĩa vụ độc lập được xử lý riêng, dù cùng khách hàng và số tiền.
- Thanh toán một phần phải cập nhật chính xác số còn thiếu; không đánh dấu hoàn tất khi chưa đủ.
- Trả thừa phải được xử lý theo chỉ thị và hợp đồng; không tự cấn trừ sang nghĩa vụ khác.
- Số dư tài khoản, số dư khoản vay/phải thu, phí và tài khoản trung gian phải khớp sau mỗi giao dịch.

### Đối soát khi kết quả thu tiền chưa rõ

Nếu khách hàng xác nhận trả 4.330.000 VND nhưng kênh timeout, ngân hàng cần tra cứu theo mã COL-20261215-001:

1. Yêu cầu thu đã được tiếp nhận và xác thực chưa?
2. Tài khoản nguồn có bút toán ghi nợ 4.330.000 VND không?
3. Có bút toán phân bổ 4.000.000 VND vào gốc, 320.000 VND vào lãi và 10.000 VND vào phí không?
4. Trạng thái kỳ 12 trong hồ sơ khoản vay là đã thanh toán, thanh toán một phần hay chưa phân bổ?
5. Có giao dịch thu cùng mã đang chờ hoặc đã hoàn tiền không?

Nếu đã ghi nợ và phân bổ đầy đủ, trả lại biên nhận gốc. Nếu đã ghi nợ nhưng chưa phân bổ, đưa vào hàng chờ xử lý và hoàn tất phân bổ theo quy tắc; không ghi nợ lần hai. Nếu chưa ghi nợ, xác nhận trạng thái trước khi cho phép tiếp tục cùng yêu cầu. Nếu ghi nợ nhưng giao dịch bị đảo, đối chiếu bút toán đảo và số dư nghĩa vụ trước khi yêu cầu khách hàng thanh toán lại.

## 16. Đối soát cuối ngày

Cuối ngày, ngân hàng phải đối chiếu kết quả tra cứu và thu tiền:

- Số lượng yêu cầu tra cứu, số lượng có kết quả, số lượng hết hạn và số lượng không tìm thấy nghĩa vụ.
- Tổng số tiền được báo theo từng loại nghĩa vụ và đồng tiền.
- Số tiền khách hàng xác nhận thanh toán so với số tiền thực ghi nợ.
- Tổng tiền gốc, lãi, phí, phạt và thuế đã phân bổ.
- Khoản đã thu nhưng chưa phân bổ và khoản đã phân bổ nhưng chưa nhận đủ tiền.
- Số tiền thanh toán một phần và số dư nghĩa vụ còn thiếu.
- Khoản trả thừa, hoàn tiền, miễn giảm và điều chỉnh.
- Giao dịch thu bị timeout, gửi lại, đang chờ hoặc đã đảo.
- Mã hợp đồng/kỳ/hóa đơn với sổ phụ tài khoản khách hàng, sổ khoản vay và sổ phí.

Với thu hộ cho đối tác, cần đối chiếu tổng tiền đã thu với số tiền phải chuyển/đối soát cho đối tác, phí ngân hàng được giữ lại và các khoản chờ xử lý. Không gộp tiền thu của nhiều đối tác hoặc nhiều đồng tiền vào một tổng không có khả năng truy ngược.

Mỗi khoản đã thu phải được phân loại cuối ngày thành: đã phân bổ đầy đủ, đã phân bổ một phần, chờ phân bổ, đang hoàn, đã hoàn hoặc đã đảo. Tổng số tiền thu không được vừa nằm trong số dư nghĩa vụ đã tất toán vừa nằm trong khoản chờ phân bổ.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Tra cứu kỳ 12 khoản vay LN-2024-0081 | Trả gốc 4.000.000, lãi 320.000, phí 10.000; tổng phải trả 4.330.000 VND tại thời điểm tra cứu. |
| Tổng dư nợ khoản vay lớn hơn số tiền kỳ đến hạn | Hiển thị rõ phạm vi kỳ đến hạn; không nhầm với tổng dư nợ hoặc số tiền tất toán. |
| Khách hàng chỉ yêu cầu số tiền tối thiểu | Trả số tiền tối thiểu và giải thích phần dư nợ còn lại theo quy tắc sản phẩm. |
| Tra cứu được thực hiện nhưng khách hàng không xác nhận thu | Không có bút toán ghi nợ, không giảm số dư và không giảm nghĩa vụ. |
| Báo giá hết hạn trước khi khách hàng xác nhận | Tra cứu lại; hiển thị và yêu cầu xác nhận số tiền mới nếu thay đổi. |
| Tài khoản nguồn có đủ số dư và người trả có quyền | Thu 4.330.000 VND, phân bổ đúng gốc/lãi/phí và cập nhật kỳ 12 đã thanh toán. |
| Tài khoản nguồn không đủ tiền | Từ chối hoặc thu một phần nếu sản phẩm cho phép; số còn thiếu được giữ chính xác. |
| Thu một phần 3.000.000 VND theo thứ tự phân bổ giả định | Phân bổ phí 10.000, lãi 320.000, gốc 2.670.000; còn thiếu 1.330.000 VND gốc. |
| Khách hàng trả thừa 5.000.000 VND | Yêu cầu chỉ thị xử lý phần thừa theo hợp đồng; không tự cấn trừ hoặc ghi giảm gốc trước hạn. |
| Có khoản thanh toán khác vừa được phân bổ | Tra cứu số còn phải trả mới; không thu theo kết quả cũ gây trùng. |
| Cùng mã yêu cầu thu được gửi lại sau timeout | Trả trạng thái và biên nhận gốc; không ghi nợ hoặc phân bổ lần hai. |
| Hai khoản thu độc lập cho hai hợp đồng | Hai mã nghĩa vụ và giao dịch riêng; ghi nợ và phân bổ riêng cho từng hợp đồng. |
| Người trả là bên thứ ba | Chỉ thu khi sản phẩm cho phép và đã xác minh quyền/điều kiện thanh toán. |
| Phí thu hộ thuộc đối tác | Ghi Có khoản phải trả đối tác, không ghi nhận nhầm thành thu nhập phí của ngân hàng. |
| Đối soát cuối ngày | Số tiền tra cứu, xác nhận, ghi nợ, phân bổ, phí, hoàn và nghĩa vụ còn lại khớp hoặc có sai lệch được phân công xử lý. |

Tra cứu số tiền phải trả trước khi thu tiền được xem là đúng khi ngân hàng xác định đúng nghĩa vụ, phạm vi và thời điểm tính; trình bày đủ cấu phần và hạn hiệu lực; chỉ ghi nợ sau khi có quyền và xác nhận hợp lệ; phân bổ tiền vào đúng gốc, lãi, phí hoặc hóa đơn; và đối soát được số dư sau thu. Kết quả tra cứu không được coi là khoản thu, báo giá hết hạn không được dùng như số tiền chắc chắn còn đúng, retry không tạo lần ghi nợ thứ hai và hai nghĩa vụ độc lập phải được theo dõi riêng.
