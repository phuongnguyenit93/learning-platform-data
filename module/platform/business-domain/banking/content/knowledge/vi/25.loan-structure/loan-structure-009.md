# Trạng thái khoản vay từ đề nghị đến hoàn tất nghĩa vụ

Một khoản vay đi qua nhiều giai đoạn từ khi khách hàng đề nghị cấp tín dụng đến khi ngân hàng hoàn tất nghĩa vụ và đóng hồ sơ. Trong quá trình đó, trạng thái hồ sơ đề nghị vay, quyết định cấp tín dụng, hợp đồng, hạn mức được cấp, từng lần giải ngân, dư nợ và từng kỳ trả nợ có thể khác nhau. Không nên dùng một trường trạng thái duy nhất để đại diện cho tất cả.

Ví dụ, hồ sơ vay có thể đã được phê duyệt nhưng hợp đồng chưa có hiệu lực; hợp đồng đã có hiệu lực nhưng chưa đủ điều kiện giải ngân; khoản vay đã giải ngân một phần nhưng các đợt giải ngân còn lại vẫn chờ; hoặc khoản vay đã thu đủ gốc nhưng còn lãi, phí và nghĩa vụ tài sản bảo đảm chưa hoàn tất. Mỗi trạng thái phải phản ánh đúng sự kiện đã xảy ra, quyền xử lý tiếp theo và tác động đến số dư, hạn mức, bút toán.

## 1. Ba lớp trạng thái cần quản lý riêng

Một khoản vay nên được theo dõi tối thiểu theo ba lớp có liên kết:

| Lớp | Đối tượng | Ví dụ trạng thái | Ý nghĩa |
|---|---|---|---|
| Hồ sơ đề nghị vay | Yêu cầu cấp tín dụng của khách hàng | Mới tạo, chờ hồ sơ, thẩm định, chờ phê duyệt, được duyệt, từ chối, hết hiệu lực | Cho biết yêu cầu vay đang ở giai đoạn xem xét nào. |
| Khoản cấp tín dụng/hợp đồng | Quyết định cấp vốn và quan hệ pháp lý | Chờ phát hành đề nghị, chờ khách hàng chấp thuận, chờ ký, có hiệu lực, tạm dừng, hết hạn, chấm dứt | Cho biết ngân hàng và khách hàng đã hình thành cam kết cấp tín dụng hay chưa. |
| Khoản vay/từng lần giải ngân | Nghĩa vụ nợ đã phát sinh | Chưa giải ngân, giải ngân một phần, đang hoạt động, quá hạn, cơ cấu, tất toán, đóng | Cho biết dư nợ và nghĩa vụ trả nợ thực tế. |

Ngoài ra, từng kỳ trả nợ, khoản lãi, phí, tài sản bảo đảm và yêu cầu giải ngân cần có trạng thái riêng. Ví dụ, khoản vay tổng thể đang hoạt động nhưng một kỳ trả nợ có thể đã quá hạn; một lần giải ngân có thể đã hoàn tất trong khi lần giải ngân tiếp theo bị tạm dừng.

Không chuyển hồ sơ đề nghị vay sang trạng thái “đã giải ngân” chỉ vì quyết định cấp tín dụng đã được phê duyệt. Không chuyển khoản vay sang “đã tất toán” chỉ vì khách hàng đã trả hết tiền gốc nếu lãi, phí hoặc nghĩa vụ khác vẫn còn.

## 2. Vòng đời tổng thể

Một luồng phổ biến có thể được mô tả như sau. Các nhánh từ chối, hết hạn, hủy, tạm dừng hoặc cơ cấu có thể phát sinh ở nhiều giai đoạn.

~~~mermaid
flowchart TD
    A["Đề nghị vay"] --> B["Tiếp nhận và kiểm tra hồ sơ"]
    B --> C["Thẩm định"]
    C --> D{"Quyết định cấp tín dụng"}
    D -->|Từ chối| X["Từ chối / đóng hồ sơ"]
    D -->|Chấp thuận có điều kiện| E["Phát hành đề nghị cấp tín dụng"]
    E --> F{"Khách hàng chấp thuận?"}
    F -->|Không / hết hạn| Y["Hết hiệu lực / hủy"]
    F -->|Có| G["Ký hợp đồng và hoàn tất điều kiện"]
    G --> H{"Đủ điều kiện giải ngân?"}
    H -->|Chưa| I["Chờ bổ sung / tạm dừng"]
    I --> H
    H -->|Đủ| J["Giải ngân một hoặc nhiều lần"]
    J --> K["Khoản vay đang hoạt động"]
    K --> L["Thu nợ theo kỳ"]
    L --> M{"Nghĩa vụ đã hoàn tất?"}
    M -->|Chưa| K
    M -->|Có| N["Tất toán và đóng khoản vay"]
~~~

Đây là luồng tham khảo. Khoản vay theo hạn mức quay vòng, khoản vay giải ngân nhiều lần, khoản vay đồng tài trợ hoặc khoản vay có điều kiện giải ngân theo tiến độ có thể có các trạng thái chi tiết khác. Quy tắc phải bám theo sản phẩm, hợp đồng và thẩm quyền thực tế.

## 3. Trạng thái hồ sơ đề nghị vay

| Trạng thái | Điều kiện vào trạng thái | Điều kiện chuyển tiếp | Tác động nghiệp vụ |
|---|---|---|---|
| Mới tạo | Khách hàng hoặc nhân viên khởi tạo yêu cầu. | Gửi hồ sơ hoặc hủy yêu cầu. | Chưa hình thành cam kết cấp tín dụng; chưa phát sinh dư nợ. |
| Đã tiếp nhận | Ngân hàng ghi nhận yêu cầu và mã hồ sơ. | Kiểm tra tính đầy đủ, định danh và điều kiện sơ bộ. | Có hồ sơ để theo dõi; chưa phải khoản vay được duyệt. |
| Chờ bổ sung hồ sơ | Thiếu chứng từ hoặc thông tin bắt buộc. | Nhận đủ hồ sơ, hết thời hạn hoặc khách hàng rút yêu cầu. | Chưa được chuyển sang phê duyệt nếu thiếu điều kiện bắt buộc. |
| Đang thẩm định | Hồ sơ đủ điều kiện xem xét. | Hoàn tất đánh giá và trình cấp có thẩm quyền. | Đánh giá khách hàng, dòng tiền, mục đích vay, tài sản bảo đảm và khả năng trả nợ. |
| Chờ phê duyệt | Đã hoàn tất thẩm định và trình quyết định. | Được duyệt, duyệt có điều kiện hoặc từ chối. | Chưa được coi là cam kết giải ngân. |
| Được phê duyệt có điều kiện | Cấp có thẩm quyền đồng ý trong phạm vi và điều kiện xác định. | Hoàn tất điều kiện, phát hành đề nghị hoặc hết hiệu lực. | Ghi nhận hạn mức/điều kiện được duyệt; chưa chắc hợp đồng đã có hiệu lực. |
| Được phê duyệt cuối cùng | Quyết định cấp tín dụng có hiệu lực theo quy trình nội bộ. | Phát hành đề nghị, ký hợp đồng hoặc hết hiệu lực. | Cho phép chuyển sang bước hợp đồng trong phạm vi được duyệt. |
| Từ chối | Cấp có thẩm quyền không chấp thuận. | Đóng hồ sơ hoặc nhận đề nghị mới theo chính sách. | Không tạo khoản vay; ghi lý do và lịch sử quyết định. |
| Khách hàng rút yêu cầu | Khách hàng rút trước khi hình thành cam kết không thể hủy đơn phương. | Đóng hồ sơ sau kiểm tra nghĩa vụ phát sinh. | Không tiếp tục xử lý; phí đã phát sinh xử lý theo thỏa thuận. |
| Hết hiệu lực | Quyết định/đề nghị hết thời hạn chấp thuận. | Đóng hồ sơ hoặc thẩm định/phê duyệt lại. | Không dùng quyết định cũ để giải ngân sau ngày hết hiệu lực. |
| Đóng hồ sơ | Kết thúc xử lý đề nghị vay. | Mở hồ sơ mới nếu có đề nghị mới. | Lưu dấu vết; không đồng nghĩa khoản vay đã được tất toán nếu khoản vay đã phát sinh. |

Một hồ sơ bị từ chối trước giải ngân thường không có dư nợ. Nếu đã phát sinh khoản phí thẩm định, định giá hoặc khoản thu hợp lệ, phải xử lý theo điều khoản riêng. Không xóa các khoản thu chỉ vì hồ sơ bị từ chối.

## 4. Trạng thái phê duyệt và đề nghị cấp tín dụng

Quyết định phê duyệt phải xác định rõ phạm vi được phép cấp:

- Khách hàng vay và bên đồng nghĩa vụ nếu có.
- Sản phẩm, mục đích vay và loại tiền.
- Số tiền/hạn mức tối đa.
- Thời hạn vay và thời hạn được phép giải ngân.
- Lãi suất hoặc nguyên tắc xác định lãi suất.
- Phương thức trả nợ, kỳ hạn gốc/lãi.
- Tài sản bảo đảm, tỷ lệ bảo đảm và điều kiện giải ngân.
- Các điều kiện trước giải ngân và điều kiện phải duy trì.
- Người/cấp phê duyệt và giới hạn thẩm quyền.
- Ngày quyết định có hiệu lực và ngày hết hiệu lực.

Đề nghị cấp tín dụng gửi khách hàng có thể có trạng thái chờ chấp thuận, đã chấp thuận, từ chối hoặc hết hạn. Khách hàng chấp thuận đề nghị không thay thế việc ký hợp đồng nếu sản phẩm yêu cầu hợp đồng riêng.

Nếu khách hàng đề nghị thay đổi số tiền, kỳ hạn, lãi suất, tài sản bảo đảm hoặc người vay sau khi phê duyệt, ngân hàng phải xác định thay đổi có nằm trong phạm vi ủy quyền hay cần thẩm định/phê duyệt lại. Không dùng một quyết định phê duyệt cũ để giải ngân theo điều kiện mới chưa được duyệt.

## 5. Trạng thái hợp đồng và hiệu lực pháp lý

| Trạng thái hợp đồng | Ý nghĩa | Kiểm soát |
|---|---|---|
| Chưa lập | Chưa tạo bản hợp đồng cuối. | Không giải ngân. |
| Chờ ký | Hợp đồng đã soạn nhưng chưa đủ chữ ký. | Kiểm tra người ký và phiên bản nội dung. |
| Đã ký một phần | Một hoặc một số bên đã ký, còn thiếu chữ ký/điều kiện. | Chưa coi có hiệu lực nếu chưa đáp ứng quy định. |
| Đã ký đầy đủ, chờ hiệu lực | Đã đủ chữ ký nhưng còn điều kiện ngày hiệu lực hoặc điều kiện khác. | Không giải ngân trước thời điểm hiệu lực. |
| Có hiệu lực | Hợp đồng đáp ứng điều kiện hiệu lực. | Có thể xét giải ngân nếu các điều kiện trước giải ngân cũng hoàn tất. |
| Tạm đình chỉ/tạm dừng | Quyền giải ngân hoặc một phần nghĩa vụ bị tạm dừng theo căn cứ. | Chặn hành động nằm trong phạm vi dừng; theo dõi dư nợ hiện hữu. |
| Sửa đổi/bổ sung | Có phụ lục hoặc thỏa thuận thay đổi. | Lưu phiên bản, ngày hiệu lực và nội dung thay đổi. |
| Chấm dứt | Quan hệ hợp đồng chấm dứt theo căn cứ. | Xác định dư nợ, lãi, phí và nghĩa vụ còn lại; chấm dứt hợp đồng không tự xóa nợ. |

Phải lưu phiên bản hợp đồng đã được phê duyệt, bản khách hàng ký, thời điểm ký và ngày hiệu lực. Nếu hợp đồng yêu cầu nhiều bên ký, không được đánh dấu có hiệu lực khi thiếu chữ ký bắt buộc.

## 6. Điều kiện trước giải ngân

Phê duyệt và hợp đồng có hiệu lực chưa chắc đã đủ điều kiện giải ngân. Tùy khoản vay, ngân hàng có thể cần xác minh:

- Hồ sơ định danh và tư cách pháp lý còn hợp lệ.
- Hợp đồng vay đã có hiệu lực.
- Chứng từ chứng minh mục đích sử dụng vốn.
- Tài sản bảo đảm đã được đăng ký/hoàn thiện theo điều kiện.
- Bảo hiểm hoặc điều kiện bảo đảm khác đã đáp ứng nếu hợp đồng yêu cầu.
- Khách hàng không vi phạm điều kiện làm đình chỉ giải ngân.
- Hạn mức còn khả dụng và chưa hết thời gian giải ngân.
- Tài khoản nhận tiền đúng chủ thể hoặc đúng bên thụ hưởng theo hợp đồng.
- Quyền phê duyệt giải ngân và chữ ký đúng ma trận.
- Điều kiện giải ngân theo tiến độ hoặc theo chứng từ đã được kiểm tra.

Mỗi điều kiện cần có trạng thái riêng: chưa kiểm tra, đang kiểm tra, đạt, không đạt, được miễn theo phê duyệt hoặc hết hiệu lực. Điều kiện được miễn phải có người phê duyệt và căn cứ; nhân viên xử lý không tự đánh dấu đạt để giải ngân nhanh.

## 7. Trạng thái giải ngân và khoản vay nhiều lần rút vốn

Đối với khoản vay giải ngân một lần, trạng thái giải ngân thường đi từ chờ giải ngân đến đã giải ngân hoặc bị hủy. Với hạn mức giải ngân nhiều lần, cần quản lý từng lần rút vốn.

| Trạng thái lần giải ngân | Ý nghĩa | Tác động |
|---|---|---|
| Chưa yêu cầu | Chưa có chỉ thị rút vốn. | Chưa phát sinh dư nợ. |
| Đã yêu cầu | Khách hàng gửi đề nghị giải ngân. | Chờ kiểm tra số tiền, mục đích và điều kiện. |
| Chờ phê duyệt | Đang kiểm tra quyền và hồ sơ. | Chưa ghi nợ khoản vay. |
| Đủ điều kiện | Các điều kiện giải ngân đã đạt. | Có thể thực hiện lệnh giải ngân trong phạm vi được duyệt. |
| Đang thực hiện | Đang ghi sổ/chuyển tiền. | Cần theo dõi trạng thái tiền và bút toán. |
| Đã giải ngân | Tiền đã được ghi nhận giải ngân theo quy tắc. | Dư nợ gốc tăng tương ứng số tiền giải ngân. |
| Bị từ chối | Không đáp ứng điều kiện. | Không tăng dư nợ; lưu lý do. |
| Bị hủy/hết hạn | Khách hàng rút hoặc yêu cầu hết hiệu lực trước khi giải ngân. | Giải phóng khoản giữ/hạn mức đã phân bổ nếu có. |
| Chưa rõ kết quả | Đã gửi lệnh nhưng chưa xác định tiền đã đi hay chưa. | Không gửi lại như một lần giải ngân mới; tra cứu mã gốc. |

Với khoản vay hạn mức 5 tỷ đồng, nếu khách hàng được giải ngân 2 tỷ đồng lần đầu, dư nợ gốc tăng 2 tỷ đồng; phần hạn mức chưa rút còn 3 tỷ đồng, giả định không có khoản giữ hoặc điều kiện hạn mức khác. Lần giải ngân tiếp theo 1 tỷ đồng làm dư nợ tăng lên 3 tỷ đồng và hạn mức chưa rút giảm còn 2 tỷ đồng.

Không ghi nhận toàn bộ hạn mức thành dư nợ ngay khi phê duyệt. Hạn mức được cấp và dư nợ đã giải ngân là hai đại lượng khác nhau.

## 8. Sự kiện giải ngân và bút toán

Bút toán cụ thể tùy sơ đồ kế toán, đồng tiền và cách giải ngân. Về bản chất, khi giải ngân khoản vay, ngân hàng ghi nhận khoản phải thu gốc đối với khách hàng và ghi có tiền vào tài khoản khách hàng hoặc thanh toán cho bên thụ hưởng được chỉ định.

Ví dụ ngân hàng giải ngân khoản vay 500.000.000 đồng vào tài khoản thanh toán của khách hàng:

| Bút toán minh họa | Nợ | Có |
|---|---:|---:|
| Ghi nhận khoản cho vay khách hàng | Cho vay khách hàng: 500.000.000 | |
| Ghi có tài khoản nhận tiền | | Tiền gửi khách hàng: 500.000.000 |

Nếu giải ngân trực tiếp cho nhà cung cấp, bên Có có thể là tiền mặt/tài khoản thanh toán/đối ứng chuyển tiền phù hợp, không nhất thiết là tiền gửi của người vay. Nếu phí được khấu trừ khi giải ngân, phải tách rõ số tiền gốc được ghi nhận và số tiền thực nhận.

Ví dụ khoản vay gốc 500.000.000 đồng, phí thu trước 2.000.000 đồng và khách hàng thực nhận 498.000.000 đồng:
- Dư nợ gốc thường được ghi nhận theo số tiền cho vay 500.000.000 đồng nếu hợp đồng quy định khoản phí thu riêng.
- Phí 2.000.000 đồng được hạch toán riêng theo chính sách.
- Không ghi dư nợ gốc chỉ 498.000.000 đồng nếu nghĩa vụ hợp đồng là 500.000.000 đồng.

Nếu ngân hàng giải ngân theo nhiều đợt, mỗi đợt có mã giải ngân, ngày giá trị, số tiền và bút toán riêng; tổng dư nợ bằng tổng gốc đã giải ngân chưa được hoàn trả, cộng các điều chỉnh hợp lệ.

## 9. Trạng thái khoản vay sau giải ngân

| Trạng thái | Điều kiện vào | Tác động nghiệp vụ |
|---|---|---|
| Chưa giải ngân | Hợp đồng có thể đã hiệu lực nhưng chưa có tiền ra. | Dư nợ gốc bằng 0; hạn mức chưa rút được theo dõi riêng. |
| Giải ngân một phần | Đã giải ngân một phần hạn mức/tổng số tiền cam kết. | Dư nợ tăng theo số thực giải ngân; phần chưa rút còn khả dụng nếu chưa hết hạn và không bị dừng. |
| Đang hoạt động | Có dư nợ và khoản vay chưa đến trạng thái đóng. | Tính lãi, theo dõi lịch trả nợ, hạn mức và điều kiện duy trì. |
| Tạm dừng giải ngân | Ngân hàng dừng các lần giải ngân tiếp theo theo căn cứ. | Dư nợ đã có vẫn tồn tại; không giải ngân mới trong phạm vi bị dừng. |
| Quá hạn | Có nghĩa vụ đến hạn chưa được thanh toán đủ sau khi áp dụng quy tắc ngày đến hạn/gia hạn. | Theo dõi nợ quá hạn, số ngày quá hạn và lãi/phí theo hợp đồng, quy định. |
| Được cơ cấu | Có quyết định/thỏa thuận cơ cấu có hiệu lực. | Lịch trả nợ và phân loại nghĩa vụ thay đổi theo phương án; không xóa lịch sử trước cơ cấu. |
| Đang tất toán | Khách hàng yêu cầu hoặc ngân hàng đang tính số tiền thanh toán cuối. | Tính gốc, lãi, phí, phạt và khoản khác đến ngày dự kiến tất toán. |
| Đã trả hết nghĩa vụ | Tất cả nghĩa vụ tiền đã được thanh toán hoặc xử lý theo căn cứ. | Dư nợ và khoản phải thu liên quan bằng 0 theo phạm vi khoản vay. |
| Đã đóng | Hoàn tất điều kiện đóng hồ sơ/khoản vay. | Chặn giao dịch giải ngân và thu nợ mới cho khoản đã đóng, trừ điều chỉnh hậu kiểm có thẩm quyền. |

Trạng thái “đang hoạt động” không có nghĩa mọi kỳ trả nợ đều đúng hạn. Cần có trạng thái từng kỳ để xác định kỳ nào đã trả, còn thiếu, quá hạn hoặc đang tra soát.

## 10. Lịch trả nợ và trạng thái từng kỳ

Lịch trả nợ phải thể hiện nghĩa vụ gốc, lãi và các khoản khác theo ngày đến hạn. Từng kỳ có thể có trạng thái:

- Chưa đến hạn.
- Đến hạn hôm nay.
- Đã thanh toán đủ.
- Đã thanh toán một phần.
- Thiếu tiền/chưa thu đủ.
- Quá hạn.
- Đang chờ ghi nhận khoản thanh toán.
- Đang tra soát.
- Được điều chỉnh theo cơ cấu.
- Được miễn/giảm theo quyết định có thẩm quyền.

Ví dụ kỳ trả nợ ngày 25 gồm 8.000.000 đồng gốc, 1.500.000 đồng lãi và 100.000 đồng phí. Tổng nghĩa vụ là 9.600.000 đồng. Nếu khách hàng chỉ trả 9.000.000 đồng, ngân hàng phải phân bổ số tiền theo thứ tự trong hợp đồng/quy định. Không tự coi kỳ đã hoàn tất chỉ vì tài khoản khách hàng đã bị ghi nợ 9.000.000 đồng.

Số tiền còn thiếu phải được xác định theo từng thành phần sau phân bổ: gốc, lãi, phí và khoản khác. Điều này ảnh hưởng số ngày quá hạn, dư nợ gốc, lãi tiếp tục tính và thông báo cho khách hàng.

## 11. Thu nợ và phân bổ khoản thanh toán

Khi nhận khoản thanh toán, ngân hàng phải xác định đây là tiền trả cho khoản vay nào, kỳ nào và thành phần nghĩa vụ nào. Nếu khách hàng có nhiều khoản vay, không tự phân bổ một khoản tiền vào khoản vay bất kỳ chỉ vì cùng CIF.

Thứ tự phân bổ có thể theo hợp đồng và quy định áp dụng, ví dụ:
- Phí/chi phí thu hợp lệ.
- Lãi đến hạn hoặc lãi quá hạn.
- Gốc đến hạn hoặc gốc quá hạn.
- Các khoản nghĩa vụ khác theo thỏa thuận.

Thứ tự cụ thể phải được cấu hình theo sản phẩm và không được tự suy đoán. Một số sản phẩm hoặc quy định có thể yêu cầu thứ tự khác.

Ví dụ khách hàng thanh toán 9.000.000 đồng cho kỳ có nghĩa vụ 9.600.000 đồng. Nếu thứ tự phân bổ đã được quy định, ngân hàng phải ghi nhận từng phần:
- Số tiền phân bổ vào phí.
- Số tiền phân bổ vào lãi.
- Số tiền phân bổ vào gốc.
- Phần nghĩa vụ còn thiếu.

Bút toán minh họa khi thu gốc 8.000.000 đồng và lãi 1.000.000 đồng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận tiền từ tài khoản khách hàng | Tiền gửi khách hàng: 9.000.000 | |
| Thu hồi gốc | | Cho vay khách hàng: 8.000.000 |
| Thu lãi | | Lãi phải thu/thu nhập lãi theo sơ đồ: 1.000.000 |

Nếu phí được thu, ghi nhận riêng theo tài khoản phí và thuế. Không ghi giảm gốc bằng toàn bộ số tiền thanh toán nếu một phần được dùng trả lãi/phí.

## 12. Quá hạn và xử lý chậm trả

Khoản vay có thể chuyển quá hạn khi nghĩa vụ đến hạn chưa được thanh toán đủ theo quy tắc hợp đồng và quy định. Cần phân biệt:
- Kỳ trả nợ chưa đến hạn.
- Kỳ đến hạn nhưng đang trong thời gian xử lý thanh toán theo điều khoản.
- Kỳ thanh toán thiếu một phần.
- Nợ gốc quá hạn.
- Lãi quá hạn.
- Các khoản phí/chậm trả khác.
- Toàn bộ khoản vay bị chuyển trạng thái theo sự kiện vi phạm nếu hợp đồng/quy định cho phép.

Ngày quá hạn và số ngày quá hạn phải tính theo ngày đến hạn, ngày nghỉ, thời điểm nhận tiền và quy tắc ghi nhận có hiệu lực. Không tự cộng số ngày chỉ dựa vào ngày khách hàng khởi tạo lệnh thanh toán nếu tiền chưa được ghi nhận theo quy tắc.

Khi khách hàng thanh toán một phần, phải cập nhật phần nghĩa vụ đã được phân bổ và phần còn quá hạn. Không tự chuyển toàn bộ khoản vay về trạng thái bình thường nếu vẫn còn nghĩa vụ quá hạn.

## 13. Cơ cấu khoản vay, gia hạn và thay đổi điều kiện

Cơ cấu là thay đổi có phê duyệt/thỏa thuận về nghĩa vụ trả nợ, chẳng hạn điều chỉnh kỳ hạn, gia hạn thời gian trả, thay đổi lịch trả hoặc phương án xử lý nợ. Cần phân biệt đề nghị cơ cấu với quyết định cơ cấu đã có hiệu lực.

| Trạng thái cơ cấu | Ý nghĩa | Tác động |
|---|---|---|
| Đề nghị cơ cấu | Khách hàng yêu cầu điều chỉnh nghĩa vụ. | Lịch cũ vẫn được theo dõi cho đến khi quyết định mới có hiệu lực. |
| Đang thẩm định | Ngân hàng đánh giá điều kiện và khả năng trả nợ. | Chưa tự thay đổi lịch hoặc xóa quá hạn. |
| Được phê duyệt | Có quyết định theo thẩm quyền. | Chờ ký/phụ lục hoặc điều kiện hiệu lực nếu cần. |
| Có hiệu lực | Thỏa thuận cơ cấu có hiệu lực. | Tạo lịch mới, lưu lịch cũ và quan hệ giữa hai phiên bản. |
| Bị từ chối | Không đáp ứng điều kiện. | Tiếp tục xử lý theo lịch và trạng thái cũ. |
| Đã hoàn tất cơ cấu | Các nghĩa vụ theo phương án được thực hiện. | Đóng hồ sơ cơ cấu; khoản vay chỉ đóng khi mọi nghĩa vụ đã hoàn tất. |

Không dùng trạng thái “đang đề nghị cơ cấu” để dừng tính lãi hoặc xóa nợ quá hạn nếu chưa có căn cứ. Khi cơ cấu có hiệu lực, cần xác định cách xử lý lãi đã phát sinh, phí, khoản quá hạn, kỳ đã thanh toán và ngày áp dụng lịch mới.

## 14. Trả nợ trước hạn và tất toán

Khách hàng có thể trả trước một phần hoặc toàn bộ khoản vay. Ngân hàng cần tính số tiền tất toán tại ngày hiệu lực dự kiến, gồm:
- Dư nợ gốc còn lại.
- Lãi phát sinh đến ngày thanh toán.
- Phí trả nợ trước hạn nếu hợp đồng quy định.
- Phí/chi phí còn phải thu.
- Khoản quá hạn hoặc nghĩa vụ khác.
- Khoản đã thu nhưng chưa phân bổ nếu có.

Khi khách hàng chỉ trả trước một phần, ngân hàng phải xác định phần gốc được giảm, lịch trả nợ còn lại và việc thay đổi kỳ hạn/số tiền trả theo hợp đồng. Không tự giảm tiền kỳ tiếp theo nếu điều khoản yêu cầu giữ nguyên lịch hoặc khách hàng chưa chọn phương án.

Khi tất toán toàn bộ, phải đối chiếu tiền thực nhận và phân bổ đủ các thành phần. Nếu khách hàng chuyển tiền nhưng giao dịch chưa rõ kết quả, khoản vay chưa được đánh dấu tất toán cuối cùng chỉ dựa trên thông báo chuyển tiền của khách hàng.

## 15. Tất toán, đóng khoản vay và giải chấp tài sản bảo đảm

“Đã trả hết tiền” và “đã đóng khoản vay” có thể là hai mốc khác nhau. Sau khi nhận đủ tiền, ngân hàng còn có thể cần đối soát phí, giải phóng hạn mức chưa rút, hoàn tất chứng từ, giải chấp tài sản và đóng các quan hệ liên quan.

Điều kiện đóng có thể gồm:
- Dư nợ gốc bằng 0.
- Lãi trong hạn/quá hạn đã được thanh toán hoặc xử lý theo căn cứ.
- Phí và chi phí phải thu đã được xử lý.
- Không còn giao dịch thu nợ/hoàn tiền đang chờ.
- Hạn mức chưa giải ngân được hủy/đóng theo quyết định.
- Nghĩa vụ bảo lãnh/đồng nghĩa vụ được giải quyết nếu có.
- Tài sản bảo đảm được giải chấp khi đủ điều kiện và có phê duyệt.
- Hồ sơ và chứng từ hoàn tất được lưu.

Nếu tài sản bảo đảm còn bảo đảm cho khoản vay khác, không tự giải chấp chỉ vì một khoản vay đã được trả hết. Cần kiểm tra phạm vi bảo đảm và nghĩa vụ liên quan.

Đóng khoản vay phải giữ lịch sử giải ngân, trả nợ, cơ cấu, phí, lãi và các lần điều chỉnh. Không xóa lịch sử giao dịch sau khi đóng.

## 16. Viết giảm, xóa nợ kế toán và nghĩa vụ còn lại

Việc ngân hàng xử lý kế toán khoản vay, ví dụ chuyển nhóm theo dõi hoặc ghi giảm/xóa khỏi sổ kế toán theo quy định, không mặc nhiên đồng nghĩa nghĩa vụ pháp lý của khách hàng đã chấm dứt. Cần phân biệt:
- Khoản vay đã trả đủ.
- Khoản vay được miễn/giảm nghĩa vụ theo quyết định hợp lệ.
- Khoản nợ được xử lý bằng dự phòng hoặc ghi giảm kế toán.
- Khoản nợ được bán/chuyển giao.
- Nghĩa vụ còn tiếp tục được thu hồi theo quy định/hợp đồng.

Chỉ đánh dấu “đã hoàn tất nghĩa vụ” khi căn cứ pháp lý và tài chính cho thấy khách hàng không còn nghĩa vụ trong phạm vi khoản vay. Nếu chỉ xử lý kế toán, khoản vay phải có trạng thái riêng để tiếp tục theo dõi quyền thu hồi hoặc nghĩa vụ còn tồn tại.

## 17. Hủy khoản vay và chấm dứt trước giải ngân

Nếu khách hàng rút yêu cầu trước khi giải ngân, có thể hủy hồ sơ hoặc chấm dứt đề nghị theo điều khoản. Nếu hợp đồng đã có hiệu lực nhưng chưa giải ngân, phải xác định quyền chấm dứt và phí/chi phí đã phát sinh.

Nếu đã giải ngân một phần, việc chấm dứt hạn mức chưa rút không xóa dư nợ đã phát sinh. Ngân hàng phải:
- Chặn các lần giải ngân tiếp theo theo quyết định.
- Xác định dư nợ gốc, lãi, phí và lịch trả nợ hiện hữu.
- Thông báo nghĩa vụ còn lại.
- Xử lý tài sản bảo đảm và cam kết liên quan.
- Lưu căn cứ chấm dứt và phê duyệt.

Không chuyển khoản vay đã giải ngân sang trạng thái “đã hủy” như thể chưa từng phát sinh nghĩa vụ.

## 18. Phân biệt gửi lại lệnh giải ngân/thu nợ với hai giao dịch độc lập

Một lệnh giải ngân hoặc thu nợ có thể được gửi lại do timeout, mất phản hồi hoặc tác vụ chạy lại. Ngân hàng phải xác định đó là cùng chỉ thị hay giao dịch mới.

| Tiêu chí | Gửi lại cùng chỉ thị | Hai giao dịch độc lập |
|---|---|---|
| Mã chỉ thị | Cùng mã giải ngân/thu nợ gốc. | Mỗi giao dịch có mã riêng. |
| Ý định | Một lần giải ngân hoặc một lần thanh toán, được gửi lại để tra cứu/tiếp tục. | Hai lần rút vốn hoặc hai lần thanh toán riêng được phê duyệt. |
| Số dư/dư nợ | Một lần tăng dư nợ hoặc một lần giảm nghĩa vụ tương ứng. | Mỗi giao dịch tác động riêng, tổng hợp theo số tiền thực tế. |
| Phí/lãi | Không thu hoặc tính lại chỉ vì retry. | Tính theo từng giao dịch và điều khoản. |
| Bút toán | Một bộ bút toán cho giao dịch gốc. | Mỗi giao dịch có bộ bút toán riêng. |
| Đối soát | Các lần gửi lại liên kết với mã gốc. | Đối soát riêng từng mã. |

Ví dụ khoản vay có lần giải ngân DRAW-001 trị giá 200.000.000 đồng. Ngân hàng đã ghi nợ khoản cho vay và chuyển tiền nhưng kênh không nhận được phản hồi. Nếu DRAW-001 được gửi lại, ngân hàng phải tra cứu bút toán và trạng thái chuyển tiền; không tăng dư nợ thêm 200.000.000 đồng.

Nếu khách hàng được duyệt giải ngân hai đợt DRAW-001 và DRAW-002, mỗi đợt 200.000.000 đồng và có yêu cầu/phê duyệt riêng, ngân hàng có thể ghi nhận tổng dư nợ 400.000.000 đồng nếu hạn mức và điều kiện cho phép. Không gộp hai đợt độc lập thành retry chỉ vì cùng số tiền và tài khoản nhận.

Tương tự, một khoản thanh toán REPAY-001 bị gửi lại không được giảm dư nợ hai lần. Hai khoản trả nợ riêng REPAY-001 và REPAY-002 có thể cùng được ghi nhận nếu có hai khoản tiền thực nhận và chỉ thị hợp lệ.

## 19. Giao dịch chưa rõ kết quả và đối soát

Khi lệnh giải ngân đã gửi nhưng phản hồi bị mất, hoặc lệnh thu nợ đã ghi nợ tài khoản khách hàng nhưng chưa cập nhật khoản vay, không được tạo giao dịch thay thế ngay.

Quy trình:
1. Giữ mã chỉ thị gốc, mã khoản vay, mã lần giải ngân/kỳ trả nợ, số tiền, đồng tiền và thời điểm.
2. Tra cứu sổ khoản vay, tài khoản tiền gửi, tài khoản đối ứng và trạng thái thanh toán.
3. Kiểm tra bút toán đã ghi nhận ở bên nguồn và bên đích.
4. Nếu đã giải ngân/thu nợ thành công, trả trạng thái của giao dịch gốc và không ghi sổ lần hai.
5. Nếu chưa phát sinh bút toán hoặc dòng tiền và có kết quả thất bại rõ ràng, xử lý lại theo cùng chỉ thị hoặc tạo chỉ thị mới theo quy tắc.
6. Nếu chỉ một phía đã ghi nhận, giữ trạng thái chưa rõ và chuyển đối soát; không tự tăng/giảm dư nợ để làm khớp.
7. Nếu có khoản hoàn/trả lại, liên kết với giao dịch gốc và cập nhật dư nợ theo số thực nhận.
8. Đối chiếu lịch trả nợ, gốc, lãi, phí, ngày giá trị và số dư sau giao dịch.
9. Ghi nhận người xử lý, thời hạn và kết quả cuối.

Đối soát cuối ngày cần so khớp:
- Quyết định cấp tín dụng và hạn mức.
- Hợp đồng, điều kiện trước giải ngân.
- Từng yêu cầu và lần giải ngân.
- Bút toán tăng dư nợ và dòng tiền thực tế.
- Lịch trả nợ, khoản đến hạn và tiền thu.
- Phân bổ tiền vào gốc/lãi/phí.
- Lãi phát sinh và khoản quá hạn.
- Điều chỉnh/cơ cấu/tất toán.
- Khoản hoàn, đảo hoặc giao dịch chưa rõ.
- Trạng thái đóng và nghĩa vụ còn lại.

Không chỉ đối chiếu tổng giải ngân hoặc tổng thu nợ theo ngày; phải đối chiếu từng mã giao dịch để phát hiện một lần giải ngân bị ghi nhận hai lần hoặc một khoản thu đã trừ tiền khách hàng nhưng chưa giảm dư nợ.

## 20. Tải cao, độ trễ và tính đúng của dư nợ

Các kỳ thu nợ hàng loạt, ngày trả lương, ngày đến hạn lớn hoặc giải ngân theo tiến độ có thể tạo nhiều giao dịch đồng thời trên cùng khoản vay hoặc tài khoản khách hàng.

Các chỉ tiêu cần theo dõi:
- Thời gian kiểm tra điều kiện giải ngân và quyền phê duyệt.
- Thời gian ghi nhận giải ngân vào dư nợ và tài khoản nhận.
- Thời gian cập nhật khoản thanh toán vào từng thành phần nghĩa vụ.
- Thời gian tính lại dư nợ, lãi và số tiền đến hạn.
- Thời gian cập nhật trạng thái quá hạn/cơ cấu/tất toán.
- Tỷ lệ xử lý trong ngưỡng theo p95/p99.
- Số giao dịch chưa rõ kết quả, ghi nợ/ghi có lệch một phía và bút toán cần tra soát.

Ngưỡng cụ thể phụ thuộc sản phẩm và cam kết dịch vụ. Ví dụ minh họa: 95% giao dịch thu nợ được cập nhật vào khoản vay trong 2 giây sau khi ghi nhận tiền; 99% yêu cầu giải ngân đủ điều kiện được phản hồi trạng thái trong 5 giây; các giao dịch lệch một phía được đưa vào danh sách đối soát ngay trong chu kỳ vận hành. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, phải bảo đảm:
- Một mã giải ngân chỉ tăng dư nợ một lần.
- Một mã thu nợ chỉ giảm từng thành phần nghĩa vụ một lần.
- Hai lần giải ngân độc lập được cộng vào dư nợ riêng nếu được duyệt và đủ hạn mức.
- Hai khoản trả nợ độc lập được phân bổ riêng theo tiền thực nhận.
- Tổng giải ngân không vượt hạn mức và thời gian được phép rút vốn.
- Không dùng cùng một khoản tiền để trả hai khoản vay hoặc hai kỳ.
- Không cập nhật “đã tất toán” khi còn khoản lãi/phí/hoàn tiền chưa xử lý.
- Số dư tài khoản khách hàng, dư nợ gốc, lãi phải thu, phí và lịch trả nợ khớp sau mỗi giao dịch.

## 21. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Hồ sơ đề nghị | Mã hồ sơ, khách hàng, mục đích, số tiền, thời hạn và trạng thái từng bước. |
| Thẩm định/phê duyệt | Kết quả đánh giá, người thẩm định, cấp duyệt, điều kiện, hạn mức và ngày hiệu lực. |
| Hợp đồng | Phiên bản, chữ ký, ngày hiệu lực, phụ lục và điều kiện giải ngân. |
| Tài sản bảo đảm | Loại tài sản, giá trị, chủ sở hữu, tình trạng đăng ký, phạm vi bảo đảm và giải chấp. |
| Hạn mức | Hạn mức được duyệt, đã giải ngân, còn chưa rút, bị giữ/tạm dừng và ngày hết hiệu lực. |
| Lần giải ngân | Mã chỉ thị, số tiền, ngày giá trị, tài khoản nhận, chứng từ và bút toán. |
| Khoản vay | Dư nợ gốc, lãi, phí, ngày đến hạn, trạng thái và lịch sử điều chỉnh. |
| Kỳ trả nợ | Gốc/lãi/phí đến hạn, ngày đến hạn, tiền nhận, phân bổ và phần còn thiếu. |
| Quá hạn/cơ cấu | Ngày bắt đầu, số ngày, căn cứ, quyết định, lịch cũ/mới và người phê duyệt. |
| Tất toán/đóng | Số tiền tất toán, ngày nhận, xác nhận nghĩa vụ bằng 0, giải chấp và quyết định đóng. |
| Retry/ngoại lệ | Mã lần gửi, quan hệ với mã gốc, timeout, kết quả tra soát và người xử lý. |
| Đối soát | Bút toán, dòng tiền, số dư khoản vay, chênh lệch và thời điểm xử lý. |

Hồ sơ phải cho phép dựng lại vì sao khoản vay được duyệt, ai có quyền phê duyệt, điều kiện nào đã đạt, số tiền nào đã giải ngân, mỗi khoản thu được phân bổ ra sao và căn cứ nào cho phép tất toán/đóng.

## 22. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Hồ sơ mới tạo | Khách hàng bắt đầu đề nghị vay. | Có mã hồ sơ; chưa có hạn mức hiệu lực hoặc dư nợ. |
| Thiếu hồ sơ | Thiếu chứng từ bắt buộc. | Chuyển chờ bổ sung; không trình phê duyệt khi chưa đủ điều kiện. |
| Hồ sơ bị từ chối | Cấp có thẩm quyền từ chối. | Lưu lý do và người duyệt; không tạo dư nợ. |
| Được duyệt có điều kiện | Quyết định nêu rõ điều kiện trước giải ngân. | Chưa cho giải ngân đến khi điều kiện đạt hoặc được miễn có phê duyệt. |
| Đề nghị cấp tín dụng hết hạn | Khách hàng không chấp thuận trong thời hạn. | Hết hiệu lực; không dùng quyết định cũ để giải ngân. |
| Hợp đồng chưa đủ chữ ký | Thiếu chữ ký bắt buộc. | Không chuyển hợp đồng sang có hiệu lực; không giải ngân. |
| Hợp đồng có hiệu lực nhưng thiếu điều kiện | Chưa hoàn tất tài sản bảo đảm/chứng từ mục đích. | Chờ điều kiện; không giải ngân. |
| Giải ngân một lần | Khoản vay 500 triệu đủ điều kiện. | Dư nợ tăng 500 triệu một lần; tài khoản nhận/đối ứng khớp. |
| Giải ngân nhiều lần | Hạn mức 5 tỷ, giải ngân 2 tỷ rồi 1 tỷ. | Dư nợ tăng 3 tỷ; hạn mức chưa rút còn 2 tỷ, giả định không có khoản giữ khác. |
| Vượt hạn mức | Yêu cầu giải ngân vượt phần còn được phép. | Từ chối hoặc yêu cầu phê duyệt mới; không tăng dư nợ vượt quyền. |
| Giải ngân một phần | Chỉ một phần điều kiện/giá trị được đáp ứng. | Ghi nhận đúng số thực giải ngân; phần chưa giải ngân tiếp tục theo dõi. |
| Giải ngân trực tiếp bên thụ hưởng | Hợp đồng yêu cầu trả cho nhà cung cấp. | Ghi nhận đúng bên nhận và đối ứng; không ghi có nhầm tài khoản người vay. |
| Phí khấu trừ khi giải ngân | Gốc 500 triệu, phí 2 triệu, khách hàng nhận 498 triệu. | Dư nợ gốc và phí theo đúng hợp đồng; không giảm gốc sai thành 498 triệu. |
| Thay đổi điều kiện sau duyệt | Tăng số tiền/đổi kỳ hạn/người vay. | Kiểm tra thẩm quyền và phê duyệt lại trước khi áp dụng. |
| Khoản vay đang hoạt động | Đã giải ngân và chưa tất toán. | Theo dõi dư nợ, lãi, kỳ trả nợ và hạn mức còn lại chính xác. |
| Kỳ trả nợ thanh toán đủ | Khách hàng trả đủ gốc/lãi/phí. | Phân bổ đúng thành phần; kỳ chuyển đã thanh toán đủ. |
| Kỳ trả nợ thanh toán thiếu | Nghĩa vụ 9,6 triệu, nhận 9 triệu. | Phân bổ theo thứ tự hợp đồng; lưu phần thiếu; không đóng kỳ sai. |
| Thu nợ từ tài khoản | Có chỉ thị thu nợ hợp lệ và đủ tiền. | Ghi nợ tài khoản và giảm dư nợ tương ứng một lần. |
| Tài khoản không đủ tiền | Số dư khả dụng thấp hơn nghĩa vụ đến hạn. | Xử lý theo chính sách thu nợ; không ghi nợ vượt số dư/hạn mức. |
| Quá hạn | Nghĩa vụ đến hạn chưa trả đủ. | Tính trạng thái/ngày quá hạn và lãi/phí theo quy tắc; phần đã trả được phản ánh riêng. |
| Đề nghị cơ cấu | Khách hàng xin đổi lịch nhưng chưa được duyệt. | Lịch cũ vẫn được theo dõi; không tự xóa quá hạn hoặc đổi nghĩa vụ. |
| Cơ cấu có hiệu lực | Có quyết định và thỏa thuận hợp lệ. | Tạo lịch mới, giữ lịch sử cũ và tính nghĩa vụ theo ngày hiệu lực. |
| Trả nợ trước hạn một phần | Khách hàng trả thêm một phần gốc. | Giảm gốc đúng số tiền; tính lại lịch theo điều khoản/lựa chọn được duyệt. |
| Tất toán toàn bộ | Khách hàng trả đủ gốc, lãi, phí và nghĩa vụ khác. | Xác nhận số dư nghĩa vụ bằng 0; chuyển trạng thái đã trả hết. |
| Còn phí/lãi khi yêu cầu đóng | Gốc đã trả hết nhưng còn khoản phải thu. | Chưa đóng cuối cùng; tiếp tục theo dõi và thông báo. |
| Giải chấp tài sản | Khoản vay đã đáp ứng điều kiện giải chấp. | Chỉ giải chấp theo phạm vi bảo đảm và phê duyệt; lưu chứng từ. |
| Ghi giảm/xóa nợ kế toán | Khoản nợ được xử lý kế toán nhưng nghĩa vụ pháp lý còn. | Không đánh dấu khách hàng đã hoàn tất nghĩa vụ nếu chưa có căn cứ chấm dứt nợ. |
| Hủy trước giải ngân | Khách hàng rút yêu cầu/hợp đồng chưa giải ngân. | Hủy theo thẩm quyền; xử lý phí/giữ chỗ; không tạo dư nợ. |
| Chấm dứt sau giải ngân một phần | Dừng phần hạn mức chưa rút. | Không xóa dư nợ đã giải ngân; tiếp tục thu nợ theo nghĩa vụ còn lại. |
| Retry cùng lệnh giải ngân | Cùng mã DRAW-001 gửi lại sau timeout. | Tra cứu giao dịch gốc; chỉ một lần tăng dư nợ và một lần chuyển tiền. |
| Hai lần giải ngân độc lập | DRAW-001 và DRAW-002 được duyệt riêng, cùng số tiền. | Ghi nhận hai lần giải ngân nếu tổng trong hạn mức; hai bộ bút toán riêng. |
| Retry cùng khoản thu nợ | Cùng mã REPAY-001 được gửi lại. | Chỉ một lần ghi nợ tài khoản và một lần giảm nghĩa vụ. |
| Hai khoản trả nợ độc lập | Hai mã thanh toán riêng, có hai khoản tiền thực nhận. | Phân bổ từng khoản; không gộp hoặc bỏ sót. |
| Timeout một phía | Tài khoản đã ghi nợ nhưng khoản vay chưa cập nhật hoặc ngược lại. | Giữ trạng thái chưa rõ; tra soát mã gốc; không tạo giao dịch thay thế. |
| Tải cao ngày đến hạn | Nhiều khoản vay và kỳ thu nợ cùng xử lý. | Dư nợ, lãi, phí và số dư chính xác; p95/p99 trong ngưỡng; không ghi nhận trùng. |
| Đối soát cuối ngày | Có giải ngân, thu nợ, quá hạn, cơ cấu và tất toán. | Khớp từng mã với dòng tiền, bút toán, dư nợ, lịch trả và trạng thái; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng phân biệt được hồ sơ đề nghị, quyết định cấp tín dụng, hợp đồng, hạn mức chưa rút, dư nợ đã giải ngân và từng kỳ trả nợ; mọi chuyển trạng thái đều có sự kiện, điều kiện và thẩm quyền phù hợp; bút toán phản ánh đúng tiền thực tế; retry không tạo giải ngân/thu nợ lần hai; và khoản vay chỉ được đóng khi toàn bộ nghĩa vụ trong phạm vi đã xác định được xử lý.
