1. Trang sản phẩm cần hiển thị tổng tiền từ hai biến price và quantity trong JSX. Cách biểu diễn nào phù hợp?
A. Đưa phép nhân vào chuỗi ký tự của phần tử JSX.
B. Đưa phép nhân vào tên thuộc tính của thẻ HTML.
C. Tính biểu thức trong ngoặc nhọn của JSX.
D. Đưa phép nhân vào phần chú thích của JSX.
Đáp án đúng: C

2. Nhóm viết hàm card nhưng khi dùng thẻ card trong JSX, React tạo phần tử DOM thay vì gọi hàm giao diện. Cần thay đổi gì?
A. Đổi thành Card và dùng thẻ JSX viết hoa.
B. Giữ tên card và chuyển hàm sang tệp HTML riêng.
C. Giữ tên card và thêm thuộc tính role vào thẻ JSX.
D. Đổi tên thành cardElement và gọi nó qua CSS selector.
Đáp án đúng: A

3. Component con muốn đổi tên tài khoản được truyền qua props từ cha. Cách thiết kế nào giữ đúng luồng dữ liệu React?
A. Báo cho cha qua callback để cha cập nhật state.
B. Gán thẳng vào thuộc tính props rồi chờ lần render kế.
C. Lưu thay đổi vào biến module để hai component cùng đọc.
D. Đổi giá trị trên nút DOM mà không thông báo tới cha.
Đáp án đúng: A

4. Khi render danh sách đơn hàng có thể thêm và xóa, giá trị key nào giúp React nhận ra từng hàng qua các lần cập nhật?
A. Dùng vị trí hiện tại của hàng trong danh sách mỗi lần vẽ.
B. Dùng thời điểm render mới để tạo mã khác cho từng hàng.
C. Dùng mã đơn ổn định và duy nhất cho từng hàng.
D. Dùng tổng số đơn đang hiển thị làm mã chung của các hàng.
Đáp án đúng: C

5. Sau khi đảo thứ tự danh sách nhập liệu với key bằng chỉ số, nội dung ô nhập gắn sang bản ghi khác. Nguyên nhân chính là gì?
A. React gắn state theo key và vị trí của hàng trong cây.
B. React luôn xóa mọi state nếu mảng được sắp xếp lại.
C. React tự đồng bộ state dựa trên chuỗi nhãn của từng hàng.
D. React không thể render lại danh sách chứa input tương tác.
Đáp án đúng: A

6. Giao diện dùng biểu thức count && <Badge /> để chỉ hiện huy hiệu khi có dữ liệu, nhưng với count bằng 0 lại hiện ký tự 0. Sửa thế nào?
A. Chuyển điều kiện thành count === 0 trước khi kết xuất Badge.
B. Chuyển điều kiện thành count > 0 trước khi kết xuất Badge.
C. Chuyển count thành chuỗi trước khi dùng toán tử AND.
D. Chuyển Badge thành thành phần có thuộc tính hidden.
Đáp án đúng: B

7. Một nhãn của ô nhập trong JSX dùng thuộc tính for và ô dùng class như HTML thông thường, gây cảnh báo. Cách chỉnh nào phù hợp?
A. Dùng htmlLabel cho label và cssClass cho phần tử JSX.
B. Dùng htmlFor cho label và className cho phần tử JSX.
C. Dùng forName cho label và classList cho phần tử JSX.
D. Dùng nameFor cho label và styleName cho phần tử JSX.
Đáp án đúng: B

8. Nút Lưu được khai báo onClick={save()} nên thao tác lưu chạy ngay khi component render. Cách truyền handler đúng là gì?
A. Truyền tham chiếu save để React gọi khi phát sinh sự kiện.
B. Truyền kết quả save để React ghi nhớ trạng thái sau sự kiện.
C. Truyền chuỗi save() để trình duyệt thực thi khi được nhấn.
D. Truyền thuộc tính checked để React tự gọi hàm lưu dữ liệu.
Đáp án đúng: A

9. Trong danh sách, onClick={remove(item.id)} làm xóa mục ngay lúc render. Cách gắn sự kiện nào giữ được id đúng khi bấm?
A. Gọi remove trong render rồi gắn kết quả vào sự kiện.
B. Gắn callback chỉ gọi remove(id) khi nút được nhấn.
C. Ghi id vào biến dùng chung và gọi remove không tham số.
D. Đặt id làm key rồi bỏ hoàn toàn callback của nút Xóa.
Đáp án đúng: B

10. Biểu mẫu tìm kiếm có onSubmit xử lý bằng JavaScript nhưng trình duyệt vẫn tải lại trang sau khi bấm Enter. Cần xử lý sự kiện thế nào?
A. Gọi stopPropagation trong handler submit để ngăn tải lại.
B. Gọi preventDefault trong handler submit của form.
C. Gọi setState trong handler submit để hủy tác vụ gửi form.
D. Gọi blur trên nút gửi để ngăn hành vi mặc định của form.
Đáp án đúng: B

11. Nút Xóa nằm trong thẻ danh sách cũng có onClick mở chi tiết, khiến một lần bấm chạy cả hai. Điều gì xử lý luồng sự kiện?
A. Chặn hành vi mặc định của nút để ngăn bubbling tới cha.
B. Thay đổi key của thẻ cha sau khi người dùng bấm nút.
C. Dừng lan truyền sự kiện ở handler nút Xóa bên trong.
D. Thêm memo vào nút con để không kích hoạt handler cha.
Đáp án đúng: C

12. Trong cùng handler, code gọi setCount(count + 1) rồi log count ngay sau đó và log vẫn ra số cũ. Cần hiểu state ra sao?
A. Setter ghi đồng bộ trực tiếp vào biến count của handler.
B. React chỉ lưu state sau khi trình duyệt đóng tab hiện tại.
C. Biến count luôn chứa giá trị khởi tạo từ component cha.
D. Handler đang dùng snapshot state của lần render hiện tại.
Đáp án đúng: D

13. Một nút gọi setCount(count + 1) hai lần trong cùng handler nhưng chỉ tăng một. Muốn tăng hai cần làm gì?
A. Thêm hai lần đọc count bằng ref ngay trước setCount.
B. Dùng hai hàm cập nhật dựa trên giá trị state trước đó.
C. Gọi setCount hai lần trong effect thay vì trong handler.
D. Dùng hai tên biến state khác nhau cho cùng bộ đếm.
Đáp án đúng: B

14. Component đặt hai state liên tiếp trong một sự kiện click, nhưng React chỉ vẽ lại sau khi handler xong. Cách giải thích nào đúng?
A. React thường gộp các cập nhật state trong cùng lượt xử lý.
B. React bỏ qua cập nhật cuối nếu hai setter dùng cùng handler.
C. React vẽ lại ngay sau từng setter trước khi handler tiếp tục.
D. React chỉ cho phép cập nhật một state trong mỗi sự kiện.
Đáp án đúng: A

15. Khi thêm sản phẩm vào giỏ, code dùng items.push(newItem) rồi setItems(items), khiến UI không đổi như mong đợi. Cách cập nhật nên dùng?
A. Tạo mảng mới gồm các mục cũ và phần tử cần thêm.
B. Sửa mảng cũ rồi truyền nguyên tham chiếu cho setter.
C. Chỉnh trực tiếp nội dung DOM của hàng mới trước render.
D. Thay items bằng một biến module được các trang chia sẻ.
Đáp án đúng: A

16. State profile là object lồng chứa address; code sửa profile.address.city trực tiếp rồi setProfile(profile). Cách cập nhật nào an toàn?
A. Sửa thuộc tính city rồi gọi lại setter với object ban đầu.
B. Đưa toàn bộ profile vào ref rồi chỉnh thuộc tính ngay trên ref.
C. Gọi render bằng tay sau khi đã sửa object state hiện tại.
D. Tạo bản sao mới cho profile và đối tượng address thay đổi.
Đáp án đúng: D

17. Component lưu riêng total dù total luôn bằng price nhân quantity, làm hai giá trị không khớp sau đổi giá. Cách tổ chức nào hợp lý?
A. Dùng effect cập nhật total sau mỗi lần render không điều kiện.
B. Lưu total trong biến toàn cục thay vì state của component.
C. Tính total từ price và quantity khi render thay vì lưu riêng.
D. Đồng bộ total bằng sửa thuộc tính của phần tử DOM.
Đáp án đúng: C

18. Một ô tìm kiếm có value lấy từ state nhưng không có onChange, khiến người dùng không gõ được. Cách khắc phục nào phù hợp?
A. Thêm onChange cập nhật state đang điều khiển giá trị input.
B. Thêm defaultValue để cả hai nguồn điều khiển cùng hoạt động.
C. Đổi value thành readOnly để trình duyệt chấp nhận thay đổi.
D. Đưa value vào useRef rồi bỏ mọi cập nhật state của input.
Đáp án đúng: A

19. Hai bộ lọc con cần dùng chung lựa chọn đã xác nhận nhưng mỗi bộ lọc tự giữ bản sao state. Nên đặt nguồn dữ liệu ở đâu?
A. Đặt state ở cha chung rồi truyền props và callback.
B. Cho hai con tự sửa props nhận được để đồng bộ trực tiếp.
C. Đưa state vào biến ngoài React rồi để hai con đọc tùy lúc.
D. Tạo hai effect chép state qua lại mỗi khi người dùng chọn.
Đáp án đúng: A

20. Người dùng chuyển tab qua lại, cùng một component cùng key ở cùng vị trí vẫn giữ dữ liệu nhập. Tại sao?
A. React luôn cất toàn bộ state theo URL của tab đang mở.
B. React giữ state nếu kiểu và vị trí component vẫn như cũ.
C. React giữ state khi văn bản của tiêu đề hai tab giống nhau.
D. React tự lưu state của input vào localStorage khi chuyển tab.
Đáp án đúng: B

21. Trang chi tiết có form soạn nháp; đổi customerId nhưng form giữ nháp khách cũ. Cách đặt lại toàn bộ state theo khách nào phù hợp?
A. Gắn key theo customerId để thay mới form khi đổi khách.
B. Gắn ref vào form và thay ref.current thành customerId.
C. Gắn className của form với customerId để đổi state.
D. Gắn onClick lên form để xóa dữ liệu khi user đổi khách.
Đáp án đúng: A

22. Cùng vị trí trong cây UI đổi từ LoginForm sang RegisterForm, khiến state của form trước bị đặt lại. Lý do là gì?
A. React luôn giữ state khi vị trí DOM bên ngoài không thay đổi.
B. React sao chép state nếu hai form có cùng tên trường input.
C. React chỉ đặt lại state nếu người dùng làm mới toàn trang.
D. Đổi kiểu component nên React tạo state mới ở vị trí đó.
Đáp án đúng: D

23. Màn hình đơn hàng có nhiều hành động thay đổi state liên quan nhau như thêm, sửa số lượng và xóa. Khi nào dùng useReducer hợp lý?
A. Khi muốn thay toàn bộ xử lý sự kiện bằng sửa DOM trực tiếp.
B. Khi chỉ muốn tránh truyền props cho một phần tử con duy nhất.
C. Khi muốn lưu dữ liệu lên server ngay trong hàm render.
D. Khi muốn gom quy tắc chuyển trạng thái theo action và reducer.
Đáp án đúng: D

24. Hai cây giao diện lồng các Provider của cùng một Context với giá trị theme khác nhau. Widget con đọc giá trị nào?
A. Giá trị từ Provider được tạo đầu tiên ở gốc ứng dụng.
B. Giá trị từ Provider cuối cùng được khai báo trong dự án.
C. Giá trị từ Provider gần nhất ở phía trên vị trí của nó.
D. Giá trị mặc định luôn thắng các Provider có cùng Context.
Đáp án đúng: C

25. Một modal nằm ngoài vùng Provider chứa trạng thái người dùng, nên useContext trả giá trị mặc định. Nguyên nhân nào hợp lý?
A. Context chỉ có thể dùng trong các component có state cục bộ.
B. Giá trị Context được ghi qua props sẽ không được đọc lại.
C. Modal đang được render ngoài phạm vi cây Provider phù hợp.
D. Hook Context chỉ được chạy đúng một lần trong toàn ứng dụng.
Đáp án đúng: C

26. Một ô tìm kiếm cần nhận focus ngay sau khi hộp thoại được gắn vào DOM. Bạn sẽ dùng ref tại thời điểm nào cho phù hợp?
A. Gắn ref vào biến tiêu đề và focus trong hàm render.
B. Tăng state mỗi lần render để input tự nhận focus.
C. Đọc id của input trước khi nó xuất hiện trong cây DOM.
D. Gắn ref vào input và focus tại thời điểm DOM đã được gắn.
Đáp án đúng: D

27. Component lưu số lần thử kết nối trong ref.current nhưng giao diện vẫn không đổi sau mỗi lần tăng. Cách giải thích nào đúng?
A. Thay ref.current tự hủy state hiện tại của component.
B. Thay ref.current không yêu cầu React render lại component.
C. Ref chỉ được phép giữ chuỗi và không thể giữ số đếm.
D. Ref luôn bị đặt lại khi callback xử lý sự kiện chạy xong.
Đáp án đúng: B

28. Một component gọi useState bên trong if phụ thuộc props, khiến số lượng hook khác giữa các lần render. Cách sửa nào đúng?
A. Giữ hook trong if nhưng thêm key mới mỗi lần render.
B. Đưa hook vào hàm trợ giúp thông thường chỉ chạy đôi lúc.
C. Gọi hook trong vòng lặp để các nhánh có đủ số lần gọi.
D. Gọi hook ở mức trên cùng, đưa điều kiện vào logic sau đó.
Đáp án đúng: D

29. Component gửi request mạng ngay trong hàm render, gây nhiều request khi cha đổi state dù người dùng không thao tác. Cần tổ chức lại thế nào?
A. Bọc request trong useMemo để nó trở thành thao tác render thuần.
B. Giữ render thuần và đặt đồng bộ bên ngoài vào effect thích hợp.
C. Bọc request trong JSX để React chỉ gọi một lần khi cần.
D. Đưa request vào hàm tính props trước khi mỗi render bắt đầu.
Đáp án đúng: B

30. Một component subscribe tới sự kiện WebSocket trong effect, nhưng rời màn hình vẫn nhận thông báo nhiều lần. Cách tổ chức nào đúng?
A. Giữ subscription và xóa nội dung JSX khi đóng màn hình.
B. Đổi subscription sang biến state mà không hủy kết nối.
C. Trả hàm cleanup để hủy đăng ký khi effect dừng hoạt động.
D. Gọi thêm subscribe mỗi lần props đổi để đồng bộ sự kiện.
Đáp án đúng: C

31. Effect mở kết nối theo roomId nhưng mảng dependency rỗng, nên khi đổi phòng vẫn nhận tin từ phòng cũ. Cần xử lý gì?
A. Giữ dependency rỗng và thay roomId bằng biến cục bộ.
B. Đưa roomId vào dependency và dọn kết nối cũ khi đổi phòng.
C. Chuyển roomId sang key của một phần tử span bên trong.
D. Đặt roomId vào ref nhưng không thay quy tắc vòng đời kết nối.
Đáp án đúng: B

32. Người dùng chọn từ khóa A rồi B, request A trả về sau B và ghi đè kết quả mới. Effect tải dữ liệu nên xử lý gì?
A. Giữ cả hai request rồi ưu tiên response có dữ liệu nhiều hơn.
B. Chỉ lưu từ khóa vào ref mà không kiểm soát response cũ.
C. Dùng cùng một biến loading cho cả hai request để tự giải quyết.
D. Bỏ qua hoặc hủy kết quả của lượt effect không còn hiệu lực.
Đáp án đúng: D

33. Nút Đặt hàng chỉ nên gửi yêu cầu khi người dùng bấm, nhưng code gửi trong effect phụ thuộc giỏ hàng nên gửi lại lúc dữ liệu đổi. Cần làm gì?
A. Để effect phụ thuộc thêm tên người dùng và số tiền giỏ.
B. Chuyển request vào hàm render để tránh chạy sau mỗi cập nhật.
C. Đặt request trong useMemo để nó chỉ phát khi giá thay đổi.
D. Chuyển hành động đặt hàng vào handler của sự kiện bấm nút.
Đáp án đúng: D

34. Trong chế độ StrictMode lúc phát triển, effect kết nối được setup, cleanup rồi setup lại khi mount. Cách xử lý nào đúng?
A. Đảm bảo cleanup đối xứng để chuỗi chạy thêm không gây lỗi.
B. Tắt cleanup để kết nối đầu luôn tồn tại trong môi trường dev.
C. Dùng biến toàn cục chặn mọi lần setup effect sau lần đầu.
D. Bỏ toàn bộ dependencies để React không chạy lại khi mount.
Đáp án đúng: A

35. Effect tạo setInterval cập nhật đồng hồ, nhưng mỗi lần component được tạo lại thì số bộ đếm tăng. Cần làm gì?
A. Đặt timer id trong state để React tự hủy interval cũ.
B. Dọn interval trong cleanup của effect ở mỗi vòng đời liên quan.
C. Đặt thời gian interval dài hơn để giảm số timer được tạo.
D. Gọi setState ngoài effect để trình duyệt tự đóng timer.
Đáp án đúng: B

36. Effect phụ thuộc vào object options được tạo mới ở mỗi render, khiến kết nối bị ngắt rồi tạo liên tục dù tham số không đổi. Cách khắc phục nào phù hợp?
A. Ổn định dependency hoặc tạo object trong effect từ giá trị gốc.
B. Thêm object options vào state ở mỗi render để ép đồng bộ.
C. Bỏ mọi dependency và chỉ dùng giá trị từ lần render đầu.
D. Dùng ref trống thay cho options và ngừng truyền cấu hình.
Đáp án đúng: A

37. Danh sách 20.000 mục cần lọc tốn nhiều CPU, nhưng dữ liệu và từ khóa không đổi khi mở menu phụ. useMemo nên được dùng thế nào?
A. Dùng useMemo để thay thế hoàn toàn state của danh sách.
B. Dùng useMemo gửi request bất đồng bộ mỗi khi view render.
C. Dùng useMemo để ngăn mọi component con nhận props mới.
D. Ghi nhớ kết quả tính toán dựa trên các dependency thực sự.
Đáp án đúng: D

38. Component cha tạo hàm onSelect mới mỗi lần render và truyền cho con được memo, khiến con vẫn render lại. Cách dùng useCallback nào phù hợp?
A. Thay useCallback bằng useEffect và gọi callback sau mỗi lần render.
B. Giữ tham chiếu callback ổn định theo những dependency cần thiết.
C. Đặt callback trong state rồi sửa trực tiếp khi sự kiện xảy ra.
D. Bỏ danh sách dependency và đọc mọi state ở lần mount đầu.
Đáp án đúng: B

39. Component con được bọc memo nhưng vẫn render khi cha truyền object filter được tạo mới mỗi lần. Vì sao?
A. memo chỉ có tác dụng với các props mang giá trị chuỗi và số.
B. memo bỏ qua toàn bộ props object nên con luôn phải render.
C. memo tự gọi useEffect của cha để cập nhật object filter.
D. So sánh props thấy tham chiếu object mới dù dữ liệu tương đương.
Đáp án đúng: D

40. Một tooltip cần đo kích thước DOM rồi đặt vị trí trước khi người dùng thấy khung hình; đo trong effect thông thường gây nhấp nháy. Hook nào thích hợp?
A. Dùng useMemo để đo DOM trong quá trình tính cây JSX.
B. Dùng useState để đọc DOM ngay trong phần render đầu.
C. Dùng useLayoutEffect khi cần đo và chỉnh bố cục trước paint.
D. Dùng useCallback để đo DOM mỗi lần props được truyền.
Đáp án đúng: C

41. Giá trị khởi tạo state cần tính từ tập dữ liệu rất lớn, nhưng hàm tính bị gọi lại không cần thiết ở các lần render. Cách khai báo nào thích hợp?
A. Gọi hàm tính trong JSX để mọi lần render đều kiểm tra.
B. Gọi hàm tính trước useState trong mỗi lượt render.
C. Truyền hàm khởi tạo vào useState để tính tại bước tạo state.
D. Đưa kết quả tính vào ref rồi ép React đọc lại mỗi sự kiện.
Đáp án đúng: C

42. Một component điều khiển video bên ngoài React theo state isPlaying; khi state đổi, player phải play hoặc pause tương ứng. Đâu là ranh giới hợp lý?
A. Đổi nội dung JSX rồi để trình duyệt tự chọn trạng thái phát.
B. Gọi play trực tiếp trong render mỗi khi component được gọi.
C. Giữ isPlaying trong prop con mà không điều khiển video thật.
D. Dùng effect để đồng bộ đối tượng video với trạng thái React.
Đáp án đúng: D

43. Component gọi setValue(value + 1) vô điều kiện trong thân hàm render, gây vòng render liên tục. Cách sửa nào phù hợp?
A. Thêm memo quanh component để không còn cần kiểm tra state.
B. Thêm key mới cho component ở mỗi lần render lại.
C. Di chuyển cập nhật sang sự kiện hoặc logic đồng bộ có điều kiện.
D. Đưa setValue vào biểu thức JSX để React chỉ chạy một lần.
Đáp án đúng: C

44. Component tạo state name từ props.initialName rồi props đổi nhưng input vẫn giữ tên cũ. Cách hiểu và thiết kế nào đúng?
A. React tự chép props mới vào state nếu key không đổi.
B. Cập nhật props trực tiếp để state bên trong lập tức thay đổi.
C. State chỉ lấy giá trị khởi tạo ban đầu; cần chọn cách đồng bộ rõ.
D. Chuyển state vào ref để input luôn bám theo props tự động.
Đáp án đúng: C

45. Một listener keydown đăng ký trong effect chỉ lúc mount dùng count cũ và tăng sai sau nhiều lần bấm phím. Cách xử lý nào phù hợp?
A. Dùng cập nhật state dạng hàm hoặc phụ thuộc effect đúng với count.
B. Giữ listener cũ rồi thay count bằng biến tạm trong render.
C. Dùng key mới trên nút để buộc listener tự đọc state mới.
D. Gọi useMemo ngoài effect để listener được browser đồng bộ.
Đáp án đúng: A