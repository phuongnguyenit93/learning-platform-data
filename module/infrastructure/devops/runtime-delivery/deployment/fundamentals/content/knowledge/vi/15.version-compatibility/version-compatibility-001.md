# Vì sao phiên bản cũ và mới cần cùng hoạt động trong giai đoạn chuyển tiếp

Khi cập nhật một dịch vụ đang chạy, phiên bản mới hiếm khi thay thế toàn bộ phiên bản cũ trong cùng một thời điểm. Trong rolling deployment, từng nhóm instance được thay lần lượt; trong canary, hai phiên bản cùng nhận lưu lượng; trong Blue-Green, môi trường cũ vẫn cần tồn tại để có thể chuyển traffic trở lại. Ngay cả sau khi server đã cập nhật, ứng dụng di động, worker, consumer hoặc client bên ngoài có thể tiếp tục dùng giao thức và dữ liệu cũ trong nhiều ngày hoặc nhiều tháng.

Vì vậy, các thành phần cần giao tiếp với nhau phải duy trì khả năng tương thích trong giai đoạn chuyển tiếp. Một phiên bản mới cần hiểu dữ liệu do phiên bản cũ tạo ra; phiên bản cũ có thể phải tiếp tục xử lý dữ liệu do phiên bản mới tạo ra; API và message không được thay đổi đột ngột theo cách làm hỏng thành phần chưa được cập nhật. Đây là một điều kiện thiết kế quan trọng của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**: triển khai thành công cần xét đến toàn bộ hệ thống đang cùng hoạt động, không chỉ riêng artifact mới.

## 1. Vì sao hai phiên bản cùng tồn tại?

Một hệ thống thường cập nhật theo từng phần vì cần duy trì dịch vụ trong khi thay thế workload. Ví dụ, một API có tám replica. Bộ điều phối tạo hai replica mới, chờ chúng sẵn sàng, rồi mới dừng một phần replica cũ. Trong thời gian đó, load balancer có thể gửi request đến cả phiên bản cũ và mới.

Hai phiên bản cũng có thể cùng tồn tại ở các lớp khác nhau:

- API server mới giao tiếp với mobile app chưa cập nhật.
- Worker mới và cũ cùng đọc message trong một queue.
- Một service đã nâng cấp gọi service phụ trợ vẫn chạy phiên bản trước.
- Hai nhóm ứng dụng cùng đọc và ghi một database trong lúc schema được mở rộng.
- Instance mới đọc cache hoặc session được instance cũ tạo ra.
- Blue và Green cùng truy cập dữ liệu dùng chung trước và sau cutover.

Việc cùng tồn tại có thể chỉ kéo dài vài phút trong một rollout nhỏ, nhưng cũng có thể kéo dài lâu hơn nếu client cập nhật chậm hoặc có nhiều nhóm dịch vụ độc lập. Vì vậy, không nên giả định rằng mọi thành phần đều được nâng cấp đồng thời.

## 2. Tương thích phiên bản có nghĩa là gì?

Hai phiên bản tương thích khi chúng có thể cùng tham gia một hệ thống mà vẫn trao đổi dữ liệu và thực hiện hợp đồng đã thống nhất. Tương thích có thể liên quan đến API, schema database, message, cache, session, cấu hình, giao thức mạng và hành vi nghiệp vụ.

Có thể nhìn tương thích theo hai hướng:

- **Backward compatibility (tương thích ngược):** thành phần mới vẫn làm việc được với giao diện hoặc dữ liệu được tạo theo phiên bản cũ. Ví dụ, API server mới vẫn chấp nhận request từ client cũ.
- **Forward compatibility (tương thích xuôi):** thành phần cũ có thể tiếp tục xử lý dữ liệu hoặc giao diện được tạo bởi phiên bản mới trong phạm vi đã thiết kế. Ví dụ, consumer cũ bỏ qua field mới không ảnh hưởng đến chức năng của nó.

Hai thuật ngữ này thường được dùng theo góc nhìn của sản phẩm hoặc giao thức cụ thể. Khi viết yêu cầu, cần nói rõ thành phần nào là producer, thành phần nào là consumer và phiên bản nào phải tương thích với phiên bản nào. Chỉ ghi “hỗ trợ tương thích” mà không chỉ rõ chiều tương thích dễ dẫn đến hiểu nhầm.

Một hợp đồng tương thích nên xác định:

- Thành phần và phiên bản tham gia giao tiếp.
- Cấu trúc dữ liệu và ý nghĩa của từng trường.
- Trường bắt buộc, trường tùy chọn và giá trị mặc định.
- Cách xử lý trường hoặc giá trị chưa biết.
- Quy tắc lỗi, retry và thay đổi trạng thái.
- Khoảng thời gian các phiên bản cũ còn được hỗ trợ.

## 3. Những lớp cần giữ tương thích

Tương thích không chỉ là giữ URL API cũ. Một hệ thống có thể gặp lỗi khi các phiên bản cùng tồn tại ở bất kỳ nơi nào chia sẻ hợp đồng hoặc trạng thái.

| Lớp | Ví dụ thay đổi gây mất tương thích | Rủi ro khi hai phiên bản cùng chạy |
|---|---|---|
| HTTP API | Đổi tên field, xóa endpoint, thay kiểu dữ liệu | Client cũ không gửi hoặc không đọc được dữ liệu |
| Database schema | Xóa cột, đổi kiểu hoặc thêm ràng buộc bắt buộc ngay lập tức | Mã cũ lỗi truy vấn hoặc ghi dữ liệu |
| Message/event | Đổi tên field, đổi ý nghĩa event, thêm enum không được hỗ trợ | Consumer cũ từ chối hoặc diễn giải sai message |
| Cache | Thay cấu trúc value hoặc key mà không có phiên bản | Instance cũ đọc nhầm dữ liệu mới |
| Session/token | Thay định dạng session hoặc claim bắt buộc | Người dùng bị đăng xuất hoặc request bị từ chối |
| File/config | Đổi tên trường cấu hình hoặc định dạng file | Instance cũ không khởi động được |
| Giao thức nội bộ | Thay handshake hoặc yêu cầu TLS/API không đồng nhất | Service cũ và mới không kết nối được |

Trước khi thay đổi một hợp đồng dùng chung, nhóm cần xác định tất cả producer và consumer có thể tồn tại trong giai đoạn rollout. Một thay đổi chỉ được xem là an toàn khi những thành phần còn được phép chạy đều hiểu được trạng thái dữ liệu và giao tiếp trong thời gian chuyển tiếp.

## 4. Thay đổi API theo hướng mở rộng

API thường cần hỗ trợ client cũ lâu hơn vòng đời của server. Mobile app có thể không được cập nhật ngay; một đối tác tích hợp có thể phát hành theo lịch riêng; một service nội bộ có thể chưa được triển khai cùng đợt.

Các thay đổi thường dễ giữ tương thích hơn:

- Thêm endpoint mới mà vẫn giữ endpoint cũ trong thời gian hỗ trợ.
- Thêm field tùy chọn với mặc định hợp lý.
- Thêm response metadata mà client cũ có thể bỏ qua.
- Bổ sung khả năng mới mà không đổi ý nghĩa field hiện tại.
- Cho phép client không gửi field mới và server xử lý theo hành vi mặc định.

Các thay đổi có nguy cơ phá vỡ tương thích:

- Xóa hoặc đổi tên field đang được sử dụng.
- Đổi kiểu dữ liệu, đơn vị đo hoặc ý nghĩa của field.
- Biến field tùy chọn thành bắt buộc mà client cũ chưa gửi.
- Thay cấu trúc response khiến client cũ không phân tích được.
- Thay mã lỗi hoặc trạng thái theo cách client cũ diễn giải sai.
- Xóa endpoint trước khi các consumer cũ được chuyển đổi.

Ví dụ, response cũ:

~~~json
{
  "order_id": "O-1042",
  "status": "accepted"
}
~~~

Response mới có thể bổ sung một field tùy chọn:

~~~json
{
  "order_id": "O-1042",
  "status": "accepted",
  "delivery_note": "Leave at reception"
}
~~~

Client cũ có thể tiếp tục đọc order_id và status nếu parser của nó bỏ qua field chưa biết. Tuy nhiên, không phải mọi client hoặc serializer đều tự động bỏ qua field mới; cần kiểm thử với thư viện và cấu hình thực tế. Nếu client dùng schema nghiêm ngặt, việc thêm field cũng có thể cần một phiên bản hợp đồng mới hoặc cập nhật parser trước.

Không nên tái sử dụng một field cũ với ý nghĩa mới. Nếu status trước đây biểu thị trạng thái tiếp nhận nhưng nay lại biểu thị trạng thái thanh toán, client cũ có thể hiểu sai dù kiểu dữ liệu vẫn là chuỗi.

## 5. Database schema cần tương thích trong thời gian chuyển tiếp

Database thường được dùng chung bởi nhiều replica. Khi mã cũ và mới cùng chạy, cả hai phiên bản có thể đọc và ghi cùng schema. Vì thế, thay đổi schema cần được triển khai theo thứ tự để không làm phiên bản chưa cập nhật bị lỗi.

Giả sử phiên bản mới cần cột **delivery_note** trong bảng đơn hàng. Nếu migration thêm cột rồi lập tức đặt NOT NULL mà không có default, mã cũ vẫn tạo đơn nhưng không gửi giá trị này có thể thất bại.

Một trình tự an toàn thường gồm:

1. **Expand:** thêm cột hoặc cấu trúc mới theo cách mã cũ vẫn hoạt động, chẳng hạn cho phép NULL hoặc cung cấp default phù hợp.
2. **Deploy tương thích:** phát hành mã có thể đọc dữ liệu cũ và mới; nếu cần, mã mới ghi cả định dạng cũ lẫn mới trong giai đoạn chuyển tiếp.
3. **Migrate/backfill:** cập nhật dữ liệu cũ theo lô, có giới hạn tải và theo dõi tiến độ.
4. **Chuyển sử dụng:** chuyển dần các luồng đọc và ghi sang cấu trúc mới sau khi các instance tương thích đã được triển khai.
5. **Contract:** chỉ xóa cột, bảng hoặc đường tương thích cũ khi không còn phiên bản hay consumer nào phụ thuộc.

Đây là mô hình **expand–migrate–contract**. Nó tách thay đổi schema thành các bước nhỏ để mỗi trạng thái trung gian vẫn có thể được các phiên bản đang chạy hiểu đúng.

Migration cần xem xét thời gian khóa bảng, dung lượng phát sinh, khả năng chạy lại, tính idempotent và hành vi khi bị gián đoạn. Với bảng lớn, backfill theo batch thường an toàn hơn một transaction cập nhật toàn bộ dữ liệu trong thời gian dài.

## 6. Producer và consumer của message cần cùng hiểu hợp đồng

Trong hệ thống hướng sự kiện, producer ghi message vào broker và consumer đọc message đó. Hai thành phần có thể được triển khai độc lập, vì vậy message cũ có thể còn nằm trong queue sau khi producer đã nâng cấp.

Ví dụ, producer mới phát message:

~~~json
{
  "event_type": "OrderCreated",
  "order_id": "O-1042",
  "schema_version": 2,
  "delivery_note": "Leave at reception"
}
~~~

Consumer cũ có thể không biết delivery_note hoặc schema_version. Nếu parser bỏ qua field chưa biết và xử lý các field cốt lõi, message mới có thể vẫn tương thích. Nhưng nếu consumer từ chối mọi field lạ hoặc yêu cầu schema chính xác, message sẽ bị lỗi.

Một số nguyên tắc thiết kế:

- Thêm field mới theo hướng tùy chọn trước.
- Đặt default rõ ràng khi field không có.
- Consumer cần có chiến lược với field và enum chưa biết.
- Không đổi ý nghĩa event hoặc field hiện tại.
- Không xóa field cho đến khi mọi consumer cũ đã ngừng sử dụng.
- Giữ schema version hoặc metadata tương ứng khi cần nhiều định dạng cùng tồn tại.
- Xác định retention của queue và thời gian message cũ còn có thể được tiêu thụ.

Đặc biệt, không nên giả định rằng sau khi deploy producer mới thì queue chỉ chứa message mới. Message tồn đọng có thể được xử lý nhiều giờ hoặc nhiều ngày sau đó bởi consumer đã cập nhật.

## 7. Thứ tự triển khai producer và consumer

Khi thay đổi message schema, thứ tự deploy có thể quyết định việc hệ thống có hoạt động trong giai đoạn chuyển tiếp hay không.

Một quy trình thường dùng:

1. Nâng cấp consumer để hiểu cả message cũ và message mới, nhưng producer vẫn phát định dạng cũ.
2. Xác minh các consumer mới xử lý được message cũ.
3. Nâng cấp producer để bắt đầu phát field hoặc schema mới.
4. Theo dõi tỷ lệ xử lý thành công, message retry và dead-letter.
5. Chờ message cũ hết vòng đời và xác nhận không còn consumer cũ.
6. Chỉ sau đó mới loại bỏ hỗ trợ định dạng cũ nếu không còn cần thiết.

Nếu producer mới được triển khai trước, nó có thể phát message mà consumer cũ không hiểu. Nếu consumer mới được triển khai trước và vẫn hiểu message cũ, giai đoạn chuyển tiếp thường an toàn hơn.

Thứ tự trên phụ thuộc khả năng tương thích thực tế. Nếu consumer mới không thể đọc message cũ hoặc producer cũ không thể giao tiếp với consumer mới, cần một giai đoạn adapter, dual format hoặc versioned topic để chuyển đổi.

## 8. Cache, session và token cũng là hợp đồng dùng chung

Cache thường được xem là dữ liệu tạm, nhưng trong giai đoạn rollout nó có thể được tạo bởi phiên bản cũ và đọc bởi phiên bản mới. Nếu định dạng value thay đổi, instance mới có thể parse thất bại hoặc hiểu sai nội dung.

Các cách giảm rủi ro:

- Dùng cache key có version khi định dạng thay đổi không tương thích.
- Cho parser đọc được cả định dạng cũ và mới trong giai đoạn chuyển tiếp.
- Không đổi ý nghĩa của key đang được nhiều phiên bản sử dụng.
- Có TTL hoặc kế hoạch xóa cache phù hợp.
- Tránh xóa toàn bộ cache cùng lúc nếu việc đó gây tải đột biến lên nguồn dữ liệu.

Session và token cũng cần được xem xét. Nếu phiên bản mới thay đổi cấu trúc session, instance cũ có thể không đọc được session do instance mới ghi. Với token, thay đổi claim hoặc khóa ký cần có giai đoạn mà các verifier vẫn xác minh được token hợp lệ đã phát hành trước đó.

Một quy trình rotation khóa ký có thể giữ khóa cũ ở trạng thái chỉ xác minh trong một khoảng thời gian, trong khi khóa mới được dùng để ký token mới. Chỉ xóa khóa cũ sau khi token cũ hết hạn hoặc chính sách thu hồi đã được áp dụng.

## 9. N và N-1: xác định cửa sổ tương thích

N thường đại diện cho phiên bản hiện tại, còn N-1 là phiên bản ngay trước đó. Một chính sách phổ biến là yêu cầu phiên bản mới tương thích ít nhất với N-1 trong giai đoạn rollout và rollback.

Ví dụ:

| Giai đoạn | Phiên bản có thể cùng tồn tại | Yêu cầu |
|---|---|---|
| Trước rollout | N-1 | Hệ thống đang chạy ổn định |
| Trong rollout | N-1 và N | API, schema, message và cache tương thích |
| Sau rollout | N, có thể còn client N-1 | Client cũ vẫn được hỗ trợ theo chính sách |
| Cửa sổ rollback | N hoặc N-1 | N-1 vẫn chạy được với dữ liệu và schema hiện tại |
| Sau contract | N và các client được hỗ trợ | Có thể loại bỏ phần tương thích cũ khi đã xác nhận hết phụ thuộc |

Không phải hệ thống nào cũng chỉ cần N-1. Mobile client hoặc đối tác bên ngoài có thể tồn tại nhiều phiên bản cũ hơn. Chính sách cần dựa trên dữ liệu sử dụng thực tế, hợp đồng hỗ trợ và thời gian cập nhật của consumer.

Với hệ thống nội bộ triển khai đồng bộ, cửa sổ tương thích có thể ngắn. Với API công khai, cửa sổ có thể kéo dài nhiều tháng và cần lịch deprecation rõ ràng.

## 10. Kiểm thử tương thích trước khi triển khai

Unit test trên phiên bản mới chưa đủ để chứng minh hai phiên bản có thể cùng chạy. Nhóm cần kiểm thử các cặp producer/consumer và trạng thái dữ liệu có thể xuất hiện trong rollout.

Các phương pháp hữu ích:

- **Contract testing:** kiểm tra consumer và provider cùng tuân thủ hợp đồng API hoặc message.
- **Compatibility test:** chạy consumer mới với dữ liệu cũ và consumer cũ với dữ liệu mới trong phạm vi hỗ trợ.
- **Migration test:** áp dụng migration trên snapshot dữ liệu đại diện rồi chạy cả phiên bản cũ và mới.
- **Replay test:** phát lại message hoặc request đã lưu đã được làm sạch dữ liệu nhạy cảm.
- **Integration test:** chạy nhiều phiên bản service cùng lúc trong môi trường thử nghiệm.
- **Canary verification:** kiểm tra hành vi thực tế ở phạm vi nhỏ trước khi mở rộng.

Một ma trận kiểm thử có thể gồm:

| Producer | Consumer | Kết quả cần xác minh |
|---|---|---|
| Cũ | Cũ | Hành vi hiện tại vẫn đúng |
| Cũ | Mới | Consumer mới đọc được dữ liệu cũ |
| Mới | Cũ | Consumer cũ xử lý được dữ liệu mới trong phạm vi tương thích đã cam kết |
| Mới | Mới | Hợp đồng mới hoạt động đúng |

Không phải mọi hệ thống đều phải hỗ trợ cả bốn tổ hợp. Ma trận cần phản ánh các tổ hợp thực sự có thể xảy ra trong rollout, rollback và vòng đời client. Những tổ hợp không được hỗ trợ phải được ngăn chặn bằng thứ tự triển khai hoặc kiểm soát routing.

## 11. Deprecation và loại bỏ hỗ trợ phiên bản cũ

Giữ tương thích mãi mãi làm tăng độ phức tạp. Khi một endpoint, field hoặc schema cũ không còn cần thiết, nhóm có thể deprecate rồi loại bỏ theo kế hoạch.

Một quy trình deprecation có thể gồm:

1. Xác định thành phần hoặc client còn sử dụng giao diện cũ.
2. Công bố thời điểm ngừng hỗ trợ và phương án chuyển đổi.
3. Thêm telemetry để đo mức sử dụng của giao diện cũ.
4. Cung cấp hướng dẫn hoặc adapter cho consumer cần cập nhật.
5. Chờ qua thời gian hỗ trợ đã cam kết.
6. Xác nhận không còn traffic hoặc consumer quan trọng phụ thuộc.
7. Loại bỏ giao diện cũ trong một release riêng và theo dõi sau thay đổi.

Không nên xóa API chỉ vì phiên bản server mới đã được triển khai. Client bên ngoài có thể không nằm trong quyền kiểm soát của nhóm. Với API công khai, deprecation cần được thông báo theo chính sách hợp đồng và có dữ liệu chứng minh mức sử dụng đã giảm.

## 12. Những thay đổi dễ phá vỡ tương thích

Một số thay đổi trông có vẻ nhỏ nhưng có thể gây lỗi trong giai đoạn chuyển tiếp:

- Đổi đơn vị từ giây sang mili giây mà giữ nguyên tên field.
- Thay enum và giả định mọi consumer biết tất cả giá trị.
- Thêm trường bắt buộc mà client cũ không gửi.
- Đổi thứ tự hoặc cách serialize dữ liệu trong giao thức phụ thuộc thứ tự.
- Thay định dạng session trong khi người dùng còn session cũ.
- Xóa cột database ngay sau khi deploy code mới.
- Đổi key cache mà không hỗ trợ đọc key cũ.
- Thay default hoặc semantics của cấu hình mà phiên bản cũ và mới diễn giải khác nhau.
- Phát message mới trước khi mọi consumer có khả năng đọc.

Khi review một thay đổi, hãy hỏi: “Nếu phiên bản cũ nhận dữ liệu này thì sao?” và “Nếu phiên bản mới đọc dữ liệu cũ thì sao?”. Hai câu hỏi này thường phát hiện sớm những giả định đồng bộ mà hệ thống thực tế không bảo đảm.

## 13. Ví dụ: thay đổi trạng thái đơn hàng trong rolling deployment

Một order service hiện dùng các trạng thái **created**, **accepted** và **cancelled**. Phiên bản mới cần bổ sung trạng thái **awaiting_payment**.

Nếu phiên bản mới bắt đầu ghi trạng thái này trong khi worker cũ vẫn chạy, worker cũ có thể gặp giá trị enum không biết và từ chối xử lý đơn. Một số client cũ cũng có thể không hiển thị được trạng thái mới.

Nhóm có thể chuyển đổi theo các bước:

1. Cập nhật worker và client cần thiết để xử lý giá trị chưa biết hoặc hỗ trợ trạng thái mới.
2. Deploy phiên bản có khả năng đọc cả trạng thái cũ và mới, nhưng chưa tạo trạng thái mới.
3. Xác minh các consumer mới vẫn xử lý dữ liệu hiện tại.
4. Bật logic tạo **awaiting_payment** theo cohort hoặc feature flag.
5. Theo dõi số đơn ở trạng thái mới, lỗi worker và phản hồi client.
6. Chỉ contract hoặc loại bỏ logic cũ khi các consumer được hỗ trợ đã chuyển đổi.

Nếu client cũ không thể hiển thị trạng thái mới, server có thể cần giữ API response tương thích bằng cách ánh xạ trạng thái nội bộ sang trạng thái cũ trong thời gian hỗ trợ, hoặc giới hạn release cho client đã cập nhật. Cách ánh xạ phải được thiết kế rõ để không làm sai nghiệp vụ.

## 14. Rollback cần dữ liệu vẫn tương thích với phiên bản trước

Rollback ứng dụng chỉ an toàn khi phiên bản trước còn có thể chạy với schema, message, cache và dữ liệu hiện tại. Nếu phiên bản mới đã ghi dữ liệu mà phiên bản cũ không đọc được, đổi image về bản cũ có thể làm hệ thống hỏng ngay sau rollback.

Trước khi phát hành, nhóm nên xác định:

- Phiên bản trước có thể đọc schema sau migration không?
- Phiên bản trước có thể bỏ qua hoặc xử lý field/message mới không?
- Cache và session được tạo bởi phiên bản mới có tương thích với phiên bản cũ không?
- Có thao tác ghi dữ liệu hoặc tác động bên ngoài không thể đảo ngược không?
- Nếu không thể rollback, forward fix hoặc phục hồi dữ liệu sẽ diễn ra thế nào?

Một nguyên tắc hữu ích là giữ thay đổi dữ liệu theo hướng mở rộng trong cửa sổ rollback. Thêm field hoặc bảng thường dễ tương thích hơn xóa hoặc đổi nghĩa dữ liệu hiện có. Những bước contract phá vỡ tương thích nên được thực hiện sau khi release ổn định và cửa sổ rollback đã kết thúc theo chính sách.

## 15. Quy trình triển khai có kiểm soát tương thích

Một quy trình tổng quát có thể gồm:

1. **Khảo sát phụ thuộc:** liệt kê producer, consumer, client, schema, message và cache liên quan.
2. **Định nghĩa cửa sổ hỗ trợ:** xác định các phiên bản có thể cùng tồn tại và tổ hợp cần tương thích.
3. **Thiết kế thay đổi mở rộng:** thêm field hoặc cấu trúc mới theo hướng phiên bản cũ vẫn hoạt động.
4. **Kiểm thử ma trận:** kiểm tra các cặp producer/consumer và dữ liệu cũ/mới.
5. **Triển khai consumer trước khi producer đổi định dạng:** khi hợp đồng message yêu cầu thứ tự này.
6. **Rollout từng phần:** giữ phiên bản cũ hoạt động cho đến khi bản mới đạt readiness và các chỉ số cần thiết.
7. **Quan sát:** theo dõi lỗi parse, schema mismatch, message retry, API error và dữ liệu không hợp lệ.
8. **Migrate và chuyển sử dụng:** cập nhật dữ liệu hoặc traffic khi các thành phần đã tương thích.
9. **Kết thúc cửa sổ chuyển tiếp:** xác nhận không còn consumer cũ trước khi contract.
10. **Loại bỏ phần tương thích cũ:** thực hiện trong thay đổi riêng, có kiểm thử và kế hoạch phục hồi.

Quy trình có thể được tự động hóa bằng CI/CD, contract test, migration check và policy gate. Pipeline nên dừng nếu kiểm thử cho thấy một tổ hợp phiên bản được hỗ trợ không còn tương thích.

## 16. Checklist tương thích phiên bản

Trước khi triển khai thay đổi có ảnh hưởng đến hợp đồng dùng chung, nhóm có thể rà soát:

- [ ] Đã liệt kê các phiên bản server, client, worker và consumer có thể cùng tồn tại.
- [ ] Đã chỉ rõ chiều backward/forward compatibility và các tổ hợp phải hỗ trợ.
- [ ] API không xóa, đổi tên hoặc thay nghĩa field trước khi consumer cũ được chuyển đổi.
- [ ] Database migration theo hướng expand–migrate–contract và có thể phục hồi trong cửa sổ rollback.
- [ ] Producer và consumer hỗ trợ message cũ/mới theo đúng thứ tự triển khai.
- [ ] Cache, session, token và cấu hình có cơ chế đọc hoặc chuyển đổi tương thích.
- [ ] Contract test và compatibility test bao phủ các tổ hợp phiên bản thực tế.
- [ ] Có telemetry để phát hiện client cũ, schema mismatch, parse error và message retry.
- [ ] Thời hạn deprecation và phạm vi hỗ trợ client cũ đã được công bố khi cần.
- [ ] Chỉ contract sau khi xác nhận không còn thành phần phụ thuộc vào giao diện cũ.
- [ ] Kế hoạch rollback xét đến dữ liệu đã được phiên bản mới ghi.

Hai phiên bản cần cùng hoạt động an toàn vì quá trình triển khai diễn ra theo từng phần và các client hoặc consumer không nhất thiết cập nhật cùng lúc. Tương thích phải được thiết kế cho API, database, message, cache, session và các hợp đồng dùng chung. Khi nhóm xác định rõ cửa sổ hỗ trợ, triển khai theo hướng mở rộng, kiểm thử các cặp phiên bản và chỉ loại bỏ cấu trúc cũ sau khi hết phụ thuộc, rollout và rollback sẽ có cơ sở an toàn hơn.
