1. Ứng dụng Expo cần dùng một native module tự viết không có trong Expo Go; môi trường nào phù hợp để thử chức năng này?
A. Expo Go tải thêm module qua Metro khi chạy
B. Web preview thay cho binary Android thực tế
C. Development build có module native riêng
D. Hot reload bổ sung mã native vào Expo Go
Đáp án đúng: C

2. Nhóm thêm plugin cấu hình quyền camera cho dự án Expo và thay đổi native project; bước nào phản ánh cấu hình vào bản build mới?
A. Chạy lại Expo Go sau khi đổi config plugin
B. Cập nhật JS bundle mà chưa rebuild native
C. Tạo lại native project qua quy trình prebuild
D. Khởi động lại Metro bundler sau khi sửa JavaScript
Đáp án đúng: C

3. Trong Expo Router, tệp app/orders/[id].tsx thường ánh xạ tới loại đường dẫn nào khi người dùng mở URL chi tiết đơn?
A. Route modal không chứa tham số điều hướng
B. Route động có tham số id trong path
C. Route chỉ có query parameter mang tên id
D. Route tĩnh dùng tên tệp làm toàn bộ URL
Đáp án đúng: B

4. Một app dùng Expo Router có tab giỏ hàng và trang chi tiết lồng trong tab; cấu trúc nào thích hợp để giữ lịch sử điều hướng riêng?
A. Dùng một màn hình root thay mọi tab khi nhấn
B. Dùng một Stack cha chung cho mọi tab
C. Stack navigator riêng trong mỗi khu vực tab
D. Chuyển tab bằng replace trong Stack chung
Đáp án đúng: C

5. Dự án React Native vừa tích hợp thư viện cần native code, nhưng Fast Refresh vẫn báo không tìm thấy module dù JavaScript đã cập nhật; cần kiểm tra gì?
A. Đường import JavaScript trỏ sai module mới
B. Cache Metro chưa nhận bản mới của package
C. Native binary được build lại với module mới
D. Metro vẫn nạp JavaScript bundle phiên bản cũ
Đáp án đúng: C

6. Một trang React Native muốn nhóm các Text và nút để bố trí, phần tử gốc nào tương ứng với vùng container của giao diện native?
A. View tạo vùng chứa bố cục cho component con
B. Safe-area wrapper chỉ dành cho vùng có notch
C. TextInput tạo vùng bố cục chứa mọi component
D. ScrollView tạo container dù không cần cuộn
Đáp án đúng: A

7. Một nút cần đổi màu trong lúc ngón tay đang ấn và chạy hành động khi thả, component nào cho phép theo dõi trạng thái pressed?
A. TouchableOpacity chỉ đổi độ trong suốt khi ấn
B. Button gốc chỉ cho đổi màu khi chưa nhấn
C. Tap gesture chỉ phát sự kiện sau khi nhận diện
D. Pressable cung cấp trạng thái khi tương tác
Đáp án đúng: D

8. Thiết kế ấn định chiều rộng một ô bằng giá trị 100 trong style React Native; cách hiểu nào phù hợp với hệ tọa độ layout?
A. Giá trị logic không phụ thuộc mật độ điểm ảnh
B. Luôn chiếm đúng 100 phần trăm vùng chứa
C. Luôn tự quy đổi theo kích thước phông hệ thống
D. Luôn đúng 100 pixel phần cứng trên màn hình
Đáp án đúng: A

9. Một View có ba nút con không đặt flexDirection, cách sắp xếp mặc định của React Native Flexbox là gì?
A. Theo cột dọc của container hiện tại
B. Theo lưới ba cột bằng chiều rộng nhau
C. Theo hàng ngang của container hiện tại
D. Chồng tại cùng tọa độ tuyệt đối của cha
Đáp án đúng: A

10. Một hàng nút dùng flexDirection row và muốn phân phối khoảng trống ngang giữa các nút; thuộc tính nào tác động trực tiếp?
A. alignItems theo trục phụ của hàng nút
B. alignSelf trên container chứa cả hàng
C. position absolute trên tất cả nút con
D. justifyContent trên trục chính của hàng
Đáp án đúng: D

11. Một cột biểu mẫu cần căn giữa các input theo chiều ngang trong View có flexDirection column; thuộc tính nào phù hợp?
A. flexWrap trên trục chính của cột
B. aspectRatio của từng ô input trong cột
C. justifyContent trên trục ngang của cột
D. alignItems trên trục ngang của cột
Đáp án đúng: D

12. Một trang hiển thị tốt trên điện thoại rộng nhưng bị tràn khi màn hình hẹp và phông chữ lớn; thay đổi nào phù hợp nhất?
A. Khóa xoay màn hình để tránh thay đổi layout
B. Dùng layout linh hoạt và kiểm thử text scale
C. Giữ kích thước cố định trên mọi máy đã thử
D. Ẩn nhãn có nội dung dài hơn kích thước ô
Đáp án đúng: B

13. Trên điện thoại có tai thỏ, nút Back của app bị che bởi vùng camera; phương án bố cục nào đáng ưu tiên?
A. Tăng zIndex của nút Back lên mức rất cao
B. Giảm opacity của thanh điều hướng hệ thống
C. Dùng safe-area insets cho vùng nội dung
D. Dùng position absolute cho mọi nút trên màn
Đáp án đúng: C

14. Một Image hiển thị ảnh từ URL nhưng không có kích thước tính được trong layout và ảnh không xuất hiện; cần xác định gì đầu tiên?
A. Định dạng URL và header khi tải tệp ảnh
B. Chiều rộng và chiều cao hiệu lực của ảnh
C. Trạng thái cache và thời điểm tải URI ảnh
D. Thuộc tính resizeMode của component ảnh
Đáp án đúng: B

15. Một danh sách 15.000 bản ghi đang render bằng ScrollView và ứng dụng giật khi mở trang; lựa chọn nào hợp lý để giảm số item phải dựng?
A. FlatList dựng item theo vùng nhìn thấy
B. ScrollView với vùng hiển thị được cắt bớt
C. ScrollView kèm memo hóa các item đã dựng
D. ScrollView chỉ giới hạn chiều cao vùng xem
Đáp án đúng: A

16. Sau khi sắp xếp danh sách đơn, giá trị ô nhập trong các hàng bị chuyển sang đơn khác; keyExtractor nên dựa vào gì?
A. Dùng số index hiện tại sau khi sắp xếp list
B. Thời điểm component bắt đầu được render
C. ID ổn định của từng đơn trong dữ liệu
D. Tên người vận hành đang xem danh sách
Đáp án đúng: C

17. FlatList nhận mảng data giữ nguyên tham chiếu nhưng mỗi hàng phụ thuộc ID được chọn ở bên ngoài; cơ chế nào giúp list biết trạng thái này đổi?
A. Chuyển renderItem thành hàm không tham số
B. Đặt selectedId trong extraData của FlatList
C. Đặt initialNumToRender bằng độ dài mảng
D. Thay keyExtractor thành số thứ tự hàng
Đáp án đúng: B

18. Danh sách có chiều cao mỗi hàng cố định và cần cuộn tới một vị trí rất xa bằng scrollToIndex; tối ưu nào hỗ trợ tính offset?
A. Bọc FlatList trong nhiều View absolute
B. Dùng keyExtractor là vị trí index hiện tại
C. Tắt toàn bộ cơ chế ảo hóa trong FlatList
D. Cung cấp getItemLayout theo chiều cao hàng
Đáp án đúng: D

19. Một hàng đơn trong state bị sửa trực tiếp bên trong mảng rồi gọi setter cùng tham chiếu cũ, khiến màn hình không cập nhật; nên thay đổi gì?
A. Tạo mảng mới và item mới khi cập nhật
B. Gán lại phần tử rồi dùng lại mảng cũ
C. Chuyển mảng sang useRef rồi sửa trực tiếp
D. Gọi setter với cùng mảng item đã thay đổi
Đáp án đúng: A

20. Khi nút tăng số lượng được nhấn nhanh nhiều lần và cập nhật dựa trên state trước đó, dạng cập nhật nào tránh đọc giá trị cũ?
A. Dùng effect để tăng sau khi state đã render
B. Gọi setter với giá trị state từ closure cũ
C. Gọi setter nhiều lần với cùng biến cũ
D. Dùng functional updater nhận state hiện hành
Đáp án đúng: D

21. Một màn hình đăng ký listener kết nối trong useEffect nhưng mỗi lần chuyển đi rồi quay lại có thêm callback trùng; cần kiểm tra gì?
A. Đăng ký listener mỗi lần màn hình focus
B. Effect chỉ đăng ký khi mảng deps rỗng
C. Hàm cleanup hủy subscription của effect
D. Tạo lại callback trong mỗi lần render
Đáp án đúng: C

22. Một component dùng biến đếm request đang chạy nhưng không muốn mỗi lần thay số đếm đều gây render; hook nào phù hợp lưu tham chiếu biến đổi?
A. useState luôn ngăn mọi lần render kế tiếp
B. useRef giữ giá trị mutable qua các render
C. useEffect lưu giá trị sau khi component hủy
D. useMemo bắt buộc tạo giá trị mới mỗi frame
Đáp án đúng: B

23. Một màn hình lọc danh sách lớn tốn nhiều CPU dù danh sách nguồn và bộ lọc không đổi, cơ chế nào có thể lưu kết quả tính?
A. useMemo cho phép ghi nhớ dữ liệu dẫn xuất
B. useRef tự tính lại danh sách khi props đổi
C. useEffect thay thế mọi phép tính đồng bộ
D. useCallback luôn chạy bộ lọc ở UI thread
Đáp án đúng: A

24. Một component hàng đã dùng React.memo nhưng vẫn render lại vì callback onPress mới được tạo sau mỗi render cha; cân nhắc nào phù hợp?
A. useRef thay thế lời gọi onPress của nút
B. useCallback giữ tham chiếu hàm khi cần
C. useState tạo lại handler sau mọi sự kiện
D. useEffect luôn đổi tên hàm sau khi mount
Đáp án đúng: B

25. Một thay đổi theme trong Context khiến cả bảng hàng nghìn dòng subscribe trực tiếp vào Context đều render lại; hướng kiểm tra nào phù hợp?
A. Thu hẹp phạm vi Context cần subscribe
B. Chuyển mọi item thành component có state riêng
C. Gộp thêm trạng thái vào cùng một Context
D. Dùng React.memo mà vẫn subscribe Context
Đáp án đúng: A

26. Trang tìm kiếm gửi request theo từ khóa, nhưng phản hồi cũ đến sau và ghi đè kết quả mới; cách kiểm soát nào phù hợp?
A. Hủy hoặc bỏ qua phản hồi của request cũ
B. So thời điểm request bắt đầu thay vì lúc nhận
C. Đặt timeout cố định nhưng không hủy request
D. Debounce nhưng vẫn chấp nhận phản hồi cũ
Đáp án đúng: A

27. Một màn hình hiển thị dữ liệu từ API nhưng lần đầu gặp lỗi mạng lại hiện Không có bản ghi như thể API đã trả danh sách rỗng; cần phân biệt gì?
A. Đánh dấu lỗi khi JSON không thể parse được
B. Dùng danh sách rỗng biểu diễn mọi lỗi mạng
C. Gộp loading với rỗng khi chưa nhận data
D. Trạng thái loading, lỗi và kết quả rỗng
Đáp án đúng: D

28. Một trang chat cần làm mới dữ liệu mỗi lần người dùng quay lại màn hình trong Stack, ngay cả khi component chưa unmount; hook nào phù hợp hơn effect chỉ chạy lúc mount?
A. useMemo theo trạng thái focus của route
B. useRef để thay callback sự kiện focus
C. useFocusEffect theo trạng thái focus của route
D. useCallback để tự điều hướng khi mount
Đáp án đúng: C

29. Sau khi đăng nhập, người dùng bấm Back và quay lại màn hình nhập mật khẩu còn dữ liệu cũ; hành vi điều hướng nào phù hợp?
A. Giữ route đăng nhập ngay dưới trang chủ
B. Mở modal đăng nhập chồng lên trang hiện tại
C. Thay hoặc reset route đăng nhập khỏi stack
D. Push thêm một bản màn hình đăng nhập vào stack
Đáp án đúng: C

30. Ứng dụng có tab Đơn hàng và Hồ sơ, mỗi tab chứa nhiều màn hình con; yêu cầu khi đổi tab phải giữ lịch sử riêng, thiết kế nào phù hợp?
A. Dùng state theme để ghi nhận vị trí màn hình
B. Mỗi tab chỉ có một route và xóa mọi lịch sử
C. Dùng một stack toàn cục không có phân nhóm tab
D. Mỗi tab có navigator con quản lý stack riêng
Đáp án đúng: D

31. Một deep link mở trang chi tiết đơn khi app chưa đăng nhập, nhưng sau login người dùng bị đưa về trang chủ; cần lưu và kiểm tra gì?
A. Luôn đưa người dùng về trang chủ sau login
B. Đặt mọi deep link thành route công khai
C. Đích điều hướng hợp lệ sau khi xác thực
D. Mở thẳng trang đích trước khi kiểm tra quyền
Đáp án đúng: C

32. Một trang truyền toàn bộ object đơn hàng qua navigation params, nhưng dữ liệu trên server đã đổi khi người dùng trở lại; cách thiết kế nào giúp lấy dữ liệu hiện thời?
A. Truyền ID đơn và tải lại theo ID khi cần
B. Truyền index hàng trong FlatList của lượt trước
C. Truyền tham chiếu hàm setState vào route
D. Truyền object để dùng như nguồn dữ liệu vĩnh viễn
Đáp án đúng: A

33. Một màn hình phải giữ lựa chọn bộ lọc khi app bị hệ điều hành kết thúc và mở lại; nơi lưu nào phù hợp hơn state thuần của component?
A. Gắn lựa chọn vào style của ScrollView khi mở lại
B. Giữ useState trong component của màn hình
C. Lưu bộ lọc vào biến local trong callback onPress
D. Lưu lựa chọn vào storage bền vững phù hợp
Đáp án đúng: D

34. TextInput cần hiển thị giá trị số điện thoại từ state và cập nhật khi người dùng nhập; kết hợp prop nào phù hợp?
A. defaultValue và onFocus của TextInput
B. value và onChangeText của TextInput
C. placeholder và onSubmitEditing của input
D. keyboardType và autoCorrect của input
Đáp án đúng: B

35. Biểu mẫu đăng ký muốn chỉ hiện lỗi bắt buộc sau khi người dùng chạm rồi rời trường, cần theo dõi trạng thái nào?
A. Dựa vào trạng thái focus hiện tại của field
B. Giá trị field và trạng thái touched
C. Hiển thị lỗi ngay khi tạo form chưa nhập
D. Dựa vào trạng thái submit của toàn form
Đáp án đúng: B

36. Khi người dùng bấm Lưu hai lần trong lúc API xử lý, ứng dụng phát sinh hai đơn trùng; cơ chế ứng dụng nào giảm yêu cầu gửi lặp?
A. Ẩn nút ngay sau khi server phản hồi yêu cầu
B. Giữ nút hoạt động để tăng phản hồi nhanh hơn
C. Khóa thao tác khi submitting và dùng idempotency
D. Dùng debounce mà không có bảo vệ API
Đáp án đúng: C

37. Bàn phím ảo xuất hiện che nút xác nhận của form trên thiết bị Android nhỏ; thành phần nào thường giúp điều chỉnh vùng hiển thị?
A. Đổi chiều cao container mà bỏ qua bàn phím
B. KeyboardAvoidingView kết hợp vùng cuộn
C. Đặt form trong View có chiều cao cố định
D. Cuộn form nhưng không cập nhật keyboard insets
Đáp án đúng: B

38. Một ứng dụng Android cần can thiệp nút Back phần cứng để cảnh báo dữ liệu chưa lưu; cơ chế nào phù hợp và phải dọn khi rời màn hình?
A. BackHandler listener với cleanup phù hợp
B. Ghi cờ cảnh báo Back trong navigation params
C. Gắn BackHandler mỗi lần component render
D. Keyboard listener chỉ khi bàn phím đang mở
Đáp án đúng: A

39. Một lệnh fetch nhận HTTP 404 nhưng Promise vẫn được resolve, khiến ứng dụng hiểu nhầm là thành công; cần kiểm tra gì?
A. Kiểm tra response.ok hoặc status HTTP
B. Dựa vào số byte có trong phần JSON phản hồi
C. Bắt lỗi mạng từ Promise fetch mà không xét status
D. Kiểm tra response.headers thay vì HTTP status
Đáp án đúng: A

40. Nút Sửa đã được ẩn với nhân viên thường nhưng API vẫn chấp nhận yêu cầu sửa trực tiếp; ranh giới cần kiểm tra ở đâu?
A. Tính năng ẩn nút trong component React
B. Màu trạng thái nút ở màn hình chính
C. Thứ tự tab của navigator ứng dụng
D. Authorization tại API theo tài nguyên
Đáp án đúng: D

41. Một ứng dụng xem đơn offline nhưng thông tin tồn kho có thể đã đổi khi không có mạng; trạng thái UI nào cần thể hiện?
A. Dữ liệu cache và thời điểm đồng bộ gần nhất
B. Hiển thị trạng thái Wi-Fi thay cho độ mới của cache
C. Gắn nhãn dữ liệu mới nhất cho mọi bản cache
D. Dữ liệu offline luôn là kết quả server mới nhất
Đáp án đúng: A

42. Ứng dụng giữ token phiên trong vùng lưu cục bộ không mã hóa và lưu theme cùng nơi; với token nhạy cảm nên cân nhắc gì?
A. Navigation params giữ token qua mỗi route
B. Dùng SecureStore của hệ điều hành
C. AsyncStorage thuần để dùng chung với theme
D. Biến module JavaScript chia sẻ mọi màn hình
Đáp án đúng: B

43. Giao diện iOS có khoảng cách và hành vi widget khác Android, nhưng cùng một quyết định UI cần thay theo hệ điều hành; API nào phù hợp?
A. Dimensions.get tự phân quyền truy cập hệ thống
B. StyleSheet.create chỉ hoạt động trên Android
C. NavigationContainer tự sửa mọi native style
D. Platform.select phân nhánh giá trị theo OS
Đáp án đúng: D

44. Ứng dụng Expo cần chụp ảnh trên iOS nhưng bản phát hành bị từ chối vì thiếu mô tả mục đích dùng camera; cần rà gì?
A. Đặt khai báo quyền trong component React
B. Cấu hình quyền Android mà không bổ sung iOS
C. Cấu hình khai báo quyền cho từng nền tảng
D. Xin quyền camera ở runtime thay vì khai báo iOS
Đáp án đúng: C

45. Một thao tác vuốt ngang thẻ cần theo dõi quãng dịch chuyển liên tục và nhận biết khi kết thúc cử chỉ; giải pháp nào phù hợp?
A. LongPressGesture chỉ đo thời gian giữ
B. Pressable chỉ nhận onPress đơn giản của nút
C. Pan gesture qua React Native Gesture Handler
D. Tap gesture ghi nhận lúc chạm kết thúc
Đáp án đúng: C

46. Thẻ sản phẩm nhận thao tác vuốt trong một ScrollView dọc, người dùng kéo dọc lại kích hoạt xóa thẻ; cần phân tích gì?
A. Để cả pan và scroll nhận mọi hướng kéo
B. Ưu tiên gesture và ngưỡng kích hoạt
C. Tăng ngưỡng pan nhưng không phân biệt hướng
D. Chặn luôn scroll dọc để giữ thao tác vuốt
Đáp án đúng: B

47. Một hoạt ảnh kéo theo ngón tay chạy không mượt vì liên tục gọi setState qua JavaScript mỗi frame; công nghệ nào giúp đưa xử lý phù hợp sang UI thread?
A. Gửi vị trí cử chỉ tới dịch vụ mỗi frame
B. Gọi setState khi tọa độ thay đổi mỗi frame
C. Animated JS driver tính tọa độ qua JS
D. Reanimated worklet cho cập nhật hoạt ảnh
Đáp án đúng: D

48. Một hoạt ảnh Animated có dùng native driver muốn thay đổi thuộc tính bố cục width theo mỗi frame; giới hạn nào cần nhận diện?
A. Native driver ưu tiên transform và opacity
B. Native driver tự chuyển layout sang CSS
C. Native driver tự hỗ trợ mọi thuộc tính layout
D. Native driver chỉ chạy khi không có gesture
Đáp án đúng: A

49. Một menu cần mở theo thời gian cố định 250 ms và không mô phỏng quán tính vật lý; kiểu điều khiển hoạt ảnh nào phù hợp?
A. Spring animation chỉ dựa trên stiffness
B. Decay animation dựa trên vận tốc ban đầu
C. Pan gesture tự chạy hoạt ảnh sau khi thả
D. Timing animation với khoảng thời gian xác định
Đáp án đúng: D

50. Ứng dụng có hoạt ảnh trang trí liên tục nhưng người dùng bật cài đặt giảm chuyển động của hệ thống; nên xử lý gì?
A. Tăng frame rate thay vì giảm chuyển động
B. Bỏ nhãn accessibility của các nút nhấn
C. Luôn chạy đủ hoạt ảnh vì cùng layout
D. Tôn trọng Reduce Motion và giảm hoạt ảnh
Đáp án đúng: D

51. Một nút chỉ chứa icon giỏ hàng, VoiceOver đọc nó là nút không có tên; bổ sung nào giúp nêu rõ mục đích thao tác?
A. Gán nhãn và vai trò accessibility
B. Đặt accessibilityHint thay cho nhãn nút
C. Đặt testID nhưng bỏ nhãn dành cho đọc màn hình
D. Đặt accessible mà không gán tên cho nút
Đáp án đúng: A

52. Một nút biểu tượng nhỏ khó chạm trên màn hình có mật độ điểm ảnh cao nhưng không muốn thay đổi kích thước bố cục; prop nào phù hợp?
A. opacity mở rộng vùng chạm mà không đổi bố cục
B. zIndex tự động tăng vùng nhận cử chỉ
C. elevation thay vùng chạm trên hai nền tảng
D. hitSlop mở rộng vùng chạm xung quanh nút
Đáp án đúng: D

53. Ứng dụng có ngôn ngữ giao diện từ phải sang trái, nhưng hàng điều hướng vẫn cố định hướng trái sang phải; nên kiểm tra điều gì?
A. Đảo thứ tự icon nhưng giữ marginLeft cũ
B. Đổi locale mà giữ toàn bộ paddingLeft cũ
C. Bố cục theo RTL và giá trị start/end
D. Đổi textAlign nhưng giữ nguyên hướng flex
Đáp án đúng: C

54. Một đoạn mô tả có style văn bản khác nhau giữa các phần từ mà nhóm đang đặt View lồng bên trong Text; cấu trúc nào phù hợp hơn?
A. Lồng các Text thành phần trong một Text cha
B. Dùng TextInput readOnly cho từng đoạn văn
C. Lồng mọi View giữa các từ trong một Text
D. Tách từng đoạn thành Text anh em trong View
Đáp án đúng: A

55. Bài test muốn xác minh người dùng nhấn nút Gửi và thông báo thành công xuất hiện, hướng kiểm thử component nào phù hợp?
A. Unit test handler nhưng không render kết quả UI
B. Snapshot màn hình trước thao tác nhấn nút
C. Mock event nhưng không kiểm tra thông báo
D. Testing Library kiểm tra tương tác giao diện
Đáp án đúng: D

56. Một form gọi API có trạng thái loading, lỗi và thành công, bộ test nào giúp phát hiện hiển thị sai khi mạng thất bại?
A. Mock API luôn trả thành công trong mọi bài test
B. Mock API cho loading, error và success
C. Assert handler gọi nhưng bỏ qua state giao diện
D. Snapshot form trước khi giả lập lỗi API
Đáp án đúng: B

57. Một luồng người dùng đăng nhập, chuyển tab, điền form và trở lại màn hình cũ cần kiểm tra cả điều hướng; loại test nào phù hợp?
A. Widget test riêng từng trang không qua navigation
B. E2E trên thiết bị hoặc trình giả lập thực
C. Unit test duy nhất cho một hàm định dạng
D. Snapshot của trang login chưa tương tác
Đáp án đúng: B

58. Ứng dụng hoạt động khi thử trong trình giả lập Android nhưng bàn phím, safe area và thao tác Back lỗi trên iOS thực; cách xác minh phù hợp?
A. Chạy thêm unit test trên máy host cho Android
B. Tắt Fast Refresh để đo giao diện trên Metro
C. Kiểm thử luồng trên cả Android và iOS đích
D. Dựa vào ảnh chụp layout Android đã có
Đáp án đúng: C

59. Thao tác vuốt thẻ bị giật dù API và render danh sách đều nhanh, phép đo nào giúp phân biệt nghẽn JavaScript với UI thread?
A. Profile riêng thời gian API của thao tác vuốt
B. Đo JS/UI FPS và trace hoạt ảnh khi thao tác
C. Dùng log JS để ước lượng FPS native UI
D. Đo số render React mà không quan sát UI FPS
Đáp án đúng: B

60. Một chức năng chạy được trong Expo Go nhưng hỏng ở bản phát hành Android/iOS vì quyền và native config khác nhau; bước nào cần thiết trước bàn giao?
A. Chạy Metro với cấu hình giống production giả lập
B. Smoke test trên bản build phát hành đích
C. Thử chức năng qua Expo Go ở môi trường dev
D. Kiểm tra permission bằng bản build web
Đáp án đúng: B
