# Yêu cầu về độ trễ khi chuyển tiền hoặc kiểm tra số dư

Khi lượng giao dịch tăng cao, ngân hàng phải giữ được hai kết quả cốt lõi: khách hàng nhận phản hồi đúng thời hạn và số dư luôn phản ánh đúng các nghĩa vụ tiền đã phát sinh. Một màn hình trả lời nhanh nhưng hiển thị số dư cũ có thể khiến khách hàng chi tiêu vượt số tiền khả dụng. Một lệnh chuyển tiền phản hồi nhanh nhưng không xác định được đã ghi Nợ hay chưa có thể khiến khách hàng gửi lại và bị trừ tiền hai lần.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Tải giao dịch cao**. Nội dung tập trung vào yêu cầu độ trễ đối với chuyển tiền và truy vấn số dư; thời gian phản hồi theo từng trạng thái; độ mới và tính nhất quán của số dư sổ cái/số dư khả dụng; giữ chỗ và hạn mức khi nhiều lệnh đến đồng thời; quyền phê duyệt; xử lý timeout, retry và giao dịch chưa rõ kết quả; cùng cách đối soát khi tải tăng. Không lấy thời gian phản hồi của ngân hàng làm thời gian settlement của toàn tuyến thanh toán.

Các ngưỡng P95/P99 trong ví dụ là mục tiêu minh họa để xây dựng SLA và tiêu chí nghiệm thu. Ngân hàng phải hiệu chỉnh theo sản phẩm, kênh, tải dự báo, hợp đồng tuyến thanh toán và khả năng vận hành thực tế. Điều kiện quan trọng là đo ở tải đỉnh, đo đúng điểm bắt đầu/kết thúc và không loại các yêu cầu chậm hoặc thất bại khỏi báo cáo.

## 1. Độ trễ trong nghiệp vụ ngân hàng là gì?

Độ trễ là khoảng thời gian từ một sự kiện nghiệp vụ được xác định đến khi ngân hàng hoàn tất một kết quả nghiệp vụ có thể sử dụng được. Với chuyển tiền và kiểm tra số dư, cần đo riêng từng chặng.

### Chuyển tiền

- Thời điểm kênh nhận được yêu cầu.
- Thời điểm ngân hàng kiểm tra dữ liệu, tài khoản và quyền.
- Thời điểm hoàn tất xác thực và kiểm tra rủi ro.
- Thời điểm giữ chỗ tiền và hạn mức.
- Thời điểm ngân hàng trả kết quả accepted/rejected/pending.
- Thời điểm ghi Nợ/ghi Có vào sổ cái.
- Thời điểm gửi lệnh ra tuyến thanh toán.
- Thời điểm nhận xác nhận settlement hoặc kết quả cuối.

### Kiểm tra số dư

- Thời điểm khách hàng yêu cầu xem số dư.
- Thời điểm ngân hàng xác định tài khoản và quyền truy vấn.
- Thời điểm lấy số dư sổ cái và các khoản giữ chỗ/phong tỏa.
- Thời điểm tính số dư khả dụng.
- Thời điểm trả kết quả cùng dấu thời gian dữ liệu.

Một yêu cầu truy vấn số dư chỉ được coi là hoàn tất khi trả đúng loại số dư mà khách hàng yêu cầu, đúng đồng tiền và đủ thông tin về thời điểm dữ liệu. Một lệnh chuyển tiền chỉ được coi là có kết quả nghiệp vụ khi ngân hàng xác định rõ lệnh đã được chấp nhận, từ chối hay còn đang xử lý.

## 2. Phân biệt thời gian phản hồi và thời gian hoàn tất giao dịch

Đây là khác biệt cần thể hiện rõ trên màn hình, API và báo cáo vận hành.

| Chỉ tiêu | Ý nghĩa | Ví dụ |
|---|---|---|
| Response time | Thời gian ngân hàng trả phản hồi cho yêu cầu | Trả mã accepted trong 1,5 giây |
| Processing time | Thời gian xử lý một hoặc nhiều bước nghiệp vụ bên trong | Kiểm tra quyền, số dư và giữ chỗ |
| Posting time | Thời gian bút toán được ghi vào sổ cái | Ghi Nợ tài khoản nguồn |
| Dispatch time | Thời gian lệnh được gửi sang tuyến thanh toán | Gửi lệnh liên ngân hàng |
| Settlement time | Thời gian nghĩa vụ thanh toán được quyết toán | Hệ thống thanh toán xác nhận |
| Beneficiary credit time | Thời gian tài khoản người nhận được ghi Có | Ngân hàng nhận hoàn tất ghi Có |

Ví dụ ngân hàng trả phản hồi “Đã tiếp nhận, đang xử lý” sau 1 giây. Điều đó chứng minh kênh đã nhận yêu cầu, không chứng minh tiền đã đến người thụ hưởng. Nếu trả “Thành công”, ngân hàng phải định nghĩa rõ thành công là đã ghi Nợ, đã gửi đi, đã settlement hay người nhận đã được ghi Có.

Không gộp các mốc này vào một SLA duy nhất. SLA phản hồi của ngân hàng chuyển có thể nằm trong quyền kiểm soát của ngân hàng, còn thời gian settlement phụ thuộc hệ thống thanh toán và ngân hàng nhận.

## 3. Định nghĩa P50, P95, P99 và thời gian tối đa

Độ trễ trung bình không đủ để đánh giá trải nghiệm ở tải cao vì một nhóm nhỏ yêu cầu có thể chậm rất lâu.

| Chỉ số | Cách hiểu | Ý nghĩa nghiệp vụ |
|---|---|---|
| P50 | 50% yêu cầu hoàn tất trong hoặc nhanh hơn mức này | Trải nghiệm điển hình |
| P95 | 95% yêu cầu hoàn tất trong hoặc nhanh hơn mức này | Cam kết cho phần lớn khách hàng |
| P99 | 99% yêu cầu hoàn tất trong hoặc nhanh hơn mức này | Kiểm soát nhóm yêu cầu chậm |
| P99.9 | 99,9% yêu cầu hoàn tất trong hoặc nhanh hơn mức này | Theo dõi đuôi chậm khi quy mô lớn |
| Maximum | Yêu cầu chậm nhất trong kỳ đo | Phát hiện sự cố cá biệt, không thay thế percentile |

Ví dụ P95 bằng 2 giây nghĩa là ít nhất 95 trong 100 yêu cầu có thời gian không quá 2 giây trong tập đo. Không được chỉ báo cáo trung bình 300 ms nếu 5% yêu cầu còn lại mất 15 giây.

Khi nghiệm thu, cần báo P50/P95/P99, số lượng yêu cầu, tỷ lệ timeout, tỷ lệ lỗi và khoảng thời gian đo. Phân nhóm theo kênh, loại giao dịch, giờ cao điểm và kết quả accepted/rejected/pending để không che khuất nhóm có độ trễ cao.

## 4. SLA độ trễ minh họa cho chuyển tiền và truy vấn số dư

Bảng sau là ví dụ mục tiêu nội bộ để thảo luận và nghiệm thu. Đây không phải chuẩn bắt buộc chung cho mọi ngân hàng.

| Nghiệp vụ | Điểm bắt đầu đo | Điểm kết thúc đo | Mục tiêu minh họa tại tải đỉnh |
|---|---|---|---|
| Truy vấn số dư tài khoản nội bộ | Ngân hàng nhận đủ yêu cầu hợp lệ | Trả số dư sổ cái/khả dụng và thời điểm dữ liệu | P95 ≤ 1 giây; P99 ≤ 2 giây |
| Tra cứu chi tiết hold | Nhận yêu cầu tra cứu | Trả danh sách hold còn hiệu lực | P95 ≤ 1 giây; P99 ≤ 2 giây |
| Chuyển tiền nội bộ | Nhận đủ lệnh hợp lệ | Trả accepted/rejected/pending rõ ràng | P95 ≤ 2 giây; P99 ≤ 5 giây |
| Tiếp nhận lệnh liên ngân hàng | Nhận đủ lệnh hợp lệ | Trả mã tiếp nhận và trạng thái xử lý | P95 ≤ 2 giây; P99 ≤ 5 giây |
| Truy vấn trạng thái giao dịch | Nhận mã tham chiếu hợp lệ | Trả trạng thái mới nhất đã biết | P95 ≤ 1 giây; P99 ≤ 2 giây |
| Cập nhật số dư khả dụng sau hold | Hold được chấp nhận | Truy vấn tiếp theo phản ánh hold | P95 ≤ 500 ms; P99 ≤ 1 giây |
| Cập nhật số dư sau posting | Journal được ghi sổ | Truy vấn phản ánh posting | P95 ≤ 1 giây; P99 ≤ 2 giây |

Thời gian từ accepted đến settlement, hoặc từ accepted đến ghi Có tại ngân hàng nhận, phải có SLA riêng theo tuyến. Không lấy mục tiêu 2 giây của phản hồi tiếp nhận để cam kết tiền liên ngân hàng đến nơi trong 2 giây.

## 5. Điểm bắt đầu và kết thúc phép đo

Mỗi SLA cần quy định rõ điểm bắt đầu và kết thúc để các bên không đo những khoảng thời gian khác nhau.

### Điểm bắt đầu

- Dùng thời điểm ngân hàng/kênh nhận được yêu cầu để đo phản hồi tiếp nhận; với SLA quyết định nghiệp vụ, ghi thêm mốc nhận đủ dữ liệu/hợp lệ. Không dùng thời gian người dùng mở màn hình.
- Với file lô, xác định đo từ khi nhận file hay từ khi từng dòng được giải mã và đủ dữ liệu.
- Với lệnh cần nhiều chữ ký, phân biệt thời điểm nhận lệnh đầu tiên và thời điểm hoàn tất chữ ký cuối.
- Ghi nhận thời điểm theo đồng hồ nghiệp vụ và múi giờ được quy định.

### Điểm kết thúc

- Truy vấn số dư: khi trả đủ số dư được yêu cầu và dấu thời gian dữ liệu.
- Chuyển tiền: khi trả một trạng thái nghiệp vụ rõ ràng, không phải khi chỉ gửi được thông báo chung.
- Hold: khi số dư khả dụng đã phản ánh khoản giữ chỗ.
- Posting: khi journal có hiệu lực và số dư được cập nhật.
- Settlement: khi có xác nhận hợp lệ từ tuyến thanh toán.

Yêu cầu bị từ chối do thiếu dữ liệu vẫn phải được đo từ received time trong chỉ tiêu phản hồi tiếp nhận. Nếu đo SLA xử lý lệnh hợp lệ, tách tập đo bắt đầu từ complete/valid time. Không loại timeout, lỗi hoặc giao dịch bị từ chối khỏi mẫu đo để làm đẹp SLA.

## 6. Xác định tải giao dịch cao

Tải cao phải được mô tả bằng số liệu nghiệp vụ, không chỉ bằng nhận định “nhiều giao dịch”.

Các chiều cần xác định:

- Số lệnh chuyển tiền mỗi giây và mỗi phút.
- Số truy vấn số dư mỗi giây.
- Số khách hàng đồng thời sử dụng kênh.
- Số giao dịch trên cùng một tài khoản trong một khoảng thời gian.
- Tỷ lệ giao dịch nội bộ, liên ngân hàng, thanh toán hóa đơn và chuyển quốc tế.
- Tỷ lệ lệnh có xác thực tăng cường hoặc phê duyệt nhiều cấp.
- Tỷ lệ timeout, retry và tra cứu trạng thái.
- Số dòng trong file payroll/nhà cung cấp.
- Tải theo giờ, ngày trả lương, ngày đáo hạn, ngày lễ và cuối kỳ.

### Các mức tải cần kiểm tra

| Mức | Mục đích | Câu hỏi |
|---|---|---|
| Tải bình thường | Xác lập trải nghiệm thường ngày | SLA hiện tại có đạt không? |
| Tải cao dự kiến | Kiểm tra giờ cao điểm | SLA có giữ được khi nhu cầu tăng? |
| Tải đỉnh theo mùa vụ | Kiểm tra ngày trả lương/đáo hạn | Có nghẽn ở một nhóm nghiệp vụ không? |
| Burst ngắn | Kiểm tra nhiều lệnh đến đồng thời | Số dư và hạn mức có được giữ đúng không? |
| Tải kéo dài | Kiểm tra vận hành liên tục | Hàng đợi có tăng không, có giao dịch bị treo không? |
| Tải phục hồi | Kiểm tra sau gián đoạn | Lệnh chờ có được xử lý đúng một lần không? |

Nên xác định tải mục tiêu từ số liệu sử dụng và dự báo kinh doanh. Có thể thử ở mức cao hơn dự báo để tạo biên an toàn, nhưng phải công bố rõ đây là kịch bản kiểm tra, không phải số lượng giao dịch thực tế.

## 7. Chỉ tiêu throughput, concurrency và backlog

Độ trễ cần được đánh giá cùng khả năng xử lý khối lượng.

| Chỉ tiêu | Ý nghĩa | Cách diễn giải |
|---|---|---|
| TPS | Số giao dịch xử lý mỗi giây | Khả năng xử lý lệnh theo loại nghiệp vụ |
| Requests per second | Số yêu cầu/giây | Bao gồm cả truy vấn, retry và tra cứu trạng thái |
| Concurrency | Số yêu cầu đang được xử lý đồng thời | Quan trọng với nhiều lệnh cùng tài khoản |
| Queue depth | Số yêu cầu đang chờ xử lý | Hàng đợi tăng kéo dài có thể làm SLA trượt |
| Oldest item age | Tuổi của yêu cầu chờ lâu nhất | Phát hiện giao dịch bị treo |
| Completion rate | Tỷ lệ yêu cầu có kết quả cuối trong khoảng đo | Đánh giá khả năng giải phóng hàng đợi |
| Retry rate | Tỷ lệ yêu cầu được gửi lại | Có thể báo hiệu phản hồi chậm hoặc timeout |

Không cộng số truy vấn số dư và số lệnh chuyển tiền thành một chỉ số throughput duy nhất nếu hai loại có mức ưu tiên, tác động và thời gian xử lý khác nhau.

## 8. Yêu cầu độ trễ khi kiểm tra số dư

Truy vấn số dư thường là thao tác đọc, nhưng kết quả phải phản ánh đúng trạng thái tài chính tại thời điểm được công bố.

Thông tin trả về tối thiểu:

- Số dư sổ cái.
- Tổng tiền đang giữ chỗ.
- Khoản phong tỏa hoặc hạn chế hợp lệ.
- Số dư khả dụng.
- Hạn mức thấu chi khả dụng nếu sản phẩm có áp dụng.
- Đồng tiền tài khoản.
- Thời điểm dữ liệu được cập nhật hoặc thời điểm chốt số dư.
- Trạng thái tài khoản nếu trạng thái ảnh hưởng đến quyền giao dịch.

Không chỉ trả một số dư tổng mà không cho biết đó là số dư sổ cái hay số dư khả dụng. Khách hàng có thể hiểu nhầm tiền đang giữ chỗ là tiền có thể sử dụng.

### Ví dụ

Tài khoản có:

- Số dư sổ cái: 100 triệu VND.
- Hold giao dịch đang chờ: 30 triệu VND.
- Phong tỏa hợp lệ: 10 triệu VND.
- Hạn mức thấu chi khả dụng: 0.

Số dư khả dụng là:

\[
100-30-10=60\text{ triệu VND}
\]

Truy vấn phải trả số dư sổ cái 100 triệu và số dư khả dụng 60 triệu. Không được trả 100 triệu như số tiền có thể chuyển.

## 9. Độ mới của dữ liệu số dư (freshness)

Độ mới là khoảng thời gian từ khi sự kiện tài chính có hiệu lực đến khi sự kiện đó được phản ánh trong kết quả truy vấn.

Các sự kiện cần phản ánh:

- Hold mới được tạo.
- Hold được giải phóng.
- Giao dịch được ghi Nợ/ghi Có.
- Phong tỏa được áp dụng hoặc gỡ bỏ.
- Giao dịch return hoặc reversal được xác nhận.
- Hạn mức thay đổi hoặc được reset theo chu kỳ.

### Quy tắc nghiệp vụ

- Sau khi hold thành công, truy vấn số dư khả dụng tiếp theo phải phản ánh khoản hold.
- Sau khi hold được giải phóng, số dư khả dụng phải tăng đúng số tiền được giải phóng.
- Sau posting, số dư sổ cái và khả dụng phải phản ánh journal theo đúng quy tắc, không vừa trừ hold vừa trừ posting hai lần.
- Nếu dữ liệu truy vấn chưa cập nhật, ngân hàng phải hiển thị thời điểm dữ liệu hoặc trạng thái đang cập nhật theo chính sách.
- Không hiển thị số dư cũ như số dư mới nhất nếu ngân hàng biết dữ liệu đã trễ.

Mục tiêu freshness cần được đo riêng với response time. Truy vấn trả lời trong 100 ms nhưng lấy dữ liệu cũ 10 giây không đạt yêu cầu nếu khách hàng cần số dư khả dụng để quyết định chuyển tiền ngay.

## 10. Nhất quán giữa truy vấn số dư và chuyển tiền

Khách hàng có thể mở hai màn hình hoặc gửi lệnh từ hai kênh cùng lúc. Truy vấn số dư và kiểm tra tiền khi chuyển khoản phải dùng cùng một trạng thái tài chính có hiệu lực.

### Quy tắc

- Số dư khả dụng hiển thị phải được tính theo cùng định nghĩa với số dư dùng để kiểm tra lệnh.
- Hold thành công phải được phản ánh trước khi ngân hàng trả kết quả đã giữ tiền.
- Một giao dịch đã ghi Nợ không được tiếp tục bị trừ như một hold độc lập.
- Phong tỏa và hạn chế tài khoản phải được tính trong kiểm tra số dư.
- Không cho phép hai lệnh cùng sử dụng một phần số dư chưa được giữ chỗ.

Nếu một truy vấn được thực hiện đồng thời với lệnh chuyển, kết quả truy vấn phải có thời điểm dữ liệu hoặc quy tắc thứ tự đủ rõ để giải thích vì sao số dư trước và sau lệnh khác nhau.

## 11. Yêu cầu độ trễ khi chuyển tiền

Chuyển tiền cần kiểm tra nhiều điều kiện hơn truy vấn số dư. SLA phản hồi phải bao gồm các bước nghiệp vụ mà ngân hàng cam kết hoàn tất trước khi trả accepted/rejected.

Các bước nghiệp vụ có thể gồm:

1. Tiếp nhận và kiểm tra đủ trường dữ liệu.
2. Kiểm tra trạng thái tài khoản nguồn và quyền người thực hiện.
3. Kiểm tra người thụ hưởng và thông tin tuyến.
4. Kiểm tra xác thực và phê duyệt.
5. Kiểm tra số dư khả dụng và hạn mức.
6. Kiểm tra rủi ro/gian lận theo chính sách.
7. Giữ chỗ số tiền và hạn mức.
8. Tạo mã tham chiếu và trạng thái giao dịch.
9. Trả kết quả rõ ràng cho kênh.

Không trả accepted trước khi ngân hàng đã bảo đảm các điều kiện bắt buộc và giữ chỗ tiền/hạn mức thành công nếu sản phẩm yêu cầu hold tại thời điểm chấp nhận.

### Nội dung phản hồi

Phản hồi cần nêu:

- Mã giao dịch hoặc mã yêu cầu có thể tra cứu.
- Trạng thái: accepted, rejected hoặc pending.
- Số tiền và đồng tiền.
- Tài khoản nguồn ở mức hiển thị được phép.
- Thời điểm tiếp nhận/chấp nhận.
- Thông tin phí nếu đã xác định.
- Hướng dẫn tra cứu tiếp theo nếu kết quả chưa cuối.

Không trả “thành công” chung chung khi mới chỉ tiếp nhận lệnh.

## 12. Trạng thái chuyển tiền và cam kết phản hồi

Trạng thái phải phản ánh đúng hiệu ứng tài chính.

| Trạng thái | Ý nghĩa | Có thể thông báo cho khách hàng |
|---|---|---|
| Received | Ngân hàng đã nhận yêu cầu | Đã tiếp nhận |
| Validating | Đang kiểm tra dữ liệu/điều kiện | Đang kiểm tra |
| Awaiting authorization | Chờ xác thực/phê duyệt | Chờ phê duyệt |
| Pending review | Đang rà soát bổ sung | Đang xử lý thêm |
| Reserved | Đã giữ chỗ tiền/hạn mức | Đã giữ tiền cho lệnh |
| Accepted | Ngân hàng chấp nhận xử lý theo quy tắc sản phẩm | Đã chấp nhận lệnh |
| Posted | Bút toán đã ghi sổ | Đã ghi Nợ/ghi nhận |
| Sent | Đã gửi sang tuyến thanh toán | Đã gửi đi |
| Settled | Nghĩa vụ thanh toán đã được quyết toán | Đã thanh toán |
| Credited | Người thụ hưởng được ghi Có theo xác nhận | Người nhận đã được ghi Có |
| Rejected | Lệnh bị từ chối | Không thực hiện |
| Pending/Unknown | Chưa xác định được kết quả cuối | Đang xác minh kết quả |
| Returned/Reversed | Tiền đã được trả lại/đảo theo căn cứ | Đã hoàn trả/đảo |

Trạng thái accepted, posted, sent, settled và credited không được dùng thay thế cho nhau. Câu chữ hiển thị phải khớp trạng thái thật.

## 13. Giữ chỗ tiền và hạn mức khi nhiều lệnh đến đồng thời

Ở tải cao, nhiều lệnh có thể cùng kiểm tra một số dư. Nếu mỗi lệnh nhìn thấy cùng một số dư ban đầu rồi cùng được chấp nhận, tài khoản có thể bị chi vượt số dư.

### Ví dụ

Tài khoản có:

- Số dư sổ cái: 100 triệu VND.
- Hold cũ còn hiệu lực: 10 triệu VND.
- Số dư khả dụng: 90 triệu VND.

Hai lệnh độc lập đến gần như đồng thời:

- PAY-101: 60 triệu VND.
- PAY-102: 40 triệu VND.

Nếu PAY-101 giữ chỗ trước, số dư khả dụng còn 30 triệu và PAY-102 không đủ tiền. Nếu PAY-102 giữ chỗ trước, số dư khả dụng còn 50 triệu và PAY-101 không đủ tiền. Không được chấp nhận cả hai vì tổng 100 triệu lớn hơn số dư khả dụng 90 triệu.

### Quy tắc nghiệp vụ

- Kiểm tra và giữ chỗ phải được coi là một quyết định nguyên tử đối với tài khoản.
- Lệnh được giữ chỗ trước làm giảm khả dụng cho các lệnh sau.
- Thứ tự chấp nhận phải có thể truy vết.
- Hold phải gắn với đúng mã giao dịch.
- Hold chuyển thành posting không được trừ hai lần.
- Khi lệnh bị từ chối/hủy hợp lệ, chỉ giải phóng đúng hold của lệnh đó.

## 14. Công thức số dư và cách tránh trừ tiền hai lần

Với tài khoản thanh toán thông thường:

\[
\text{Số dư khả dụng}
=\text{Số dư sổ cái}
-\text{Hold còn hiệu lực}
-\text{Phong tỏa hợp lệ}
\]

Nếu sản phẩm có thấu chi:

\[
\text{Khả dụng gồm thấu chi}
=\text{Số dư khả dụng}
+\text{Hạn mức thấu chi còn được sử dụng}
\]

Không trừ một khoản pending debit thêm lần nữa nếu khoản đó đã được thể hiện bằng hold. Khi posting hoàn tất, ngân hàng phải chuyển trạng thái hold sang đã sử dụng/đã giải phóng theo quy tắc để số dư khả dụng không bị giảm hai lần.

### Ví dụ chuyển từ hold sang posting

Trước giao dịch:

- Số dư sổ cái: 100 triệu.
- Hold cũ: 10 triệu.
- Số dư khả dụng: 90 triệu.

Lệnh mới 60 triệu được giữ chỗ:

- Số dư sổ cái vẫn 100 triệu.
- Tổng hold là 70 triệu.
- Số dư khả dụng còn 30 triệu.

Khi lệnh được ghi Nợ 60 triệu:

- Số dư sổ cái còn 40 triệu.
- Hold của lệnh 60 triệu được giải phóng khỏi phần đang giữ.
- Hold cũ 10 triệu còn hiệu lực.
- Số dư khả dụng vẫn là 30 triệu.

Số dư khả dụng không được giảm từ 30 triệu xuống 0 chỉ vì hệ thống vừa ghi Nợ vừa tiếp tục trừ hold 60 triệu.

## 15. Quyền phê duyệt và thời gian chờ chữ ký

Với tài khoản doanh nghiệp, thời gian xử lý có thể phụ thuộc người lập, người duyệt và ma trận chữ ký.

Ngân hàng cần đo riêng:

- Thời gian ngân hàng tiếp nhận lệnh.
- Thời gian khách hàng hoàn tất các chữ ký.
- Thời gian ngân hàng kiểm tra quyền và chữ ký.
- Thời gian phê duyệt nội bộ nếu cần.
- Thời gian từ phê duyệt cuối đến accepted.

SLA phản hồi của ngân hàng không nên tính cả thời gian khách hàng chưa ký nếu hợp đồng định nghĩa điểm bắt đầu sau khi nhận đủ lệnh. Tuy nhiên, kênh cần hiển thị rõ lệnh đang chờ ai và thời hạn hiệu lực.

Không bỏ qua maker-checker hoặc giảm số chữ ký chỉ để đạt SLA khi tải cao. Nếu lệnh chưa đủ phê duyệt, trạng thái phải là awaiting authorization; chưa được coi là accepted hoặc ghi Nợ.

## 16. Kiểm tra rủi ro và rà soát bổ sung trong giờ cao điểm

Tải cao không làm mất hiệu lực của kiểm tra rủi ro, xác thực hoặc hạn chế tài khoản.

Các yêu cầu:

- Giao dịch thuộc diện rà soát phải chuyển sang pending review có mã và lý do.
- Hold tiền/hạn mức phải được giữ đúng nếu chính sách yêu cầu.
- Chuyên viên phải có thời hạn nhận và xử lý hồ sơ.
- Không tự động giải phóng giao dịch chỉ vì hàng đợi tăng.
- Không trả trạng thái completed khi còn chờ kết quả kiểm tra bắt buộc.
- Giao dịch không thuộc diện rà soát vẫn phải được xử lý trong SLA bình thường.

Khi dịch vụ rà soát chậm, ngân hàng cần quy định rõ loại giao dịch nào được tiếp tục, loại nào phải pending/reject theo chính sách. Không được bỏ kiểm soát hoặc hạ chuẩn xác thực một cách ngầm định.

## 17. Retry một lệnh bị gửi lại và hai lệnh hợp lệ độc lập

Khi tải cao, timeout có thể khiến khách hàng nhấn gửi lại. Cần phân biệt retry cùng lệnh với một chỉ thị mới.

### Một lệnh bị gửi lại

Khách hàng tạo PAY-001 chuyển 60 triệu VND. Ngân hàng đã giữ chỗ và ghi Nợ, nhưng phản hồi bị timeout. Kênh gửi lại cùng mã lệnh:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | PAY-001 | PAY-001 |
| Khóa chống gửi trùng | IDEM-PAY-001 | IDEM-PAY-001 |
| Request ID | REQ-01 | REQ-02 |
| Tài khoản nguồn/đích | ACC-01/ACC-02 | ACC-01/ACC-02 |
| Số tiền | 60 triệu | 60 triệu |
| Hold | Một lần 60 triệu | 0 bổ sung |
| Ghi Nợ | Một lần 60 triệu | 0 bổ sung |
| Hạn mức | Tiêu thụ một lần | 0 bổ sung |

Lần gửi lại phải trả trạng thái của PAY-001. Không tạo lệnh mới, không giữ chỗ thêm và không ghi Nợ thêm.

### Hai lệnh độc lập hợp lệ

Khách hàng tạo PAY-101 chuyển 60 triệu cho bên A và PAY-102 chuyển 40 triệu cho bên B. Hai lệnh có chỉ thị và mã nghiệp vụ riêng. Đây là hai giao dịch phải được kiểm tra riêng và cộng dồn trên số dư/hạn mức, dù đến cùng lúc và cùng tài khoản nguồn.

Request ID khác nhau không tự chứng minh hai lệnh độc lập; số tiền giống nhau cũng không tự chứng minh retry. Phải dựa vào mã lệnh gốc, khóa chống gửi trùng, chỉ thị khách hàng và tham chiếu giao dịch.

## 18. Timeout và giao dịch chưa rõ kết quả

Timeout chỉ nói rằng kênh chưa nhận được phản hồi trong thời hạn. Timeout không chứng minh lệnh chưa được xử lý.

### Quy trình xử lý

1. Giữ mã lệnh nghiệp vụ và khóa chống gửi trùng ban đầu.
2. Tra cứu trạng thái theo mã lệnh gốc.
3. Kiểm tra số dư sổ cái, hold và hạn mức.
4. Kiểm tra journal ghi Nợ/ghi Có.
5. Kiểm tra trạng thái gửi đi và tham chiếu tuyến thanh toán.
6. Nếu đã accepted/posted/sent, trả trạng thái gốc; không tạo lệnh mới.
7. Nếu chưa có hiệu ứng tài chính, tiếp tục xử lý hoặc từ chối lệnh gốc theo trạng thái.
8. Nếu đã gửi đi nhưng chưa có kết quả, chuyển pending/unknown và mở tra soát.
9. Khi nhận kết quả cuối, cập nhật trạng thái, số dư và hạn mức đúng một lần.

### Nội dung khách hàng cần thấy

- Mã tham chiếu để tra cứu.
- Trạng thái chưa rõ kết quả.
- Thông tin có thể sử dụng để kiểm tra lại.
- Hướng dẫn không tạo một lệnh thanh toán mới khi lệnh cũ chưa rõ kết quả.
- Thời gian dự kiến cập nhật tiếp theo theo SLA.

Không tự động giải phóng hold chỉ vì timeout nếu lệnh có thể đã ghi Nợ hoặc đã rời ngân hàng.

## 19. Tác động của độ trễ đến số dư và hạn mức

Khi phản hồi chậm, khách hàng có thể gửi nhiều lệnh hoặc kiểm tra số dư liên tục. Ngân hàng phải giữ tính đúng của số dư trong toàn bộ thời gian chờ.

| Sự kiện | Tác động số dư | Tác động hạn mức |
|---|---|---|
| Lệnh được nhận nhưng chưa giữ chỗ | Chưa giảm khả dụng trừ khi chính sách có hold | Chưa tiêu thụ hoặc chưa giữ |
| Hold được xác nhận | Giảm khả dụng | Giảm hạn mức còn khả dụng |
| Lệnh được ghi Nợ | Giảm số dư sổ cái; hold tương ứng không còn bị trừ thêm | Chuyển hold sang đã sử dụng |
| Lệnh bị từ chối trước ghi Nợ | Giải phóng hold | Trả lại hạn mức đã giữ |
| Timeout chưa rõ | Giữ trạng thái và hold theo quy tắc | Không tự giải phóng |
| Return được xác nhận | Ghi Có/đảo theo tiền thực nhận | Khôi phục theo chính sách |
| Retry cùng lệnh | Không phát sinh thêm tác động | Không tiêu thụ thêm |
| Hai lệnh độc lập | Mỗi lệnh có hold/posting riêng | Cộng dồn riêng |

Hạn mức ngày reset không làm mất hold còn hiệu lực. Ngân hàng phải xác định hold thuộc bucket ngày nào, có mang sang ngày kế tiếp không và cách ghi nhận khi posting diễn ra sau ngày tạo lệnh.

## 20. Trải nghiệm khách hàng khi truy vấn số dư chậm

Khi truy vấn chậm hoặc dữ liệu chưa cập nhật, thông báo cần trung thực và hữu ích.

### Trạng thái phù hợp

- Số dư được cập nhật tại thời điểm cụ thể.
- Đang cập nhật giao dịch mới nhất.
- Không thể lấy số dư mới nhất; vui lòng thử lại sau.
- Tài khoản đang bị hạn chế truy vấn/giao dịch theo trạng thái hợp lệ.

### Yêu cầu

- Không hiển thị số dư cũ như dữ liệu thời gian thực.
- Hiển thị thời điểm dữ liệu nếu có độ trễ đáng kể.
- Không yêu cầu khách hàng gửi lệnh chuyển tiền để kiểm tra số dư.
- Không tự làm mới liên tục gây thêm tải không cần thiết.
- Không hiển thị số dư khả dụng cao hơn số tiền thực sự có thể sử dụng.
- Nếu một khoản hold đang chờ, thông tin phải giải thích được vì sao số dư khả dụng thấp hơn sổ cái.

## 21. Xử lý suy giảm dịch vụ khi tải vượt năng lực

Ngân hàng cần có chính sách nghiệp vụ khi không thể duy trì SLA bình thường.

| Tình huống | Hành vi cần quy định |
|---|---|
| Truy vấn số dư chậm | Trả dữ liệu có dấu thời gian hoặc thông báo không lấy được dữ liệu mới |
| Dịch vụ giữ chỗ chậm | Không trả accepted nếu chưa giữ chỗ thành công khi sản phẩm yêu cầu |
| Tuyến thanh toán chậm | Trả pending/unknown với mã tham chiếu, không khẳng định hoàn tất |
| Kiểm tra rủi ro không khả dụng | Áp dụng chính sách an toàn đã duyệt; không bỏ kiểm soát |
| Kênh quá tải | Giới hạn tiếp nhận theo chính sách và thông báo rõ |
| Hàng đợi tăng | Ưu tiên theo quy tắc đã công bố, cảnh báo giao dịch gần quá SLA |
| Dịch vụ phục hồi | Tra cứu trạng thái và xử lý lệnh gốc, không phát lại như giao dịch mới |

Không chuyển tất cả lỗi thành “giao dịch thất bại” nếu ngân hàng chưa xác định lệnh có được xử lý hay chưa. Trạng thái unknown phải có quy trình tra cứu và đối soát.

## 22. Ưu tiên xử lý và bảo vệ công bằng giữa các nhóm giao dịch

Khi nguồn lực xử lý có hạn, ngân hàng có thể đặt ưu tiên theo sản phẩm, tuyến, thời hạn hoặc mức độ ảnh hưởng. Quy tắc phải minh bạch trong vận hành và không làm thay đổi quyền lợi khách hàng trái hợp đồng.

Các yếu tố cân nhắc:

- Giao dịch đã accepted và đang chờ settlement.
- Giao dịch có cut-off gần nhất.
- Giao dịch payroll hoặc thanh toán theo lịch hợp đồng.
- Giao dịch đang có hold và gần hết thời hạn.
- Giao dịch có dấu hiệu rủi ro cần rà soát.
- Truy vấn số dư phục vụ quyết định tài chính tức thời.

Không để các yêu cầu retry liên tục chiếm toàn bộ năng lực xử lý. Retry phải được nhận diện và trả trạng thái gốc, không được coi như nhiều lệnh mới trong hàng đợi nghiệp vụ.

## 23. Theo dõi vận hành và cảnh báo SLA

Báo cáo vận hành phải kết hợp tốc độ, kết quả và tính đúng của tiền.

### Chỉ số theo dõi

- P50/P95/P99 response time cho truy vấn số dư.
- P50/P95/P99 response time cho accepted/rejected/pending của chuyển tiền.
- Freshness của số dư khả dụng sau hold, posting và reversal.
- TPS và concurrency theo loại giao dịch.
- Tỷ lệ timeout, rejected, pending/unknown và retry.
- Số lượng giao dịch pending quá SLA.
- Tuổi của giao dịch chưa rõ kết quả lâu nhất.
- Số lượng hold quá hạn hoặc không có chủ xử lý.
- Số lần sai lệch giữa số dư hiển thị và số dư dùng để kiểm tra lệnh.
- Số lệnh retry có hiệu ứng tài chính trùng.
- Số giao dịch độc lập bị gộp nhầm hoặc bị từ chối sai.
- Tỷ lệ settlement/return được đối soát đúng hạn.

### Cảnh báo

- P95/P99 vượt ngưỡng trong nhiều cửa sổ liên tiếp.
- Tỷ lệ timeout tăng đột ngột.
- Hàng đợi pending tăng nhưng tỷ lệ hoàn tất không tăng tương ứng.
- Số dư khả dụng không cập nhật sau hold/posting.
- Nhiều giao dịch cùng tài khoản bị kiểm tra số dư đồng thời.
- Giao dịch đã ghi Nợ nhưng trạng thái kênh vẫn unknown quá SLA.
- Một mã lệnh xuất hiện nhiều journal ghi Nợ.
- Giao dịch chưa rõ kết quả vượt tuổi khoản quy định.

## 24. Đối soát sau tải cao và sau sự cố

Sau khi tải giảm hoặc dịch vụ phục hồi, ngân hàng phải xác nhận toàn bộ lệnh có trạng thái nhất quán.

### Dữ liệu cần đối chiếu

1. Mã lệnh nghiệp vụ và khóa chống gửi trùng.
2. Request ID và lịch sử retry.
3. Tài khoản nguồn/đích và người thụ hưởng.
4. Số tiền, đồng tiền và phí.
5. Received, accepted, hold, posting, sent và settlement time.
6. Số dư sổ cái, hold và số dư khả dụng.
7. Hạn mức đã sử dụng, đang giữ và còn lại.
8. Journal ghi Nợ/ghi Có và bút toán đảo.
9. Trạng thái tuyến thanh toán/ngân hàng nhận.
10. Giao dịch pending/unknown, return và recall.
11. Giao dịch bị từ chối do quá tải.
12. Các lệnh độc lập được gửi gần nhau trên cùng tài khoản.

### Câu hỏi đối soát

- Mỗi lệnh đã có một trạng thái cuối hoặc một chủ xử lý chưa?
- Có lệnh nào đã ghi Nợ nhưng không có tham chiếu thanh toán?
- Có lệnh retry nào tạo hold hoặc journal lần hai không?
- Có hai lệnh độc lập nào bị gộp do giống số tiền/người nhận không?
- Hold đã được chuyển sang posting hoặc giải phóng đúng chưa?
- Số dư khả dụng có khớp với sổ cái và hold còn hiệu lực không?
- Hạn mức ngày có được tính đúng khi lệnh chuyển qua ngày không?
- Lệnh unknown đã được tra cứu với tuyến/ngân hàng nhận chưa?
- Có khoản return một phần cần giữ hồ sơ mở không?
- Có giao dịch pending vượt SLA cần chuyển cấp không?

Không đóng sự cố chỉ vì response time đã trở lại bình thường. Chỉ đóng khi các giao dịch chờ, số dư, hold, journal, hạn mức và trạng thái thanh toán đã được đối chiếu.

## 25. Ví dụ thiết kế SLA đầu-cuối

Giả sử ngân hàng muốn đặt mục tiêu cho chuyển tiền nội bộ và truy vấn số dư trong giờ cao điểm.

### Truy vấn số dư

| Chặng | Ngân sách minh họa |
|---|---:|
| Tiếp nhận và xác thực yêu cầu | 100 ms |
| Kiểm tra quyền truy cập | 100 ms |
| Lấy số dư sổ cái và hold | 300 ms |
| Tính số dư khả dụng | 100 ms |
| Trả kết quả và dấu thời gian | 100 ms |
| **Tổng ngân sách** | **700 ms** |

Mục tiêu có thể đặt P95 ≤ 1 giây và P99 ≤ 2 giây để có biên cho biến động tải. Nếu dữ liệu hold hoặc số dư chưa cập nhật, truy vấn không được trả kết quả cũ mà không chỉ rõ thời điểm dữ liệu.

### Chuyển tiền nội bộ

| Chặng | Ngân sách minh họa |
|---|---:|
| Tiếp nhận và kiểm tra dữ liệu | 150 ms |
| Xác thực và kiểm tra quyền | 250 ms |
| Kiểm tra rủi ro theo chính sách | 350 ms |
| Kiểm tra số dư/hạn mức và giữ chỗ | 250 ms |
| Ghi nhận mã lệnh/trạng thái | 250 ms |
| Trả kết quả cho kênh | 150 ms |
| **Tổng ngân sách** | **1.400 ms** |

Mục tiêu có thể đặt P95 ≤ 2 giây và P99 ≤ 5 giây. Ngân hàng phải đo cả lệnh pending/rejected và công bố rõ các bước bên ngoài như settlement không nằm trong SLA phản hồi này.

Ngân sách từng chặng là ví dụ để phân tích. Nếu một bước dùng hết ngân sách hoặc thường xuyên vượt ngưỡng, cần xác định tác động nghiệp vụ và điều chỉnh SLA/luồng xử lý được phê duyệt. Không cắt bỏ kiểm tra quyền, rủi ro hoặc giữ chỗ để đạt một con số thời gian.

## 26. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| PTL-003-01 | Định nghĩa SLA truy vấn số dư | Có điểm bắt đầu/kết thúc, P95/P99 và tải áp dụng |
| PTL-003-02 | Định nghĩa SLA chuyển tiền | Phân biệt phản hồi accepted/rejected/pending với settlement |
| PTL-003-03 | Đo response time | Tính từ thời điểm ngân hàng nhận yêu cầu hợp lệ đến phản hồi nghiệp vụ |
| PTL-003-04 | Đo P50/P95/P99 | Báo cáo percentile và số lượng mẫu, không chỉ trung bình |
| PTL-003-05 | Bao gồm lỗi và timeout | Không loại yêu cầu chậm/thất bại khỏi mẫu đo |
| PTL-003-06 | Tải đỉnh | SLA được kiểm tra ở tải cao dự kiến và burst đã xác định |
| PTL-003-07 | Throughput/concurrency | Có số liệu riêng cho chuyển tiền và truy vấn số dư |
| PTL-003-08 | Truy vấn số dư | Trả số dư sổ cái, hold, phong tỏa, khả dụng và đồng tiền |
| PTL-003-09 | Freshness | Có mục tiêu độ mới và dấu thời gian dữ liệu |
| PTL-003-10 | Hold mới | Truy vấn sau khi hold thành công phản ánh đúng số tiền giữ |
| PTL-003-11 | Giải phóng hold | Số dư khả dụng tăng đúng một lần khi hold được giải phóng |
| PTL-003-12 | Posting | Số dư phản ánh journal và không trừ hold thêm lần nữa |
| PTL-003-13 | Nhất quán số dư | Số dư hiển thị và số dư dùng kiểm tra chuyển tiền cùng định nghĩa |
| PTL-003-14 | Accepted transfer | Chỉ trả accepted khi điều kiện và hold bắt buộc đã thành công |
| PTL-003-15 | Trạng thái chuyển tiền | Phân biệt received, accepted, posted, sent, settled và credited |
| PTL-003-16 | Hai lệnh đồng thời | Không cho tổng hold vượt số dư khả dụng/hạn mức |
| PTL-003-17 | Hạn mức | Kiểm tra và giữ hạn mức theo đúng CIF/tài khoản/kênh/chu kỳ |
| PTL-003-18 | Quyền phê duyệt | Không bỏ maker-checker/chữ ký vì tải cao |
| PTL-003-19 | Rà soát rủi ro | Giao dịch pending review có trạng thái, hold và SLA riêng |
| PTL-003-20 | Retry cùng lệnh | Không tạo hold, ghi Nợ, phí hoặc tiêu thụ hạn mức lần hai |
| PTL-003-21 | Hai lệnh độc lập | Được nhận diện riêng và cộng dồn số dư/hạn mức |
| PTL-003-22 | Timeout chưa rõ | Tra cứu lệnh gốc trước khi tạo bất kỳ lệnh mới nào |
| PTL-003-23 | Thông báo timeout | Không báo thành công/thất bại khi chưa biết kết quả |
| PTL-003-24 | Degraded mode | Có hành vi rõ khi truy vấn, hold, rủi ro hoặc tuyến thanh toán chậm |
| PTL-003-25 | Hàng đợi pending | Có tuổi khoản, người xử lý, SLA và chuyển cấp |
| PTL-003-26 | Phục hồi sau sự cố | Xử lý lại lệnh gốc, không tạo hiệu ứng tài chính trùng |
| PTL-003-27 | Đối soát | GL, hold, hạn mức, tuyến và trạng thái giao dịch khớp |
| PTL-003-28 | Cảnh báo vận hành | Theo dõi latency, freshness, timeout, retry và backlog |
| PTL-003-29 | Dấu thời gian | Ghi được received, accepted, hold, posting và settlement |
| PTL-003-30 | Đóng sự cố tải cao | Chỉ đóng khi giao dịch chờ và số dư đã được đối soát |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — truy vấn số dư trong giờ cao điểm**

- Tài khoản có số dư sổ cái 100 triệu, hold 30 triệu, phong tỏa 10 triệu.
- Kết quả đạt: truy vấn trả sổ cái 100 triệu, khả dụng 60 triệu và dấu thời gian dữ liệu; P95/P99 nằm trong SLA.

**Tình huống 2 — chuyển tiền nội bộ đạt SLA**

- Lệnh 20 triệu đủ dữ liệu, xác thực và số dư; ngân hàng giữ chỗ thành công.
- Kết quả đạt: phản hồi accepted trong SLA; hold 20 triệu được phản ánh trong số dư khả dụng trước khi trả kết quả.

**Tình huống 3 — hai lệnh độc lập cùng tài khoản**

- Số dư khả dụng 90 triệu sau hold cũ 10 triệu; PAY-101 là 60 triệu, PAY-102 là 40 triệu đến đồng thời.
- Kết quả đạt: chỉ lệnh được giữ chỗ trước có thể được chấp nhận; tổng hold không vượt 90 triệu.

**Tình huống 4 — retry sau timeout**

- PAY-001 60 triệu đã ghi Nợ nhưng phản hồi timeout; kênh gửi lại cùng mã và khóa chống gửi trùng.
- Kết quả đạt: trả trạng thái gốc; không ghi Nợ, hold hoặc tiêu thụ hạn mức lần hai.

**Tình huống 5 — dữ liệu số dư chậm**

- Hold 30 triệu được xác nhận nhưng truy vấn tiếp theo vẫn trả số dư khả dụng trước hold.
- Kết quả đạt: hệ thống không công bố dữ liệu cũ như mới nhất; cảnh báo freshness và xử lý theo SLA.

**Tình huống 6 — tuyến thanh toán chưa có kết quả**

- Lệnh đã gửi đi nhưng ngân hàng nhận chưa phản hồi trong thời hạn.
- Kết quả đạt: trạng thái pending/unknown; hold và hồ sơ tra soát được theo dõi; không báo completed và không tạo lệnh mới.

**Tình huống 7 — posting sau hold**

- Số dư sổ cái 100 triệu, hold cũ 10 triệu; lệnh 60 triệu được giữ chỗ rồi ghi Nợ.
- Kết quả đạt: sau posting, sổ cái 40 triệu, hold cũ 10 triệu, khả dụng 30 triệu; không trừ hold 60 triệu lần nữa.

## 27. Checklist xác định yêu cầu độ trễ

Trước khi chốt SLA cho chuyển tiền hoặc truy vấn số dư, xác nhận:

1. Nghiệp vụ là truy vấn sổ cái, truy vấn khả dụng hay chuyển tiền?
2. Kênh và sản phẩm nào áp dụng?
3. Điểm bắt đầu đo là thời điểm nào?
4. Điểm kết thúc đo là phản hồi accepted/rejected/pending hay settlement?
5. SLA có tách theo P50/P95/P99 không?
6. Số lượng yêu cầu và khoảng thời gian đo là bao nhiêu?
7. Tải bình thường, tải đỉnh và burst được xác định thế nào?
8. Throughput và concurrency mục tiêu là bao nhiêu?
9. Tỷ lệ timeout/retry/pending tối đa được phép là bao nhiêu?
10. Truy vấn trả số dư sổ cái, hold, phong tỏa và khả dụng ra sao?
11. Dữ liệu số dư được phép cũ tối đa bao lâu?
12. Truy vấn có trả dấu thời gian dữ liệu không?
13. Hold mới có xuất hiện ngay trong truy vấn tiếp theo không?
14. Posting có chuyển hold đúng cách không?
15. Hai lệnh cùng tài khoản có được giữ chỗ cộng dồn không?
16. Hạn mức được giữ và tiêu thụ theo bucket nào?
17. Quyền phê duyệt có bị ảnh hưởng bởi tải cao không?
18. Rà soát rủi ro có trạng thái và SLA riêng không?
19. Timeout có giữ mã lệnh gốc và khóa chống gửi trùng không?
20. Có phân biệt retry với hai lệnh độc lập không?
21. Khi tuyến ngoài chậm, trạng thái khách hàng hiển thị thế nào?
22. Khi dịch vụ suy giảm, giao dịch nào được tiếp tục/pending/reject?
23. Hàng đợi pending có tuổi khoản và người chịu trách nhiệm không?
24. Sau phục hồi, journal, hold, hạn mức và settlement được đối soát thế nào?
25. Điều kiện nào cho phép đóng sự cố và xác nhận SLA đạt?

Yêu cầu độ trễ khi tải giao dịch cao được xác định đúng khi ngân hàng **đo đúng từng mốc nghiệp vụ, cam kết P95/P99 ở tải đỉnh, trả số dư đủ mới và chính xác, giữ chỗ/hạn mức nhất quán, đồng thời bảo đảm một lệnh chỉ tạo một hiệu ứng tài chính**. Phản hồi nhanh không đồng nghĩa settlement đã hoàn tất. Retry cùng lệnh phải trả trạng thái gốc; hai lệnh độc lập phải được kiểm tra và ghi nhận riêng. Mọi giao dịch chưa rõ kết quả phải có trạng thái, SLA, người xử lý và đối soát đến khi có kết luận.
