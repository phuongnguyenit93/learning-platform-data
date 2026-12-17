Câu 1: Trong trình duyệt, mã đồng bộ ghi A, đăng ký Promise.resolve().then ghi B rồi ghi C ngay sau đó. Kết quả theo thứ tự nào?
A. A, C, B vì then chạy sau đoạn mã đồng bộ.
B. A, B, C vì then chạy ngay lúc được đăng ký.
C. B, A, C vì Promise được ưu tiên trước mã đồng bộ.
D. C, A, B vì callback chạy trước câu lệnh trước nó.
Đáp án đúng: A

Câu 2: Một trang web ghi A đồng bộ, xếp queueMicrotask ghi B và setTimeout ghi C với độ trễ 0. Thứ tự nào đúng khi không có tác vụ khác?
A. A, C, B vì timer task luôn ưu tiên microtask.
B. A, B, C vì microtask chạy trước timer task.
C. B, A, C vì microtask chặn cả mã đồng bộ.
D. C, B, A vì timer được xếp trước mã hiện tại.
Đáp án đúng: B

Câu 3: Hai callback được thêm lần lượt bằng queueMicrotask để ghi X rồi Y khi call stack vẫn đang chạy. Điều nào đúng?
A. Y rồi X vì callback mới luôn được đưa lên đầu.
B. Hai callback chạy ngay lúc gọi queueMicrotask.
C. Thứ tự thay đổi ngẫu nhiên theo tốc độ CPU.
D. X rồi Y theo thứ tự thêm vào hàng microtask.
Đáp án đúng: D

Câu 4: Một microtask A ghi A rồi xếp thêm microtask C, trong khi microtask B đã được xếp trước đó. Thứ tự ghi là gì?
A. A, C, B vì microtask con chạy ngay sau A.
B. B, A, C vì microtask B tự ưu tiên hơn A.
C. C, A, B vì lệnh thêm mới được chạy trước.
D. A, B, C vì C được thêm sau B vào cuối hàng đợi.
Đáp án đúng: D

Câu 5: Trong trình duyệt, constructor của new Promise ghi A, handler then ghi B và mã sau lệnh tạo Promise ghi C. Thứ tự ghi là gì?
A. C, A, B vì executor chỉ chạy khi có then.
B. A, C, B do executor chạy đồng bộ, then sau.
C. A, B, C vì handler then chạy trong executor.
D. B, A, C vì promise callback chạy trước executor.
Đáp án đúng: B

Câu 6: Một ứng dụng đặt setTimeout(callback, 0) giữa hai lệnh đồng bộ và tin rằng callback chạy ngay tại đó. Điều gì thực tế xảy ra?
A. Callback chỉ chạy ở lượt task sau khi stack rỗng.
B. Callback chen vào giữa hai lệnh đồng bộ đang chạy.
C. Callback chạy như microtask trước mọi timer khác.
D. Callback chạy song song với phần mã JavaScript còn lại.
Đáp án đúng: A

Câu 7: Một callback queueMicrotask liên tục tự thêm lại chính nó trong khi người dùng chờ click được xử lý. Vấn đề chính nào có thể xảy ra?
A. Browser sẽ tự ép tất cả microtask sang timer queue.
B. Hàng microtask không cạn và làm chậm task kế tiếp.
C. Microtask tự chuyển thành worker trên thread khác.
D. Vòng lặp sự kiện luôn bỏ qua microtask thứ hai.
Đáp án đúng: B

Câu 8: Trong Node.js, setImmediate và setTimeout với độ trễ 0 được xếp từ top-level. Kết luận nào an toàn nhất về thứ tự?
A. Không bảo đảm callback nào luôn hoàn tất trước.
B. setImmediate luôn chạy trước mọi callback setTimeout.
C. setTimeout luôn chạy trước mọi callback setImmediate.
D. Hai callback luôn chạy đồng thời cùng một stack.
Đáp án đúng: A

Câu 9: Một task xử lý click xếp Promise.then rồi kết thúc, trong khi một task timer đã sẵn sàng. Điều gì xảy ra với microtask của click?
A. Microtask đợi đến khi toàn bộ timer task chạy xong.
B. Microtask chỉ chạy sau khi có một lần render mới.
C. Microtask được xử lý trước khi chạy task tiếp theo.
D. Microtask được chuyển sang worker riêng của browser.
Đáp án đúng: C

Câu 10: Trong Node.js CommonJS, mã top-level xếp callback bằng process.nextTick và Promise.then. Thứ tự ưu tiên thường là gì?
A. nextTick chạy trước microtask của Promise.
B. Promise microtask luôn chạy trước hàng nextTick.
C. Cả hai callback chạy đồng thời trên hai thread.
D. Hai callback chỉ chạy sau mọi timer và I/O task.
Đáp án đúng: A

Câu 11: Một chương trình gắn then vào một Promise đã có sẵn. Giá trị trả về của then là gì?
A. Chính Promise gốc không có thay đổi nhận dạng.
B. Giá trị đồng bộ mà callback sẽ return sau này.
C. Một hàm callback được dùng lại cho lần tiếp theo.
D. Một Promise mới theo kết quả callback được gắn.
Đáp án đúng: D

Câu 12: Handler then nhận số 4 rồi return 9, và caller chờ Promise do then trả về. Caller nhận gì nếu handler không ném lỗi?
A. Promise mới được fulfilled với giá trị bằng 9.
B. Giá trị 4 vì Promise mới giữ kết quả ban đầu.
C. Giá trị undefined vì then không truyền return ra.
D. Một lỗi TypeError do callback trả về số nguyên.
Đáp án đúng: A

Câu 13: Một handler then ném Error trong lúc chạy và caller quan sát Promise do then trả về. Trạng thái của Promise mới là gì?
A. Fulfilled bằng lỗi ném ra như dữ liệu bình thường.
B. Pending mãi vì callback không có giá trị return.
C. Rejected với lỗi ném ra từ chính handler then.
D. Giữ nguyên trạng thái Promise nguồn bất kể lỗi.
Đáp án đúng: C

Câu 14: Một Promise bị reject và catch handler return chuỗi fallback thành công. Promise sau catch ở trạng thái nào?
A. Rejected với lỗi cũ dù catch đã return giá trị.
B. Pending vì catch không gọi Promise.resolve rõ ràng.
C. Fulfilled với chuỗi fallback do catch trả về.
D. Rejected với TypeError vì không được return chuỗi.
Đáp án đúng: C

Câu 15: Một Promise fulfilled bằng 12 rồi gắn finally chỉ ghi log và hoàn tất bình thường. Giá trị ở mắt xích sau là gì?
A. Thành undefined vì finally không return số 12.
B. Giữ 12 vì finally bình thường không đổi kết quả.
C. Thành giá trị trả về tùy ý của callback finally.
D. Trở thành rejected vì finally luôn tạo lỗi mới.
Đáp án đúng: B

Câu 16: Một Promise fulfilled bằng 12 nhưng callback finally ném một lỗi mới. Kết quả ở mắt xích sau là gì?
A. Fulfilled bằng 12 và bỏ qua mọi lỗi của finally.
B. Rejected bằng lỗi mới phát sinh trong finally.
C. Fulfilled bằng đối tượng Error như giá trị thường.
D. Pending do callback finally không trả về Promise.
Đáp án đúng: B

Câu 17: Promise.resolve được gọi với một Promise đang pending và sau đó Promise đầu hoàn tất. Kết quả nhận được sẽ thế nào?
A. Promise trả về lập tức fulfilled với object Promise.
B. Promise trả về luôn rejected vì đối số là Promise.
C. Promise trả về nhận theo kết quả của Promise đầu.
D. Promise trả về pending vĩnh viễn sau khi tạo.
Đáp án đúng: C

Câu 18: Promise.resolve nhận một object có phương thức then hợp lệ để cung cấp kết quả bất đồng bộ. Cách xử lý đúng là gì?
A. Coi object thenable là giá trị fulfilled nguyên vẹn.
B. Tuân theo thenable để xác định kết quả Promise.
C. Lập tức reject vì object không tạo bằng new Promise.
D. Bỏ qua then của object và chuyển thành undefined.
Đáp án đúng: B

Câu 19: Executor gọi resolve(1) rồi gọi reject với Error trên cùng Promise. Trạng thái cuối cùng nào phù hợp?
A. Rejected vì lời gọi reject luôn có mức ưu tiên cao.
B. Pending vì resolve và reject triệt tiêu nhau.
C. Fulfilled với 1 vì lần settle đầu tiên thắng.
D. Fulfilled bằng Error do callback reject tạo ra.
Đáp án đúng: C

Câu 20: Một Promise đã fulfilled trước khi code gắn callback then. Callback chạy vào thời điểm nào?
A. Chạy đồng bộ ngay bên trong lời gọi then hiện tại.
B. Chỉ chạy khi có lần setTimeout kế tiếp được tạo.
C. Chạy song song ở một worker riêng không có thứ tự.
D. Callback chạy trong microtask sau mã đồng bộ.
Đáp án đúng: D

Câu 21: Promise.all nhận ba Promise hoàn tất theo thứ tự thứ hai, thứ ba, thứ nhất. Mảng kết quả ở cuối được sắp ra sao?
A. Giữ thứ tự hoàn tất thực tế của từng Promise.
B. Đảo ngược thứ tự đầu vào để tránh chờ đợi.
C. Chỉ lấy kết quả của Promise hoàn tất sớm nhất.
D. Giữ vị trí đầu vào của từng Promise trong mảng.
Đáp án đúng: D

Câu 22: Promise.all đang chờ ba thao tác, một thao tác reject nhưng hai thao tác còn lại chưa xong. Điều nào đúng?
A. Promise tổng reject; hai thao tác khác tiếp tục chạy.
B. Promise tổng chờ tất cả rồi mới chuyển sang reject.
C. Promise tổng chuyển sang fulfilled với hai kết quả.
D. Các Promise còn lại tự bị AbortController hủy ngay.
Đáp án đúng: A

Câu 23: Một bộ xử lý cần kết quả thành công hoặc thất bại của tất cả Promise đầu vào mà không dừng do một lỗi. API nào phù hợp?
A. Promise.allSettled trả trạng thái cho từng phần tử.
B. Promise.all chỉ thu thập mọi kết quả thành công.
C. Promise.race đợi đủ kết quả rồi trả về mảng.
D. Promise.any giữ cả các lần fulfilled và rejected.
Đáp án đúng: A

Câu 24: Promise.race nhận một Promise bị reject sớm hơn hai Promise fulfilled khác. Kết quả Promise.race là gì?
A. Fulfilled theo Promise thành công đầu tiên về sau.
B. Fulfilled theo phần tử đầu tiên được khai báo.
C. Pending tới khi toàn bộ Promise đã hoàn tất.
D. Rejected theo Promise hoàn tất trước bất kể loại.
Đáp án đúng: D

Câu 25: Promise.any nhận hai Promise reject trước và một Promise fulfill sau đó. Kết quả cuối cùng là gì?
A. Rejected ngay khi Promise đầu tiên báo lỗi sớm.
B. Fulfilled bằng mảng chứa mọi trạng thái đầu vào.
C. Rejected sau khi tất cả Promise hoàn tất dù có success.
D. Fulfilled bằng giá trị của Promise thành công đầu.
Đáp án đúng: D

Câu 26: Promise.any chỉ nhận những Promise đều bị reject. Dạng kết quả thất bại đặc trưng nào được trả?
A. Rejected bằng lỗi đầu tiên xuất hiện trong đầu vào.
B. Rejected với AggregateError chứa các lỗi đã gặp.
C. Fulfilled bằng một mảng rỗng không có kết quả.
D. Pending vĩnh viễn vì không có Promise fulfilled.
Đáp án đúng: B

Câu 27: Một hàm async ghi A trước await, ghi B sau await; caller gọi hàm rồi ghi C ngay. Thứ tự ghi là gì khi await đã fulfilled?
A. C, A, B vì toàn bộ hàm async chạy microtask.
B. A, B, C vì await fulfilled không tạm dừng.
C. A, C, B vì phần trước await chạy đồng bộ.
D. B, A, C vì callback await được ưu tiên hơn.
Đáp án đúng: C

Câu 28: Một hàm async thực hiện await Promise.resolve(7) rồi return 8. Phần sau await có chạy đồng bộ trong lượt gọi hàm không?
A. Có, vì Promise đầu vào đã fulfilled trước đó.
B. Không, phần tiếp diễn được xếp chạy bất đồng bộ.
C. Có, trừ khi Promise mang giá trị số nguyên.
D. Không, nhưng chỉ chạy khi một timer mới xuất hiện.
Đáp án đúng: B

Câu 29: Một hàm async thực hiện await 10 với một giá trị không phải Promise. Điều gì đúng về bước tiếp sau await?
A. Tiếp diễn đồng bộ vì không cần chờ Promise thật.
B. Gây TypeError vì await chỉ nhận object Promise.
C. Tiếp diễn bất đồng bộ dù giá trị đầu vào là 10.
D. Đợi mãi vì số nguyên không có phương thức then.
Đáp án đúng: C

Câu 30: Một hàm async dùng try/catch bao quanh await một Promise bị reject. Khi rejection được đưa đến await, điều gì diễn ra?
A. Nhánh catch xử lý lỗi nếu nó nằm quanh await.
B. Nhánh catch bị bỏ qua vì await là bất đồng bộ.
C. Hàm async luôn kết thúc process ngay lập tức.
D. Promise được đổi thành fulfilled trước khi catch.
Đáp án đúng: A

Câu 31: Một hàm async ném Error trước khi gặp bất kỳ await nào, còn caller gọi hàm mà không await. Lỗi biểu hiện thế nào?
A. Lời gọi ném Error đồng bộ tới caller ngay lập tức.
B. Promise trả về từ hàm bị rejected với Error.
C. Hàm trả về undefined và hoàn toàn mất lỗi.
D. Lỗi chuyển thành thông báo console.log bình thường.
Đáp án đúng: B

Câu 32: Một hàm async chạy tới cuối mà không có return tường minh. Khi await Promise kết quả, caller nhận gì?
A. Null sau khi Promise được fulfilled thành công.
B. Một object Promise chứa Promise thứ hai chưa xong.
C. Một Error vì hàm async bắt buộc phải return.
D. Promise fulfilled với giá trị undefined.
Đáp án đúng: D

Câu 33: Một hàm async gọi một Promise phụ nhưng không return hoặc await nó, sau đó return success. Rủi ro chính nào còn lại?
A. Caller tự chờ cả các Promise đã gọi trong hàm.
B. Caller không chờ và không quan sát được lỗi tác vụ phụ.
C. Promise phụ tự bị hủy khi hàm chính return.
D. Hàm chính tự chuyển sang rejected theo tác vụ phụ.
Đáp án đúng: B

Câu 34: Một chương trình dùng items.map(async item => xử lý(item)) rồi đọc kết quả trực tiếp như dữ liệu cuối. Vấn đề nằm ở đâu?
A. map tạo mảng Promise, chưa phải mảng giá trị cuối.
B. map chờ tuần tự tất cả callback async trước trả về.
C. map bỏ qua callback async và trả mảng rỗng.
D. map chỉ xử lý phần tử đầu tiên đã fulfilled.
Đáp án đúng: A

Câu 35: Một chức năng gọi Promise.all trên mảng promise tạo bởi map với async callback. Hệ quả về khởi chạy tác vụ là gì?
A. Mỗi tác vụ chỉ bắt đầu khi tác vụ trước hoàn tất.
B. Chỉ Promise đầu tiên được bắt đầu khi gọi all.
C. Tất cả callback đều chạy trên worker thread mới.
D. Nhiều tác vụ bắt đầu mà không chờ từng tác vụ trước.
Đáp án đúng: D

Câu 36: Một vòng for...of tạo và await mỗi request ngay trong mỗi lượt, thay vì tạo trước mọi request. Mức đồng thời mặc định là gì?
A. Tất cả request được khởi chạy đồng thời ngay.
B. Các request được khởi chạy tuần tự từng lượt.
C. Từng lượt chỉ bắt đầu sau một setTimeout mới.
D. Mỗi request được chuyển sang một CPU thread riêng.
Đáp án đúng: B

Câu 37: Đoạn code dùng array.forEach(async callback) rồi ngay sau đó ghi 'hoàn tất tất cả'. Vì sao thông báo có thể xuất hiện quá sớm?
A. forEach luôn chờ hết callback rồi mới return.
B. forEach không chờ các Promise callback hoàn tất.
C. Callback async tự được hoãn tới lần render sau.
D. Promise callback bị tự hủy khi forEach return.
Đáp án đúng: B

Câu 38: Một hệ thống chỉ cho tối đa ba request chạy cùng lúc, nhưng có hàng trăm công việc đang chờ. Cách điều phối nào phù hợp?
A. Khởi chạy toàn bộ rồi dùng Promise.all để chờ kết quả.
B. Đặt ba setTimeout liên tiếp trước mọi request khác.
C. Duy trì hàng đợi và chỉ cấp tối đa ba slot hoạt động.
D. Tạo ba Promise.race mà không quản lý số tác vụ.
Đáp án đúng: C

Câu 39: Có năm tác vụ chạy đồng thời và hoàn tất theo thứ tự khác đầu vào; báo cáo phải giữ thứ tự gốc. Cách lưu kết quả nào phù hợp?
A. Push mọi kết quả vào mảng theo thứ tự hoàn tất.
B. Sắp kết quả theo thời điểm resolve của Promise.
C. Lấy Promise.race năm lần không lưu lại index.
D. Gắn mỗi kết quả với index đầu vào khi tác vụ hoàn tất.
Đáp án đúng: D

Câu 40: Người dùng tìm sản phẩm bằng hai từ khóa liên tiếp; response cũ trả về sau response mới. Cách ngăn giao diện bị ghi đè phù hợp là gì?
A. Luôn áp dụng response tới cuối bất kể từ khóa.
B. Chỉ dựa vào thời gian chờ cố định của timer.
C. Chỉ nhận response của request mới nhất.
D. Luôn áp dụng response đầu tiên thành công.
Đáp án đúng: C

Câu 41: Một fetch đang pending nhận signal từ AbortController và controller bị abort trước khi hoàn tất. Điều gì được kỳ vọng về Promise fetch?
A. Fetch luôn fulfilled với HTTP 499 từ server.
B. Fetch tự rollback mọi thao tác phía server.
C. Fetch tự trả về Response với body rỗng.
D. Fetch thường bị reject với lỗi dạng AbortError.
Đáp án đúng: D

Câu 42: Một thao tác fetch đã hoàn tất thành công, sau đó caller mới gọi controller.abort(). Điều nào đúng?
A. Abort tự xóa dữ liệu đã cập nhật trên server.
B. Abort không thể đảo ngược side effect đã hoàn thành.
C. Abort làm Promise đã fulfilled thành rejected lại.
D. Abort xóa toàn bộ kết quả đang giữ trong cache.
Đáp án đúng: B

Câu 43: Một hệ thống dùng Promise.race giữa request và timer reject để giới hạn thời gian hiển thị. Rủi ro nào còn lại?
A. Request gốc tự dừng khi timer Promise reject.
B. Promise.race tự truyền AbortSignal tới fetch.
C. Request gốc vẫn chạy nếu không bị hủy riêng.
D. Timer và request đều được chuyển sang worker.
Đáp án đúng: C

Câu 44: Một client tự retry POST tạo đơn sau timeout nhưng server có thể đã xử lý lần đầu. Biện pháp nào quan trọng nhất?
A. Dùng khóa idempotency để ngăn tạo trùng đơn.
B. Retry ngay vô hạn cho tới khi nhận HTTP 200.
C. Đặt thời gian chờ về 0 để kết thúc sớm.
D. Chuyển từ POST sang GET để tạo đơn mới.
Đáp án đúng: A

Câu 45: Một dịch vụ có hàng nghìn client đồng loạt retry sau lỗi 503. Chính sách nào làm giảm bùng phát lưu lượng khi hồi phục?
A. Retry ngay mỗi vòng không cần thời gian chờ.
B. Đợi một khoảng cố định giống nhau cho mọi client.
C. Giãn khoảng chờ theo cấp số nhân kèm jitter.
D. Tăng đồng thời số request để bù lỗi timeout.
Đáp án đúng: C

Câu 46: Một đối tượng muốn tham gia for await...of bằng giao thức iterator bất đồng bộ. Thành viên nào cần cung cấp?
A. Symbol.asyncIterator trả iterator có next bất đồng bộ.
B. Symbol.iterator trả riêng một chuỗi Promise liên tiếp.
C. Symbol.toStringTag trả object chứa các callback.
D. Symbol.hasInstance trả Promise cho vòng lặp.
Đáp án đúng: A

Câu 47: Một async generator có một lần yield rồi được gọi next từ bên ngoài. Kiểu kết quả của next thường là gì?
A. IteratorResult đồng bộ được trả trực tiếp ngay.
B. Mảng Promise cho mọi giá trị generator tạo ra.
C. Promise hoàn tất với một IteratorResult tương ứng.
D. Hàm callback yield được trả ra thay IteratorResult.
Đáp án đúng: C

Câu 48: Một consumer dùng for await...of duyệt async generator tạo dữ liệu theo yêu cầu, không có tác vụ nền khác. Nhịp đọc nào thường xảy ra?
A. Vòng for tự gọi mọi next đồng thời ngay từ đầu.
B. Generator luôn chạy hết trước lần lặp đầu tiên.
C. Mỗi lượt chờ next hoàn tất rồi mới xin lượt sau.
D. Vòng lặp chỉ đọc được các giá trị đầu tiên.
Đáp án đúng: C

Câu 49: Một mảng gồm nhiều Promise được dùng trực tiếp trong for await...of. Giá trị biến lặp là gì khi từng Promise fulfilled?
A. Giá trị sau khi await Promise ở vị trí đang duyệt.
B. Đối tượng Promise gốc chưa được giải quyết.
C. Chỉ là chỉ số vị trí trong mảng Promise.
D. Một mảng tất cả kết quả ngay từ lần đầu.
Đáp án đúng: A

Câu 50: Một vòng for await...of thoát sớm bằng break trên async iterator có phương thức return. Hành vi cleanup nào được dùng?
A. Vòng lặp gọi return để iterator dọn dẹp khi thoát.
B. Vòng lặp bỏ qua return và chỉ hủy biến tham chiếu.
C. Vòng lặp tự dừng mọi fetch không cần code riêng.
D. Vòng lặp gọi next thêm một lượt rồi bỏ qua return.
Đáp án đúng: A

Câu 51: Một async generator ném lỗi trong lần đọc tiếp theo và caller duyệt bằng for await...of. Cách nào bắt lỗi này phù hợp?
A. Chỉ dùng if sau vòng lặp để kiểm tra undefined.
B. Bọc mỗi lần console.log bằng try mà thôi.
C. Chỉ dùng Promise.all bên ngoài mà bỏ qua vòng.
D. Đặt vòng for await trong try/catch của consumer.
Đáp án đúng: D

Câu 52: Một pipeline async generator lấy dữ liệu theo yêu cầu từ nguồn chậm và consumer xử lý từng mục trước khi xin tiếp. Lợi ích nào sát nhất?
A. Tạo toàn bộ kết quả ngay trong bộ nhớ trước khi đọc.
B. Bảo đảm mọi request chạy đồng thời không giới hạn.
C. Tự xử lý retry và hủy mà không cần quy ước.
D. Tạo nhịp backpressure không cần gom toàn bộ dữ liệu.
Đáp án đúng: D

