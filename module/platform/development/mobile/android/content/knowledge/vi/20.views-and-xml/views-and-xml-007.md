# Xử lý chạm và cung cấp thông tin tiếp cận cho custom view trên Android

## Mục tiêu học tập

Trong ứng dụng **Android bằng Kotlin và Jetpack Compose**, phần lớn màn hình có thể dùng những thành phần UI có sẵn. Tuy nhiên, đôi khi bạn cần một thành phần **Android View tự vẽ bằng Canvas**: công tắc yêu thích hình đặc biệt, biểu đồ tiến độ đọc, thanh chọn thời điểm hoặc một bản đồ tương tác. Với custom view, **vẽ được** và **chạm được** chưa đủ. Thành phần còn phải hỗ trợ người dùng dùng **TalkBack, bàn phím vật lý, Switch Access** và những công cụ hỗ trợ tiếp cận khác.

Bài học thuộc chương **Views và XML** tập trung vào hai trách nhiệm có liên quan nhưng không đồng nhất:

1. **Xử lý chạm đúng vòng đời** qua **MotionEvent**, **onTouchEvent**, phân biệt tap và gesture, ngưỡng di chuyển và hành động hủy.
2. **Cung cấp ngữ nghĩa truy cập**: tên, vai trò, trạng thái và hành động cho accessibility; với custom view vẽ nhiều phần tử, tạo **virtual accessibility nodes** thay vì chỉ cho TalkBack đọc toàn bộ hình như một khối.

Tình huống xuyên suốt là ứng dụng ghi chú Android: một ô chọn **Yêu thích** được vẽ bằng Canvas, có thể kích hoạt bằng chạm, bàn phím hoặc TalkBack; một biểu đồ gồm nhiều ghi chú có thể chọn từng mục. Kết quả thao tác có thể gửi tới **ViewModel/StateFlow**, ghi vào **Room** và được đồng bộ qua **WorkManager** theo quy tắc ứng dụng. Custom view không tự thực hiện công việc nền hoặc truy cập database khi xử lý sự kiện chạm.

Sau bài học, bạn có thể:

- Hiểu thứ tự **ACTION_DOWN → ACTION_MOVE → ACTION_UP** và nhánh **ACTION_CANCEL**, cùng những sự kiện đa chạm.
- Cài đặt **performClick()** đúng cách để không bỏ qua thao tác accessibility và phím bấm.
- Tách **vùng chạm** khỏi hình vẽ, xét mục tiêu ít nhất khoảng **48dp × 48dp** và **touch slop**.
- Định nghĩa **contentDescription**, **checkable/checked**, **selected**, **enabled**, cùng hành động Click phù hợp.
- Dùng **AccessibilityDelegateCompat** cho view đơn và **ExploreByTouchHelper** cho nhiều thành phần được vẽ chung một View.
- Phân biệt **input focus** với **accessibility focus**, xử lý khả năng sử dụng qua bàn phím và TalkBack.
- Gắn View vào layout XML, **AndroidView** trong Compose và chủ sở hữu state bên ngoài.
- Thiết lập các phép thử hành vi, tiếp cận và kịch bản đặc biệt trên Emulator/thiết bị.

> **Phạm vi ví dụ:** Các tài nguyên R.string/R.color/R.id và package Kotlin trong bài là ví dụ; khi tích hợp phải khai báo tương ứng. Snippet kiến trúc ở phần cuối minh họa luồng sự kiện, không phải một ứng dụng Gradle hoàn chỉnh. Các bài test cần cấu hình instrumentation và dependency theo phiên bản Android/AndroidX đang sử dụng.

## 1. Custom view khác gì thành phần có sẵn?

**Android View** là thành phần trong hệ thống giao diện truyền thống, thường được khai báo trong XML hoặc tạo bằng Kotlin/Java. **Compose** mô tả UI theo kiểu khai báo nhưng vẫn có thể nhúng Android View bằng **AndroidView**.

Ví dụ sử dụng View có sẵn:

~~~xml
<CheckBox
    android:id="@+id/favoriteCheckbox"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="@string/favorite_label" />
~~~

Một **CheckBox** hệ thống đã có nhiều hành vi quan trọng: phản hồi click, trạng thái checked, hành động accessibility, keyboard focus và các semantics quen thuộc. Nếu nhu cầu chỉ là một lựa chọn Boolean, hãy ưu tiên CheckBox hoặc thành phần Material tương đương.

Bạn thực sự cần **custom view** khi:

- Nội dung có hình dạng, phối cảnh hoặc thao tác phức tạp không thể biểu diễn hợp lý bằng component chuẩn.
- Một vùng Canvas cần vẽ đồ thị, timeline, sơ đồ, các vùng chọn động hoặc một icon có hành vi được thiết kế riêng.
- Ứng dụng bảo trì UI XML/Views cũ và cần một thành phần dùng chung qua nhiều màn hình.
- Một SDK/thiết bị cung cấp một vùng vẽ đặc thù nhưng vẫn phải tham gia cây View/Accessibility của Android.

**Đánh đổi:** khi chọn tự vẽ bằng Canvas, bạn nhận trách nhiệm về hit testing, trạng thái pressed, nội dung accessibility, focus, kích thước và kiểm thử. Nếu chỉ thay đổi màu/bo góc của CheckBox, thường nên **tùy biến drawable/style/tint** thay vì viết lại toàn bộ hành vi.

### Sơ đồ trách nhiệm

~~~mermaid
flowchart TD
    USER["Chạm / bàn phím / TalkBack"] --> VIEW["Custom View<br/>hit test + semantics"]
    VIEW --> CALLBACK["Sự kiện có ý nghĩa<br/>onFavoriteChangeRequested"]
    CALLBACK --> OWNER["Activity/Fragment hoặc ViewModel"]
    OWNER --> DATA["Repository/Room"]
    OWNER --> STATE["UI state hiện hành"]
    STATE --> VIEW
    DATA --> SYNC["WorkManager<br/>đồng bộ khi cần"]
~~~

**View chịu trách nhiệm tương tác và hiển thị; chủ sở hữu chịu trách nhiệm dữ liệu.** Quy tắc này giúp cùng một custom view có thể xuất hiện trong Fragment/XML hoặc Compose mà không buộc mỗi bản phải mở Room trực tiếp.

## 2. Vòng đời của một cử chỉ chạm

Android gọi **onTouchEvent(event: MotionEvent)** khi sự kiện được chuyển đến View. Với một cú tap đơn, thứ tự thường là:

~~~text
ACTION_DOWN  →  ACTION_MOVE*  →  ACTION_UP
       ↑          ↑               ↑
   đặt mốc   ngón tay dịch     kết thúc
~~~

Ký hiệu **MOVE*** nghĩa là có thể có 0, 1 hoặc nhiều lần MOVE.

Các loại action quan trọng:

| MotionEvent action | Ý nghĩa thực tế | Điều custom view cần làm |
|---|---|---|
| **ACTION_DOWN** | Ngón tay đầu tiên chạm | Hit-test, bắt đầu theo dõi gesture, hiển thị pressed nếu phù hợp |
| **ACTION_MOVE** | Điểm chạm thay đổi | Cập nhật trạng thái, phân biệt tap với drag, xét touch slop |
| **ACTION_UP** | Ngón tay cuối rời màn hình | Nếu vẫn là tap hợp lệ, kích hoạt qua **performClick()** |
| **ACTION_CANCEL** | Gesture bị hủy vì parent/system/gesture khác | Xóa trạng thái pressed, không click, giải phóng theo dõi |
| **ACTION_POINTER_DOWN** | Ngón thứ hai trở lên chạm | Quyết định hỗ trợ pinch/drag hay hủy tap đơn |
| **ACTION_POINTER_UP** | Một ngón trong nhiều ngón rời màn hình | Dùng pointer ID để quản lý nếu hỗ trợ multi-touch |

**Điểm dễ nhầm:** **ACTION_CANCEL không phải ACTION_UP**. Nếu sự kiện bị ViewGroup cha chiếm để cuộn, hoặc hệ thống hủy gesture, View con không được coi đó là một tap thành công. Nút bị nhấn trong lúc cuộn không nên tự kích hoạt.

### action và actionMasked

Dùng **event.actionMasked** khi phân biệt loại action, nhất là với multi-touch; các bit của **action** có thể mang thông tin chỉ số pointer. Khi xử lý nhiều ngón, dùng **event.actionIndex** để lấy pointer tương ứng và **getPointerId(index)** để theo dõi một ngón ổn định qua các sự kiện.

### Hệ tọa độ

Trong **onTouchEvent**, **event.x/event.y** thường là tọa độ cục bộ của View. Khi so vùng chạm với **width/height** hoặc hình vẽ của View, dùng cùng hệ tọa độ này. **rawX/rawY** là tọa độ màn hình, không nên so trực tiếp với một **Rect** tính theo tọa độ View.

Ví dụ hit-test:

~~~kotlin
fun isInsideView(x: Float, y: Float): Boolean =
    x >= 0f && x < width &&
    y >= 0f && y < height
~~~

Với View có hình vẽ nhỏ nằm giữa vùng 48dp, **đừng giới hạn tap chỉ trong hình vẽ 20dp** nếu toàn bộ View được thiết kế là vùng chạm. Hit-test phụ thuộc mục đích tương tác chứ không buộc trùng biên dạng pixel của hình.

### Giá trị trả về Boolean

**onTouchEvent** trả **true** khi sự kiện đã được xử lý. Với custom View xử lý tap, thường cần nhận **ACTION_DOWN** và trả true để theo dõi các sự kiện tiếp theo trong cùng gesture. Nếu DOWN trả false, View có thể không nhận chuỗi MOVE/UP như bạn mong muốn.

Ngược lại, đừng trả true vô điều kiện ở một View phủ toàn màn hình nếu nó không phải vùng tương tác; làm vậy có thể chặn scroll và click của các thành phần bên dưới.

## 3. Tap, touch slop, drag và tương tác của ViewGroup cha

Người dùng khó giữ ngón tay đứng yên từng pixel. **Touch slop** là ngưỡng Android cung cấp để phân biệt dịch chuyển rất nhỏ trong một tap với thao tác có thể trở thành drag/scroll.

~~~kotlin
val touchSlop = ViewConfiguration
    .get(context)
    .scaledTouchSlop
~~~

**scaledTouchSlop** là số pixel tương ứng với cấu hình thiết bị. Đừng tự quyết định “dịch quá 2px là drag” trên tất cả mật độ và thiết bị.

Có ít nhất hai chiến lược:

1. **Nút/ô chọn**: nếu di chuyển ra quá xa, hủy trạng thái tap; chỉ click khi ACTION_UP hợp lệ.
2. **Slider, đồ thị kéo**: sau khi vượt slop, chuyển sang drag, cập nhật giá trị theo chuyển động và không gọi click kết thúc như một tap bình thường.

Khi View con ở trong **RecyclerView**, **NestedScrollView** hoặc một ViewGroup có cuộn, parent có thể intercept gesture. Một View chỉ xử lý tap nên **cho parent được nhận cuộn** khi người dùng vuốt. Với vùng drag ngang thật sự, View có thể gọi **parent.requestDisallowInterceptTouchEvent(true)** khi đã xác định gesture ngang, nhưng không gọi luôn ở ACTION_DOWN nếu điều đó làm hỏng khả năng cuộn dọc.

**ACTION_CANCEL** là tín hiệu quan trọng: khi parent chiếm gesture hoặc Android hủy, phải reset pressed và không kích hoạt callback.

### GestureDetector phù hợp khi nào?

Khi View cần nhận biết thêm **double tap**, **long press**, **fling** hay các loại gesture chuẩn, có thể dùng **GestureDetector** thay vì tự viết máy trạng thái phức tạp.

~~~kotlin
private val detector = GestureDetector(
    context,
    object : GestureDetector.SimpleOnGestureListener() {
        override fun onDown(e: MotionEvent): Boolean = true

        override fun onSingleTapUp(e: MotionEvent): Boolean {
            performClick()
            return true
        }

        override fun onLongPress(e: MotionEvent) {
            onLongPressRequested?.invoke()
        }
    }
)
~~~

Đây là **mẩu khai báo trong lớp View** với callback **onLongPressRequested** do dự án định nghĩa. Khi dùng detector, chuyển các MotionEvent đến **detector.onTouchEvent(event)** từ View của bạn. Cần đảm bảo **không đồng thời gọi performClick** trong cả GestureDetector và một nhánh ACTION_UP riêng, nếu không một tap có thể kích hoạt hai lần.

GestureDetector **không thay thế accessibility semantics**. Dù nó nhận đúng một tap, TalkBack/keyboard vẫn cần **performClick**, node action và nhãn rõ ràng.

## 4. Chuẩn chạm tối thiểu và khác biệt với hình vẽ

Một icon có thể chỉ có kích thước hiển thị 24dp, nhưng vùng tương tác nên đủ lớn để người dùng dễ nhấn. Một mục tiêu thường dùng theo Material/Android là **ít nhất khoảng 48dp × 48dp** cho hành động chạm.

~~~text
       Vùng View / vùng chạm khoảng 48dp
       ┌──────────────────────────┐
       │                          │
       │       ┌──────────┐       │
       │       │ biểu tượng│      │
       │       │   24dp   │       │
       │       └──────────┘       │
       │                          │
       └──────────────────────────┘
~~~

**24dp của icon không đủ để quyết định kích thước vùng hit.** Có thể giải quyết bằng:

- Cho View có kích thước tối thiểu 48dp và vẽ icon ở giữa.
- Tăng vùng nhận chạm bằng **TouchDelegate** từ parent khi không thể đổi kích thước View.
- Với Compose, dùng component/Modifier đáp ứng chính sách minimum touch target phù hợp.

### XML dành vùng chạm

~~~xml
<com.example.notes.ui.FavoriteToggleView
    android:id="@+id/favoriteToggle"
    android:layout_width="48dp"
    android:layout_height="48dp"
    android:contentDescription="@string/favorite_label"
    android:clickable="true"
    android:focusable="true" />
~~~

Đây là ví dụ của **layout XML**, giả định custom class tồn tại ở package đã khai báo và có constructor phù hợp để inflate từ XML.

Đừng khóa kích thước 48dp bất kể mọi bố cục. 48dp là **mức gợi ý tối thiểu**, còn vùng cần có thể lớn hơn khi font scale, target density hoặc ngữ cảnh người dùng đòi hỏi. Nhiều View quá sát nhau dù đủ 48dp vẫn khó dùng nếu mục tiêu tiếp xúc chồng lấn.

### Khi dùng TouchDelegate

~~~kotlin
parentView.post {
    val hitRect = Rect()
    favoriteView.getHitRect(hitRect)

    val extra = (12 * parentView.resources
        .displayMetrics.density).toInt()

    hitRect.inset(-extra, -extra)
    parentView.touchDelegate = TouchDelegate(
        hitRect,
        favoriteView
    )
}
~~~

**Lưu ý triển khai:** đoạn trên giả định **parentView** là parent trực tiếp của favoriteView và đã layout xong. **getHitRect** trả tọa độ theo parent; vùng delegate phải được xác định trong cùng hệ tọa độ. Một parent chỉ có một thuộc tính **touchDelegate** thông thường: nếu gán liên tiếp cho nhiều child sẽ ghi đè delegate trước, trừ khi sử dụng cơ chế composite phù hợp. Đừng mở rộng target làm các vùng chạm của hai nút chồng nhau mà không có quy tắc ưu tiên.

**TouchDelegate chủ yếu giải quyết hit testing; không tự tạo semantics chuẩn cho một custom view.** TalkBack cần nhãn, vai trò, state và action ở View đích.

## 5. performClick là điểm chung của chạm, phím và accessibility

Một custom view có thể bắt chạm hoàn hảo nhưng vẫn **không thể được kích hoạt bằng TalkBack** nếu logic chỉ nằm trực tiếp trong ACTION_UP.

Ví dụ **chưa tốt**:

~~~kotlin
override fun onTouchEvent(event: MotionEvent): Boolean {
    if (event.actionMasked == MotionEvent.ACTION_UP) {
        favorite = !favorite
        invalidate()
        return true
    }
    return true
}
~~~

Lỗi tiềm ẩn:

- Không xét DOWN hợp lệ, MOVE ra ngoài, CANCEL hoặc nhiều ngón.
- Không gọi **performClick()**, nên một accessibility service hoặc bàn phím kích hoạt click có thể bỏ qua logic.
- Nếu view chỉ đổi màu mà không cập nhật node semantics, TalkBack có thể không biết trạng thái mới.
- Không có callback gửi sự kiện lên chủ sở hữu state màn hình.

Cách đúng cho một **View có ngữ nghĩa Click** là định nghĩa logic kích hoạt trong **performClick()**, rồi gọi hàm ấy từ tap hợp lệ:

~~~kotlin
override fun performClick(): Boolean {
    if (!isEnabled) return false

    super.performClick() // Gửi sự kiện click theo hợp đồng View.
    onClickRequested?.invoke()
    return true
}
~~~

Nếu view này còn là một **điều khiển bật/tắt**, callback có thể mang giá trị mới được yêu cầu, ví dụ **onCheckedChangeRequested(!currentChecked)**. Chủ sở hữu cập nhật state và truyền giá trị mới xuống View. Logic đó sẽ được áp dụng bất kể click đến từ chạm, bàn phím hay accessibility ACTION_CLICK.

**Nguyên tắc:**

1. **onTouchEvent** chỉ phát hiện **tap hợp lệ**.
2. **performClick** diễn đạt **hành động click**.
3. **Callback** báo yêu cầu nghiệp vụ lên chủ sở hữu.
4. **render state** cập nhật hình vẽ và thông tin accessibility.

Đặt tên hành động dựa trên ý nghĩa như **onFavoriteChangeRequested** giúp component dễ dùng lại hơn việc gọi trực tiếp một hàm **dao.updateFavorite()** từ View.

## 6. Ví dụ đầy đủ: FavoriteToggleView tự vẽ bằng Canvas

Ta làm một nút chọn yêu thích hình tròn. **Hình vẽ khoảng 32dp** nhưng **vùng chạm tối thiểu 48dp**. View nhận state từ chủ sở hữu, không tự sở hữu dữ liệu nghiệp vụ và có callback yêu cầu đổi.

### 6.1. Tài nguyên nhãn

Trong **res/values/strings.xml**:

~~~xml
<resources>
    <string name="favorite_label">Đánh dấu yêu thích</string>
</resources>
~~~

Nhãn **contentDescription** diễn đạt chức năng; trạng thái **đang chọn/chưa chọn** sẽ được cung cấp bằng **accessibility node checked** ở code. Khi hỗ trợ đa ngôn ngữ, đặt nhãn trong resource phù hợp thay vì hardcode tiếng Việt vào View.

### 6.2. Lớp View với onTouchEvent, performClick và semantics

~~~kotlin
class FavoriteToggleView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    private val density = resources.displayMetrics.density
    private val touchSlop =
        ViewConfiguration.get(context).scaledTouchSlop

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private var trackingTap = false
    private var checkedState = false

    var onCheckedChangeRequested: ((Boolean) -> Unit)? = null

    init {
        isClickable = true
        isFocusable = true
        contentDescription =
            context.getString(R.string.favorite_label)

        ViewCompat.setAccessibilityDelegate(
            this,
            object : AccessibilityDelegateCompat() {
                override fun onInitializeAccessibilityNodeInfo(
                    host: View,
                    info: AccessibilityNodeInfoCompat
                ) {
                    super.onInitializeAccessibilityNodeInfo(
                        host,
                        info
                    )
                    info.className = "android.widget.CheckBox"
                    info.isCheckable = true
                    info.isChecked = checkedState
                }
            }
        )
    }

    fun renderChecked(value: Boolean) {
        if (checkedState == value) return

        checkedState = value
        invalidate()

        // Node phải được làm mới khi trạng thái thay đổi
        // dù không có touch gesture.
        sendAccessibilityEvent(
            AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED
        )
    }

    private fun isWithinTouchBounds(
        x: Float,
        y: Float,
        extra: Float = 0f
    ): Boolean =
        x >= -extra &&
        x < width + extra &&
        y >= -extra &&
        y < height + extra

    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (!isEnabled) return super.onTouchEvent(event)

        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                if (!isWithinTouchBounds(event.x, event.y)) {
                    return false
                }
                trackingTap = true
                isPressed = true
                return true
            }

            MotionEvent.ACTION_MOVE -> {
                if (trackingTap && !isWithinTouchBounds(
                        event.x,
                        event.y,
                        touchSlop.toFloat()
                    )
                ) {
                    trackingTap = false
                    isPressed = false
                }
                return true
            }

            MotionEvent.ACTION_POINTER_DOWN -> {
                // Điều khiển này chỉ hỗ trợ tap một ngón.
                trackingTap = false
                isPressed = false
                return true
            }

            MotionEvent.ACTION_POINTER_UP -> {
                return true
            }

            MotionEvent.ACTION_UP -> {
                val shouldClick = trackingTap &&
                    isWithinTouchBounds(
                        event.x,
                        event.y,
                        touchSlop.toFloat()
                    )

                trackingTap = false
                isPressed = false

                if (shouldClick) performClick()
                return true
            }

            MotionEvent.ACTION_CANCEL -> {
                trackingTap = false
                isPressed = false
                return true
            }
        }

        return super.onTouchEvent(event)
    }

    override fun performClick(): Boolean {
        if (!isEnabled) return false

        super.performClick()
        onCheckedChangeRequested?.invoke(!checkedState)
        return true
    }

    override fun onMeasure(
        widthMeasureSpec: Int,
        heightMeasureSpec: Int
    ) {
        val minimumTouchSize = (48f * density).roundToInt()
        val desiredWidth = maxOf(
            suggestedMinimumWidth,
            minimumTouchSize
        )
        val desiredHeight = maxOf(
            suggestedMinimumHeight,
            minimumTouchSize
        )

        setMeasuredDimension(
            resolveSize(desiredWidth, widthMeasureSpec),
            resolveSize(desiredHeight, heightMeasureSpec)
        )
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)

        val cx = width / 2f
        val cy = height / 2f
        val radius = minOf(
            16f * density,
            (minOf(width, height) / 2f) -
                (4f * density)
        ).coerceAtLeast(0f)

        paint.style = Paint.Style.FILL
        paint.color = if (checkedState) {
            Color.rgb(15, 112, 92)
        } else {
            Color.LTGRAY
        }
        canvas.drawCircle(cx, cy, radius, paint)

        if (checkedState) {
            paint.color = Color.WHITE
            paint.strokeWidth = 3f * density
            paint.style = Paint.Style.STROKE
            paint.strokeCap = Paint.Cap.ROUND
            val r = radius
            val path = Path().apply {
                moveTo(cx - r * 0.5f, cy)
                lineTo(cx - r * 0.1f, cy + r * 0.35f)
                lineTo(cx + r * 0.55f, cy - r * 0.4f)
            }
            canvas.drawPath(path, paint)
        }
    }
}
~~~

**Những import quan trọng:** **android.view.View**, **MotionEvent**, **ViewConfiguration**, **android.graphics.Canvas/Paint/Path/Color**, **android.content.Context**, **android.util.AttributeSet**, **android.view.accessibility.AccessibilityEvent**, **androidx.core.view.ViewCompat**, **androidx.core.view.AccessibilityDelegateCompat**, **androidx.core.view.accessibility.AccessibilityNodeInfoCompat**, **kotlin.math.roundToInt**. Cần khai báo package và R.string của ứng dụng.

### 6.3. Giải thích các quyết định

**Về chạm**

- ACTION_DOWN phải nằm trong vùng view và tạo **trackingTap**.
- ACTION_MOVE cho phép dịch nhỏ theo touch slop; vượt vùng dung sai thì hủy tap.
- ACTION_POINTER_DOWN hủy tap đơn khi có thêm ngón.
- ACTION_UP chỉ gọi **performClick()** khi chuỗi tap vẫn hợp lệ.
- ACTION_CANCEL luôn bỏ pressed; không được click.
- **isPressed** giúp View có thể phản ánh trạng thái pressed hoặc dùng state drawable; ví dụ onDraw chưa thêm hiệu ứng pressed phức tạp.

**Về thao tác**

- **performClick()** là con đường chung cho tap, keyboard và dịch vụ accessibility.
- **super.performClick()** giữ hợp đồng View, gồm việc xử lý listener và phát tín hiệu click phù hợp.
- Callback **onCheckedChangeRequested** đề nghị giá trị Boolean mới. Chính **chủ sở hữu** quyết định chấp nhận/cập nhật giá trị bằng **renderChecked**.
- Nếu callback chưa được gắn, việc click không tự lưu trạng thái. Đây là hành vi có chủ ý của một component **controlled by owner**; màn hình dùng nó phải cấp callback.

**Về accessibility**

- **contentDescription** là nhãn có ý nghĩa, ví dụ “Đánh dấu yêu thích”.
- Delegate khai báo **checkable = true** và **checked = checkedState**, để TalkBack có thể diễn đạt trạng thái bật/tắt.
- **className** mô tả vai trò giống CheckBox; chỉ dùng vai trò này vì hành vi thật là toggle Boolean. Không khai báo role CheckBox cho một biểu đồ chỉ nhằm tăng khả năng click.
- **isClickable/isFocusable** giúp View có thể nhận thao tác và focus phù hợp.
- Khi **renderChecked** đổi trạng thái từ ViewModel, **invalidate()** làm mới hình vẽ và accessibility event báo cần cập nhật thông tin của node.

**Về bố cục**

- **onMeasure** đề xuất target tối thiểu 48dp; **resolveSize** vẫn tôn trọng các MeasureSpec do parent áp đặt. Nếu parent đặt EXACTLY 32dp, View không có quyền tự vượt ràng buộc đó; cần sửa XML/layout cha.
- Hình tròn được vẽ nhỏ hơn vùng View để người dùng dễ tap mà không phải chạm đúng biên của icon.
- Ví dụ dùng màu cố định để dễ nhìn thuật toán Canvas. Sản phẩm thật nên dùng màu theme, trạng thái disabled, high contrast và drawable/paint tokens phù hợp.

### 6.4. Tổ chức state từ Activity hoặc Fragment

~~~kotlin
val favoriteView = findViewById<FavoriteToggleView>(
    R.id.favoriteToggle
)

var favorite = false

favoriteView.renderChecked(favorite)
favoriteView.onCheckedChangeRequested = { requested ->
    favorite = requested
    favoriteView.renderChecked(favorite)

    // Trong ứng dụng thật:
    // viewModel.onFavoriteRequested(noteId, requested)
}
~~~

**Đây là demo state cục bộ**, chưa ghi Room. Nếu muốn dữ liệu luôn đúng sau process recreation, nên nhận giá trị từ ViewModel/StateFlow và repository, không chỉ dựa vào biến trong Activity.

Cách tổ chức với ViewModel:

~~~mermaid
flowchart LR
    TOUCH["Touch / keyboard / TalkBack"] --> CLICK["performClick()"]
    CLICK --> EVENT["onCheckedChangeRequested"]
    EVENT --> VM["ViewModel"]
    VM --> REPO["Repository / Room"]
    REPO --> UI["StateFlow<FavoriteUiState>"]
    UI --> DRAW["renderChecked() + accessibility state"]
~~~

**Không trực tiếp gọi Room DAO từ onTouchEvent**. Sự kiện cần trả kết quả nhanh; thao tác database, đồng bộ mạng và retry thuộc các tầng khác.

## 7. Nhãn, vai trò, trạng thái và hành động accessibility

**Accessibility** không chỉ là thêm một chuỗi mô tả. Người dùng cần biết **đây là gì, trạng thái gì và có thể làm gì**.

| Thuộc tính | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **contentDescription/text** | Thành phần này là gì? | “Đánh dấu yêu thích” |
| **className/role** | Đây là loại điều khiển gì? | CheckBox, Button |
| **isCheckable/isChecked** | Có lựa chọn bật/tắt không và đang ở trạng thái nào? | Checkbox đã chọn |
| **isSelected** | Mục này được chọn trong một tập lựa chọn? | Tab hiện tại |
| **isEnabled** | Có thể thao tác ngay không? | Nút bị vô hiệu khi đang lưu |
| **ACTION_CLICK** | Kích hoạt bằng accessibility service được không? | Kích hoạt tùy chọn yêu thích |
| **stateDescription** | Trạng thái cần cách diễn đạt tùy chỉnh? | “Đã kết nối”, “Đang tải 40%” |
| **Bounds/node hierarchy** | Phần tử nằm ở đâu và có quan hệ gì? | Mỗi thanh biểu đồ là một node |

### Content description không nên chứa tất cả

Một mô tả như **“Nút đánh dấu yêu thích đang chưa chọn, nhấn đúp để chọn”** có thể trùng những điều TalkBack đã tự nói khi node có role, checked và ACTION_CLICK. Cách rõ hơn thường là:

- **Nhãn:** “Đánh dấu yêu thích”.
- **Vai trò:** checkable, ví dụ Checkbox.
- **Trạng thái:** checked/unchecked từ node.
- **Hành động:** click.

Trình đọc màn hình quyết định cách diễn đạt chi tiết theo ngôn ngữ và thiết bị. Không hardcode câu hướng dẫn “nhấn đúp” cho mọi phương thức nhập vì người dùng có thể dùng bàn phím hoặc Switch Access.

### stateDescription khi trạng thái không diễn đạt được bằng checked

Một View thể hiện quá trình đồng bộ theo nhiều mức có thể dùng:

~~~kotlin
ViewCompat.setStateDescription(
    progressView,
    context.getString(
        R.string.sync_progress_accessible,
        percent
    )
)
~~~

Ví dụ khai báo:

~~~xml
<string name="sync_progress_accessible">
    Đã đồng bộ %1$d phần trăm
</string>
~~~

**stateDescription** phù hợp với trạng thái đặc thù mà isChecked/isSelected không diễn đạt đủ. Không dùng nó để lặp nguyên những gì accessibility service đã lấy từ checked state, khiến lời đọc dài và trùng lặp. Khi trạng thái thay đổi, cần cập nhật semantic và thông báo thay đổi phù hợp.

### Khi nào dùng announceForAccessibility?

Có thể thông báo một kết quả quan trọng như thao tác lưu hoàn tất, nhưng **không gọi announceForAccessibility mỗi lần ngón tay MOVE** hoặc mỗi frame animation. Một loạt thông báo liên tục sẽ làm TalkBack khó sử dụng.

~~~kotlin
statusView.announceForAccessibility(
    context.getString(R.string.note_saved)
)
~~~

Thông báo nên gắn với **sự kiện có ý nghĩa**, và chỉ dùng khi hệ thống accessibility không thể tự suy ra kết quả từ thay đổi focus/node. Không dùng announce để bù cho một node hoàn toàn thiếu nhãn hoặc trạng thái.

## 8. Input focus và accessibility focus là hai cơ chế khác nhau

**Input focus** quyết định View nào nhận phím khi người dùng dùng bàn phím/DPAD. **Accessibility focus** là vùng mà công cụ như TalkBack đang đọc hoặc thao tác.

- **requestFocus()** yêu cầu input focus; không bảo đảm TalkBack sẽ chuyển accessibility focus theo ý muốn.
- TalkBack có thể di chuyển giữa các node ảo trong một Canvas mà không yêu cầu input focus cho mỗi mục.
- **performClick()** giúp cả keyboard và accessibility action đi cùng đường xử lý nghiệp vụ.
- Một View có **isFocusable=true** không tự động đủ thông tin label/role cho TalkBack.
- Không nên cố liên tục gửi accessibility focus đến một phần tử khi UI thay đổi nhỏ; điều đó có thể cướp quyền điều hướng của người dùng.

### Bàn phím vật lý

Các điều khiển chuẩn như Button/CheckBox đã hỗ trợ bàn phím và accessibility. Với custom view dạng nút, hãy cho phép nó nhận focus, có chỉ báo focus trực quan và sử dụng **performClick** làm hành động kích hoạt chung.

Ví dụ một chỉ báo input focus trong onDraw:

~~~kotlin
if (isFocused) {
    paint.style = Paint.Style.STROKE
    paint.strokeWidth = 2f * density
    paint.color = Color.BLACK
    canvas.drawCircle(
        width / 2f,
        height / 2f,
        20f * density,
        paint
    )
}
~~~

Đây là **mẩu nối vào onDraw**, không phải toàn bộ phương thức; với sản phẩm thật cần màu focus rõ ràng trên light/dark mode và có khả năng tương phản. **Khung accessibility focus của TalkBack thường do hệ thống quản lý**; đừng giả định **isFocused** sẽ true khi TalkBack đọc node.

Nếu View triển khai hành vi key riêng, chỉ bắt những phím cần thiết và chuyển tới performClick, không nuốt mọi KEYCODE mà parent cần cho điều hướng hoặc cuộn. Trước khi custom-handling Enter/DPAD_CENTER, hãy thử hành vi mặc định của một View **clickable + focusable**; tự xử lý thiếu cẩn thận có thể gây click lặp.

## 9. Khi nhiều vùng trên một Canvas đều tương tác: virtual nodes

Với một View hiển thị **ba thanh biểu đồ**, TalkBack nhìn thấy gì?

~~~text
┌──────────────────────────────────────────────┐
│ Biểu đồ: tình trạng ba nhóm ghi chú          │
│                                              │
│  [Kotlin]     [Room]       [Compose]         │
│   ████         ██          ███████           │
│                                              │
└──────────────────────────────────────────────┘
~~~

Nếu tất cả được vẽ trong **một custom View**, cây View vật lý chỉ có **một View**. Không có ba TextView/Button riêng cho TalkBack duyệt. Gán một **contentDescription="Biểu đồ ghi chú"** cho parent vẫn chưa giải quyết nhu cầu **mở nhóm Kotlin/Room/Compose riêng**.

AndroidX cung cấp **ExploreByTouchHelper**, giúp một custom View có **virtual accessibility descendants**:

- **Virtual ID**: mỗi phần tử được vẽ có ID ổn định trong context của View.
- **Bounds**: vùng của từng phần tử trong tọa độ parent View.
- **Nhãn**: contentDescription hoặc text tương ứng mục.
- **Action**: CLICK cho phần tử có thể kích hoạt.
- **Hit test**: xác định ID dưới vị trí hover/chạm.
- **Focus**: helper hỗ trợ quản lý accessibility focus giữa các virtual node.

Nhờ đó TalkBack có thể lần lượt đọc **“Mở nhóm Kotlin, nút”**, **“Mở nhóm Room, nút”**, **“Mở nhóm Compose, nút”**, thay vì chỉ một khối không có thao tác riêng.

**Khi nào không cần virtual nodes?** Nếu biểu đồ chỉ là hình trang trí, có một TextView khác mô tả đầy đủ thông tin và không có từng mục tương tác, một mô tả ngắn hoặc ẩn View khỏi accessibility theo thiết kế có thể hợp lý. Virtual nodes cần thiết khi người dùng **cần khám phá hoặc thao tác từng vùng**.

## 10. ExploreByTouchHelper: ba vùng tương tác trên một Canvas

Giả sử một custom View vẽ ba nhóm ghi chú **Kotlin**, **Room**, **Compose** bằng Canvas. Người dùng cần có thể chạm từng nhóm để mở danh sách ghi chú tương ứng. Với một View đơn thuần, TalkBack chỉ thấy một node; chúng ta cần tạo **ba virtual descendants**.

### 10.1. Tài nguyên và quy ước

Trong **res/values/strings.xml**:

~~~xml
<resources>
    <string name="open_note_group">
        Mở nhóm ghi chú %1$s
    </string>
</resources>
~~~

Quy ước virtual ID: **0 = Kotlin**, **1 = Room**, **2 = Compose** trong ví dụ cố định. Khi danh sách có thể reorder, phải dùng virtual ID ổn định theo item thực, không coi index luôn là ID bền vững.

### 10.2. View có các virtual accessibility nodes

~~~kotlin
class NoteGroupChartView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : View(context, attrs) {

    private val density = resources.displayMetrics.density
    private val groups = listOf("Kotlin", "Room", "Compose")
    private val regions = Array(groups.size) { Rect() }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    private var selectedGroup = -1
    private var gestureActive = false
    private var pressedGroup =
        ExploreByTouchHelper.INVALID_ID

    var onGroupOpenRequested: ((Int) -> Unit)? = null

    private val accessibilityHelper =
        object : ExploreByTouchHelper(this) {

            override fun getVirtualViewAt(
                x: Float,
                y: Float
            ): Int = findGroupAt(x, y)

            override fun getVisibleVirtualViews(
                virtualViewIds: MutableList<Int>
            ) {
                groups.indices.forEach(virtualViewIds::add)
            }

            override fun onPopulateNodeForVirtualView(
                virtualViewId: Int,
                node: AccessibilityNodeInfoCompat
            ) {
                node.className = "android.widget.Button"
                node.contentDescription =
                    context.getString(
                        R.string.open_note_group,
                        groups[virtualViewId]
                    )
                node.setBoundsInParent(
                    regions[virtualViewId]
                )
                node.isEnabled = isEnabled
                node.isClickable = true
                node.isSelected =
                    virtualViewId == selectedGroup
                node.addAction(
                    AccessibilityNodeInfoCompat.ACTION_CLICK
                )
            }

            override fun onPerformActionForVirtualView(
                virtualViewId: Int,
                action: Int,
                arguments: Bundle?
            ): Boolean {
                if (
                    action !=
                    AccessibilityNodeInfoCompat.ACTION_CLICK ||
                    !isEnabled
                ) return false

                activateGroup(virtualViewId)
                return true
            }
        }

    init {
        isFocusable = true
        importantForAccessibility =
            IMPORTANT_FOR_ACCESSIBILITY_YES

        // Không thêm contentDescription của cả biểu đồ
        // nếu nó làm trùng semantics các virtual child.
        ViewCompat.setAccessibilityDelegate(
            this,
            accessibilityHelper
        )
    }

    override fun onMeasure(
        widthMeasureSpec: Int,
        heightMeasureSpec: Int
    ) {
        val desiredWidth =
            (groups.size * 96f * density).roundToInt()
        val desiredHeight = (64f * density).roundToInt()

        setMeasuredDimension(
            resolveSize(desiredWidth, widthMeasureSpec),
            resolveSize(desiredHeight, heightMeasureSpec)
        )
    }

    override fun onSizeChanged(
        w: Int,
        h: Int,
        oldw: Int,
        oldh: Int
    ) {
        super.onSizeChanged(w, h, oldw, oldh)

        groups.indices.forEach { i ->
            regions[i].set(
                i * w / groups.size,
                0,
                (i + 1) * w / groups.size,
                h
            )
        }
        accessibilityHelper.invalidateRoot()
    }

    private fun findGroupAt(x: Float, y: Float): Int {
        val index = regions.indexOfFirst { region ->
            region.contains(x.toInt(), y.toInt())
        }
        return if (index >= 0) index
        else ExploreByTouchHelper.INVALID_ID
    }

    private fun activateGroup(index: Int) {
        if (index !in groups.indices || !isEnabled) {
            return
        }

        onGroupOpenRequested?.invoke(index)
        accessibilityHelper.sendEventForVirtualView(
            index,
            AccessibilityEvent.TYPE_VIEW_CLICKED
        )
    }

    fun renderSelectedGroup(index: Int) {
        require(index == -1 || index in groups.indices)
        if (index == selectedGroup) return

        val previous = selectedGroup
        selectedGroup = index
        invalidate()

        if (previous >= 0) {
            accessibilityHelper.invalidateVirtualView(
                previous
            )
        }
        if (index >= 0) {
            accessibilityHelper.invalidateVirtualView(index)
        }
    }

    override fun onTouchEvent(
        event: MotionEvent
    ): Boolean {
        if (!isEnabled) return super.onTouchEvent(event)

        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                val group = findGroupAt(event.x, event.y)
                if (
                    group == ExploreByTouchHelper.INVALID_ID
                ) return false

                gestureActive = true
                pressedGroup = group
                return true
            }

            MotionEvent.ACTION_MOVE -> {
                if (!gestureActive) return false
                if (
                    pressedGroup != findGroupAt(
                        event.x,
                        event.y
                    )
                ) {
                    pressedGroup =
                        ExploreByTouchHelper.INVALID_ID
                }
                return true
            }

            MotionEvent.ACTION_POINTER_DOWN -> {
                pressedGroup =
                    ExploreByTouchHelper.INVALID_ID
                return gestureActive
            }

            MotionEvent.ACTION_POINTER_UP -> {
                return gestureActive
            }

            MotionEvent.ACTION_UP -> {
                if (!gestureActive) return false

                val releasedAt =
                    findGroupAt(event.x, event.y)

                if (
                    releasedAt == pressedGroup &&
                    pressedGroup !=
                    ExploreByTouchHelper.INVALID_ID
                ) {
                    activateGroup(pressedGroup)
                }

                gestureActive = false
                pressedGroup =
                    ExploreByTouchHelper.INVALID_ID
                return true
            }

            MotionEvent.ACTION_CANCEL -> {
                val consumed = gestureActive
                gestureActive = false
                pressedGroup =
                    ExploreByTouchHelper.INVALID_ID
                return consumed
            }
        }
        return super.onTouchEvent(event)
    }

    override fun onHoverEvent(
        event: MotionEvent
    ): Boolean =
        accessibilityHelper.dispatchHoverEvent(event) ||
            super.onHoverEvent(event)

    override fun dispatchKeyEvent(
        event: KeyEvent
    ): Boolean =
        accessibilityHelper.dispatchKeyEvent(event) ||
            super.dispatchKeyEvent(event)

    override fun onFocusChanged(
        gainFocus: Boolean,
        direction: Int,
        previouslyFocusedRect: Rect?
    ) {
        super.onFocusChanged(
            gainFocus,
            direction,
            previouslyFocusedRect
        )
        accessibilityHelper.onFocusChanged(
            gainFocus,
            direction,
            previouslyFocusedRect
        )
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)

        groups.forEachIndexed { i, name ->
            val rect = regions[i]
            val gap = 4f * density

            paint.style = Paint.Style.FILL
            paint.color = if (selectedGroup == i) {
                Color.rgb(22, 101, 96)
            } else {
                Color.DKGRAY
            }

            canvas.drawRoundRect(
                rect.left + gap,
                rect.top + gap,
                rect.right - gap,
                rect.bottom - gap,
                8f * density,
                8f * density,
                paint
            )

            paint.color = Color.WHITE
            paint.textAlign = Paint.Align.CENTER
            paint.textSize =
                14f * resources.displayMetrics.scaledDensity

            val metrics = paint.fontMetrics
            val baseline = rect.exactCenterY() -
                (metrics.ascent + metrics.descent) / 2f

            canvas.drawText(
                name,
                rect.exactCenterX(),
                baseline,
                paint
            )
        }
    }
}
~~~

**Import:** **android.content.Context**, **android.util.AttributeSet**, **android.os.Bundle**, **android.graphics.Canvas/Color/Paint/Rect**, **android.view.View/MotionEvent/KeyEvent**, **android.view.accessibility.AccessibilityEvent**, **androidx.customview.widget.ExploreByTouchHelper**, **androidx.core.view.ViewCompat**, **androidx.core.view.accessibility.AccessibilityNodeInfoCompat**, **kotlin.math.roundToInt**.

**Giải thích thiết kế:**

- **getVirtualViewAt** ánh xạ tọa độ hover thành virtual ID. Nếu không nằm trên nhóm nào thì trả **INVALID_ID**.
- **getVisibleVirtualViews** khai báo các phần tử đang được vẽ và có thể tiếp cận.
- **onPopulateNodeForVirtualView** cung cấp nhãn, bounds, vai trò, trạng thái và ACTION_CLICK cho từng node.
- **onPerformActionForVirtualView** xử lý click từ dịch vụ accessibility, không phụ thuộc vào ACTION_UP.
- **onTouchEvent** xử lý tap bằng vùng hit, và gửi cùng một hành động **activateGroup**.
- **onHoverEvent** chuyển sự kiện hover sang helper; hover không tự mở nhóm.
- **dispatchKeyEvent/onFocusChanged** cho phép helper phối hợp focus và kích hoạt bằng bàn phím.
- **onSizeChanged** cập nhật Rect và gọi **invalidateRoot()** để vị trí virtual nodes không bị stale.
- **renderSelectedGroup** cập nhật hình vẽ và gọi **invalidateVirtualView** cho những node có trạng thái selected thay đổi.

**Khác với FavoriteToggleView:** host NoteGroupChartView không có một hành động Click chung. **Mỗi virtual child có ACTION_CLICK của chính nó**. Vì thế event click của child đi qua **onPerformActionForVirtualView → activateGroup**, không cần ép click của tất cả child thành **host.performClick()**.

**Giới hạn minh họa:** Bản demo có ba vùng chia đều; khi bố cục thực sự chứa thanh biểu đồ không đều, phải dùng bounds theo hình vẽ. Nếu font scale lớn hoặc vùng chứa nhỏ, cần kiểm tra chữ vẽ bằng Canvas có bị cắt; Android TextView/Material Button có hệ text layout mạnh hơn nhiều. Nếu không cần tự vẽ, ba Button thật thường dễ accessibility hơn ba virtual nodes.

### ID và đối tượng không được nhầm nhau

Trong danh sách động, dùng **index** làm virtual ID có thể khiến focus TalkBack “nhảy” sang phần tử khác sau reorder. Cần có một chiến lược ánh xạ ID ổn định giữa các lần vẽ; đồng thời vô hiệu hóa node không còn tồn tại và phát cập nhật cây accessibility phù hợp. Quy tắc này tương tự việc dùng stable key trong RecyclerView/LazyColumn, dù API cụ thể khác nhau.

## 11. TalkBack touch exploration và ACTION_CLICK

Khi bật TalkBack, người dùng có thể **di chuyển ngón tay để khám phá** trước, sau đó mới kích hoạt node đang được chọn bằng thao tác hỗ trợ tiếp cận.

Nếu trong onHoverEvent bạn trực tiếp mở nhóm:

~~~kotlin
override fun onHoverEvent(event: MotionEvent): Boolean {
    if (
        event.actionMasked ==
        MotionEvent.ACTION_HOVER_MOVE
    ) {
        onGroupOpenRequested?.invoke(1)
    }
    return true
}
~~~

thì người dùng chỉ cần lướt ngón tay ngang qua nhóm Room cũng bị điều hướng mà chưa xác nhận. Đây là hành vi sai.

Thay vào đó:

1. Để **ExploreByTouchHelper.dispatchHoverEvent** tìm virtual node đang được khám phá.
2. Cung cấp **label/role/selected/bounds** để TalkBack đọc đúng.
3. Chờ dịch vụ gửi **ACTION_CLICK**.
4. Chỉ lúc đó gọi **activateGroup**, thông báo sự kiện mở nhóm cho chủ sở hữu.

**Với View đơn**, TalkBack có thể gọi hành động click mà không đưa một MotionEvent ACTION_UP thông thường tới View. Đó là lý do **performClick()** bắt buộc quan trọng.

Không viết UI test so khớp toàn bộ câu TalkBack đọc ra theo từng phiên bản: trình đọc màn hình có thể thay đổi cách ghép nhãn, vai trò và trạng thái. Thay vào đó kiểm tra semantics, action và thử trực tiếp trên thiết bị.

## 12. Multi-touch, pointer ID và sự kiện hủy

Trong ví dụ FavoriteToggleView, chạm ngón thứ hai làm hủy tap một ngón. Đó là một **chính sách hợp lý cho một nút đơn**, không phải quy tắc cho mọi custom View.

Nếu thành phần phải xử lý **pinch/drag bằng nhiều ngón**, cần phân biệt:

- **Pointer index**: vị trí của ngón trong mảng con trỏ của một MotionEvent.
- **Pointer ID**: định danh ngón trong một chuỗi gesture; index có thể đổi khi ngón khác rời màn hình.

~~~kotlin
var activePointerId = MotionEvent.INVALID_POINTER_ID

when (event.actionMasked) {
    MotionEvent.ACTION_DOWN -> {
        activePointerId = event.getPointerId(0)
    }

    MotionEvent.ACTION_MOVE -> {
        val index =
            event.findPointerIndex(activePointerId)

        if (index >= 0) {
            val x = event.getX(index)
            val y = event.getY(index)
            // Dùng x/y theo pointer đang hoạt động.
        } else {
            // Hủy hoặc chọn pointer khác theo chính sách.
        }
    }

    MotionEvent.ACTION_POINTER_UP -> {
        val leavingIndex = event.actionIndex
        val leavingId =
            event.getPointerId(leavingIndex)

        if (leavingId == activePointerId) {
            // Chọn pointer khác hoặc kết thúc gesture.
        }
    }

    MotionEvent.ACTION_UP,
    MotionEvent.ACTION_CANCEL -> {
        activePointerId =
            MotionEvent.INVALID_POINTER_ID
    }
}
~~~

Đây là một **mẩu code trong onTouchEvent**, không phải phương thức hoàn chỉnh. Đừng dùng mãi **event.getX(0)** cho một ngón đã đổi vị trí index.

**Gesture hủy phải không gây click**. Nếu custom View nằm trong RecyclerView dọc và người dùng vuốt để cuộn, parent có thể intercept; child thường nhận CANCEL và phải reset pressed.

### Một slider nằm trong vùng cuộn

Khi cần drag ngang trong vùng cuộn dọc, hãy chỉ dùng **parent.requestDisallowInterceptTouchEvent(true)** **sau khi** xác định gesture thật sự là drag ngang đã vượt touch slop. Nếu gọi ngay ACTION_DOWN cho mọi thao tác, có thể chặn cuộn của danh sách. Với một điều khiển giá trị liên tục, hãy cân nhắc SeekBar chuẩn hoặc cung cấp accessibility actions thay thế thao tác kéo cho người dùng bàn phím/TalkBack.

## 13. XML và Fragment: nối View vào ViewModel/Room

Khi dùng hai custom View trong layout:

~~~xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="16dp">

    <com.example.notes.ui.FavoriteToggleView
        android:id="@+id/favoriteToggle"
        android:layout_width="48dp"
        android:layout_height="48dp"
        android:contentDescription="@string/favorite_label" />

    <com.example.notes.ui.NoteGroupChartView
        android:id="@+id/noteGroupChart"
        android:layout_width="match_parent"
        android:layout_height="64dp" />

</LinearLayout>
~~~

**FavoriteToggleView** là một node checkable. **NoteGroupChartView** là host của ba virtual child; không gán **importantForAccessibility=noHideDescendants** cho nó nếu muốn các node con được tìm thấy.

Trong Fragment, chủ sở hữu state có thể là ViewModel nhận Flow từ Room:

~~~kotlin
val favoriteView =
    view.findViewById<FavoriteToggleView>(
        R.id.favoriteToggle
    )

favoriteView.onCheckedChangeRequested = { requested ->
    viewModel.onFavoriteChangeRequested(requested)
}

viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.uiState.collect { state ->
            favoriteView.renderChecked(
                state.isFavorite
            )
            favoriteView.isEnabled = !state.isSaving
        }
    }
}
~~~

**Giả định:** đoạn trong **onViewCreated**, ViewModel có **uiState** với **isFavorite/isSaving**, đã khai báo các import Lifecycle/coroutines. ViewModel cập nhật repository; repository lưu trạng thái bằng Room rồi phát dữ liệu mới. Đoạn này không phải một Fragment đầy đủ.

**Cần nhớ:** View.onDraw hoặc onMeasure có thể được gọi lại rất nhiều lần. **Không gọi dao.updateFavorite() hay WorkManager.enqueue trong onDraw/onMeasure**. Chúng chỉ đọc state để vẽ và đo. Việc tạo và cập nhật công việc đồng bộ thuộc tầng repository/coordinator theo chính sách ứng dụng.

### Vòng đời và khôi phục trạng thái

Nếu trạng thái yêu thích là **dữ liệu nghiệp vụ**, ViewModel/Room là nguồn tin cậy; khi View được tái tạo, UI bind lại bằng **renderChecked**. Không kỳ vọng biến private trong View sẽ tự lưu bền vững sau process death.

Nếu custom View có **state trình bày riêng** (ví dụ zoom một vùng đồ thị), có thể dùng **View.BaseSavedState** với onSaveInstanceState/onRestoreInstanceState và một Parcelable nhỏ. Không lưu cả bitmap, danh sách entity lớn hoặc token vào saved View state.

## 14. Dùng lại custom View trong Compose với AndroidView

Ứng dụng đang chuyển từ XML sang Compose không nhất thiết phải viết lại toàn bộ View ngay. Compose có **AndroidView** để nhúng View truyền thống:

~~~kotlin
@Composable
fun FavoriteToggleInterop(
    checked: Boolean,
    enabled: Boolean,
    onCheckedChangeRequested: (Boolean) -> Unit,
    modifier: Modifier = Modifier
) {
    AndroidView(
        factory = { context ->
            FavoriteToggleView(context)
        },
        update = { view ->
            view.isEnabled = enabled
            view.onCheckedChangeRequested =
                onCheckedChangeRequested
            view.renderChecked(checked)
        },
        modifier = modifier.sizeIn(
            minWidth = 48.dp,
            minHeight = 48.dp
        )
    )
}
~~~

**Ý nghĩa:**

- **factory** tạo View đúng lúc, không khởi tạo lại nó trong mỗi recomposition.
- **update** nhận giá trị mới từ Compose state, gắn callback hiện hành và đồng bộ checked/enabled.
- Khi người dùng click, callback đi lên ViewModel; ViewModel/Room phát StateFlow mới và Compose truyền xuống View.
- **sizeIn** đặt mục tiêu tối thiểu cho vùng bố cục nhưng vẫn cần parent cho đủ không gian.

Đừng bọc thêm **Modifier.clickable** ngoài AndroidView nếu nó khiến một click xảy ra hai lần hoặc tạo semantics trùng với View con. **AndroidView không sửa hộ một custom View thiếu role/label/action**; View vẫn phải cung cấp semantics của chính nó.

Ví dụ route nhận state từ ViewModel:

~~~kotlin
@Composable
fun FavoriteRoute(
    state: FavoriteUiState,
    onFavoriteRequested: (Boolean) -> Unit
) {
    FavoriteToggleInterop(
        checked = state.isFavorite,
        enabled = !state.isSaving,
        onCheckedChangeRequested = onFavoriteRequested
    )
}
~~~

**FavoriteUiState** là model màn hình có **isFavorite/isSaving** do dự án định nghĩa, không phải API Android mặc định. WorkManager có thể đồng bộ thao tác sau khi lưu cục bộ; không được đánh đồng “click nhận callback” với “đồng bộ server đã thành công”.

## 15. Kiểm thử chạm, performClick và cancel

Một custom view cần test **hành động**, không chỉ ảnh vẽ. Với Espresso và một Activity kiểm thử có layout chứa **R.id.favoriteToggle**:

~~~kotlin
class FavoriteToggleViewTest {

    @get:Rule
    val rule = ActivityScenarioRule(
        FavoriteTestActivity::class.java
    )

    @Test
    fun tappingRequestsToggle() {
        val requested = AtomicReference<Boolean?>()

        rule.scenario.onActivity { activity ->
            val view = activity.findViewById<
                FavoriteToggleView
            >(R.id.favoriteToggle)

            view.renderChecked(false)
            view.onCheckedChangeRequested = { next ->
                requested.set(next)
                view.renderChecked(next)
            }
        }

        onView(withId(R.id.favoriteToggle))
            .perform(click())

        assertEquals(true, requested.get())
    }
}
~~~

**Cần bổ sung trong dự án:** Activity kiểm thử, ActivityScenarioRule, Espresso **onView/withId/click**, JUnit imports và **AtomicReference**. Test này chứng minh tap dẫn đến callback, **không** tự kiểm tra Room hay WorkManager.

**Đừng áp Espresso matcher isChecked() trực tiếp** lên FavoriteToggleView rồi tưởng nó đọc từ AccessibilityNodeInfo. View ở ví dụ chưa implement interface **Checkable** của Android widget; sự kiện checked đã được đưa vào **accessibility node**, không nhất thiết hiển thị qua matcher dành cho widget Checkable. Muốn test checked accessibility có thể dùng node API/UiAutomator hoặc một property quan sát được được thiết kế cho test.

### Bảng ca kiểm thử chạm

| Ca | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | DOWN trong View → UP trong View | Một callback yêu cầu đổi |
| T02 | DOWN → MOVE trong dung sai → UP | Tap hợp lệ theo chính sách |
| T03 | DOWN → MOVE quá xa → UP | Không click |
| T04 | DOWN → CANCEL | Không click, pressed=false |
| T05 | DOWN → POINTER_DOWN → UP | Tap đơn bị hủy |
| T06 | View disabled → tap | Không callback |
| T07 | View focus bằng bàn phím → kích hoạt | Cùng đường performClick |
| T08 | Accessibility ACTION_CLICK trên FavoriteToggleView | Yêu cầu đổi checked |
| T09 | ACTION_CLICK của virtual node Room | Callback chỉ cho Room |
| T10 | Hover Room với TalkBack | Đọc Room, không mở nội dung |
| T11 | Resize biểu đồ | Virtual bounds được cập nhật |
| T12 | Parent bắt gesture cuộn | Child nhận CANCEL và không click |

Mỗi hàng là **ca độc lập**. Không cộng dồn trạng thái từ test trước để che một lỗi double-click.

## 16. Test virtual nodes và trải nghiệm TalkBack

### UiAutomator

**UiAutomator** có thể tìm node accessibility theo **contentDescription** mà ExploreByTouchHelper cung cấp:

~~~kotlin
val device = UiDevice.getInstance(
    InstrumentationRegistry.getInstrumentation()
)

val node = device.findObject(
    By.desc("Mở nhóm ghi chú Room")
)

assertNotNull(node)
node.click()
~~~

Đây là mẩu của một instrumented test, giả định chart đang hiển thị và tài nguyên tiếng Việt đang hoạt động. Cần import **UiDevice**, **By**, **InstrumentationRegistry**, **assertNotNull**. Khi UI xuất hiện bất đồng bộ, dùng API wait phù hợp; không mặc định node luôn sẵn ngay sau Activity launch. Sau node.click nên assert callback mở đúng nhóm hoặc UI chuyển đúng trạng thái.

### Espresso Accessibility Checks

Với dependency Accessibility Test Framework/Espresso accessibility phù hợp, có thể bật:

~~~kotlin
class FavoriteAccessibilityTestSetup {
    companion object {
        @BeforeClass
        @JvmStatic
        fun enableAccessibilityChecks() {
            AccessibilityChecks.enable()
        }
    }
}
~~~

Trong một test class JUnit 4 thực tế, đặt phương thức **@BeforeClass** trong **companion object** với **@JvmStatic** như minh họa hoặc trong setup được runner hỗ trợ; cần import **AccessibilityChecks** và **BeforeClass**. Đoạn này mới thiết lập checks, chưa chứa các test case. Automated checks giúp phát hiện một số lỗi nhãn/target/contrast, **không thay thế TalkBack test** cho virtual node và thứ tự focus.

### Quy trình thủ công

1. Bật TalkBack trên Emulator/thiết bị.
2. Di chuyển đến FavoriteToggleView; kiểm tra nhãn, vai trò checkable và trạng thái hiện tại.
3. Kích hoạt bằng TalkBack; kiểm tra state đổi và feedback được đọc đúng.
4. Di chuyển qua biểu đồ; phải tìm được **ba node** với nhãn Kotlin, Room, Compose.
5. Chạm khám phá qua Room mà **không xác nhận**; ứng dụng không tự mở nhóm.
6. Kích hoạt node Room; đúng nhóm Room được mở.
7. Dùng bàn phím vật lý/DPAD để chọn và kích hoạt các mục.
8. Thử View disabled, font scale lớn, chế độ tối, xoay màn hình và cuộn parent.
9. Kiểm tra trạng thái sau Room update từ bên ngoài UI; accessibility node cũng phải cập nhật.
10. Bổ sung kiểm tra Switch Access hoặc công cụ phù hợp với người dùng mục tiêu.

**Input focus không phải accessibility focus.** Focus bằng DPAD và focus khi TalkBack đọc có thể khác nhau; không dựa vào **view.isFocused** để kết luận TalkBack đã tìm được node.

## 17. Lỗi thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Click chỉ trong ACTION_UP | Bàn phím/TalkBack không có cùng hành động | Gọi performClick khi tap hợp lệ |
| Click ở cả GestureDetector và ACTION_UP | Một tap phát hai callback | Chỉ một đường kích hoạt |
| CANCEL cũng gọi click | Người dùng cuộn gây hành động | Hủy pressed/gesture |
| Touch slop hardcode pixel | Thiết bị khác có ngưỡng sai | ViewConfiguration.scaledTouchSlop |
| So rawX với Rect local | Hit-test sai | Dùng tọa độ cùng hệ |
| Vùng chạm nhỏ bằng icon 24dp | Khó thao tác | Target khoảng 48dp hoặc TouchDelegate |
| Chỉ đổi màu, không cập nhật checked | TalkBack đọc trạng thái cũ | Cập nhật node và accessibility event |
| Role CheckBox cho hành động không toggle | Semantics sai | Vai trò theo hành vi thực |
| Canvas có nhiều mục nhưng chỉ một node host | Không khám phá từng mục | ExploreByTouchHelper |
| Bounds node dùng tọa độ màn hình | Accessibility focus sai vị trí | BoundsInParent theo View |
| Reorder nhưng ID theo index cũ | Focus nhảy sang mục khác | Stable ID theo dữ liệu |
| Gọi callback khi HOVER_MOVE | TalkBack khám phá cũng kích hoạt | Hover chỉ định vị node |
| Disabled nhưng action vẫn chạy | Sai nghiệp vụ | Kiểm tra isEnabled |
| Ghi Room trong onDraw | I/O lặp lại và giật frame | Side effect ở ViewModel/repository |
| Bọc thêm clickable lên AndroidView | Có thể click hoặc semantics trùng | Chọn một đường tương tác |
| Chỉ test tap một ngón | Bỏ qua keyboard/accessibility | UI test, UiAutomator và TalkBack |

## 18. Bài thực hành: nút yêu thích và biểu đồ nhóm ghi chú

### Bối cảnh

Ứng dụng Android dùng XML/Fragment ở màn hình chi tiết, Compose ở màn hình danh sách, ViewModel/Room giữ dữ liệu ghi chú và WorkManager đồng bộ khi có mạng.

Bạn cần xây dựng:

- **FavoriteToggleView** hình tròn khoảng 32dp trong vùng chạm khoảng 48dp.
- **NoteGroupChartView** vẽ ba nhóm: **Kotlin**, **Room**, **Compose**.
- **State owner** nhận callback và cập nhật giao diện từ Flow.

### Yêu cầu

1. Viết onTouchEvent xử lý DOWN/MOVE/UP/CANCEL, hủy tap khi có ngón thứ hai.
2. Mọi click hợp lệ của FavoriteToggleView đi qua performClick.
3. Cung cấp nhãn “Đánh dấu yêu thích”, role tương đương checkbox, checkable/checked và disabled đúng.
4. Tách callback onCheckedChangeRequested khỏi thao tác lưu Room.
5. Mỗi vùng của chart có virtual ID, bounds, nhãn và ACTION_CLICK riêng.
6. TalkBack hover lên Room không tự mở Room.
7. Accessibility click vào node Room gửi callback **index = 1**.
8. Khi selectedGroup đổi, chart cập nhật cả Canvas lẫn virtual node.
9. Dùng custom view trong XML và nhúng lại vào Compose bằng AndroidView.
10. Thử ít nhất hai test tự động và test TalkBack trên thiết bị.
11. Nêu cách xử lý khi ghi Room thất bại và vì sao Worker chạy nền không thuộc onTouchEvent/onDraw.

### Dữ liệu test độc lập

| Mã | Giá trị ban đầu | Sự kiện | Kết quả kỳ vọng |
|---|---|---|---|
| P01 | favorite=false | Tap | Request true |
| P02 | favorite=true | Tap | Request false |
| P03 | favorite=false | DOWN → CANCEL | Không request |
| P04 | favorite=false | DOWN → MOVE xa → UP | Không request |
| P05 | favorite disabled | ACTION_CLICK | Không request |
| P06 | Chart ba node | Hover Room | Không kích hoạt callback |
| P07 | Chart ba node | ACTION_CLICK Room | Callback nhóm 1 |
| P08 | selectedGroup=0 | Owner đổi thành 2 | Compose selected=true |
| P09 | XML screen | DPAD/Enter | Kích hoạt đúng View |
| P10 | Compose interop | StateFlow đổi checked | Hình và node phản ánh giá trị mới |

### Tự đối chiếu luồng FavoriteToggleView

~~~text
ACTION_DOWN / MOVE / UP tạo tap hợp lệ
          ↓
       performClick
          ↓
onCheckedChangeRequested(!checkedState)
          ↓
         ViewModel
          ↓
    Repository / Room
          ↓
     StateFlow giá trị mới
          ↓
       renderChecked
          ↓
 invalidate + accessibility state
~~~

### Tự đối chiếu luồng virtual node

~~~text
TalkBack hover x/y
      ↓
ExploreByTouchHelper.getVirtualViewAt
      ↓
Node Room: contentDescription + bounds
      ↓
Người dùng xác nhận ACTION_CLICK
      ↓
onPerformActionForVirtualView(id=1)
      ↓
activateGroup(1)
      ↓
onGroupOpenRequested(1)
~~~

**Không cộng dồn các trường hợp trong bảng**. P01 và P02 có trạng thái bắt đầu riêng. Nếu chỉ test callback ở ACTION_UP nhưng không kiểm performClick/virtual action, bài tập chưa đáp ứng yêu cầu tiếp cận.

### Câu hỏi tự kiểm

1. Vì sao ACTION_UP không đủ để hỗ trợ TalkBack?
2. Vì sao ACTION_CANCEL không được coi là click?
3. Khi nào nên dùng GestureDetector?
4. Tại sao icon 24dp cần vùng chạm lớn hơn?
5. Nhãn và checked nên được cung cấp cùng một chuỗi hay qua semantics riêng?
6. Khi nào cần ExploreByTouchHelper thay cho View con thật?
7. Bounds virtual node được tính theo tọa độ nào?
8. Vì sao phải giữ virtual ID ổn định?
9. Input focus khác accessibility focus như thế nào?
10. Khi Room phát checked mới mà không có touch event, làm sao TalkBack biết?
11. Vì sao không gọi Room hoặc WorkManager trong onDraw?
12. AndroidView có tự sửa semantics thiếu trong View truyền thống không?

**Gợi ý:** performClick hoặc accessibility action là đường chung; CANCEL hủy gesture; GestureDetector cho nhiều loại gesture; 48dp giúp target dễ nhấn; tách nhãn và state; virtual nodes cho nhiều thành phần Canvas; boundsInParent local; ID theo item; focus bàn phím và focus TalkBack khác nhau; renderChecked cập nhật view/node; onDraw chỉ vẽ; AndroidView không thay thế accessibility semantics của View.

## 19. Checklist nghiệm thu

- [ ] Có lý do thực sự phải tự viết View thay vì Button/CheckBox/SeekBar.
- [ ] onTouchEvent phân biệt DOWN/MOVE/UP/CANCEL và xử lý nhiều ngón theo chính sách.
- [ ] ACTION_CANCEL không tạo click; isPressed được reset.
- [ ] performClick là đường hành động chung của View đơn.
- [ ] Không có double click từ detector và onTouchEvent.
- [ ] Touch slop lấy từ ViewConfiguration; hit-test dùng tọa độ đúng.
- [ ] Vùng chạm đủ lớn, không chồng lên các nút khác.
- [ ] View đơn có nhãn, role, enabled, checked/selected thích hợp.
- [ ] Khi state đổi từ bên ngoài UI, hình và accessibility node được cập nhật.
- [ ] Nhiều phần tử Canvas tương tác có virtual nodes độc lập.
- [ ] Virtual IDs ổn định, boundsInParent đúng, ACTION_CLICK thực thi đúng.
- [ ] Hover chỉ để khám phá, không làm phát sinh click.
- [ ] TalkBack, bàn phím/DPAD và Switch Access có phương thức thao tác phù hợp.
- [ ] View inflate đúng từ XML và có tài nguyên chuỗi bản địa hóa.
- [ ] Khi nhúng AndroidView, state truyền một chiều, không thêm clickable trùng.
- [ ] Không thực hiện I/O hay đồng bộ nền trong onDraw/onMeasure.
- [ ] Đã thử tap, CANCEL, disabled, virtual click và focus trên thiết bị.
- [ ] Đã thử cỡ chữ lớn, dark mode, hướng màn hình, cuộn parent.
- [ ] Không tuyên bố đã lưu thành công chỉ vì tap đã được nhận.

## 20. Tổng kết

Một **custom view Android tốt** không chỉ vẽ được bằng Canvas mà còn phải **xử lý chạm đúng và diễn đạt được ý nghĩa cho accessibility**. MotionEvent/onTouchEvent xác định gesture, scaledTouchSlop giúp phân biệt tap và kéo, ACTION_CANCEL ngăn hành động sai; **performClick** hợp nhất đường thao tác chạm, bàn phím và accessibility đối với một điều khiển đơn.

Với View đơn, hãy cung cấp **contentDescription**, vai trò, **checked/selected**, enabled và ACTION_CLICK đúng. Với một Canvas chứa nhiều phần tử tương tác, **ExploreByTouchHelper** tạo các **virtual nodes** có nhãn, bounds, focus và hành động riêng để TalkBack khám phá được từng mục. Không coi hover là click và không nhầm input focus với accessibility focus.

Trong ứng dụng Android sử dụng **Kotlin, XML/Views và Jetpack Compose**, custom view nên **phát sự kiện qua callback**. **ViewModel/StateFlow** sở hữu UI state; **Room** lưu ghi chú; **WorkManager** đồng bộ theo chính sách. Cùng một thao tác có thể đến từ ngón tay, phím bấm hay TalkBack nhưng dẫn tới **cùng kết quả nghiệp vụ và cùng trạng thái accessibility**.

### Tài liệu chính thức

- [Android Developers — Create custom views](https://developer.android.com/develop/ui/views/layout/custom-views/custom-components)
- [Android Developers — Detect common gestures](https://developer.android.com/develop/ui/views/touch-and-input/gestures/detector)
- [Android Developers — Make custom views accessible](https://developer.android.com/guide/topics/ui/accessibility/custom-views)
- [Android Developers — Accessibility in Android apps](https://developer.android.com/guide/topics/ui/accessibility/apps)
- [Android Developers — Accessibility principles](https://developer.android.com/guide/topics/ui/accessibility/principles)
- [Android Developers — ExploreByTouchHelper](https://developer.android.com/reference/androidx/customview/widget/ExploreByTouchHelper)
- [Android Developers — AccessibilityNodeInfoCompat](https://developer.android.com/reference/androidx/core/view/accessibility/AccessibilityNodeInfoCompat)
- [Android Developers — MotionEvent](https://developer.android.com/reference/android/view/MotionEvent)
- [Android Developers — View.performClick()](https://developer.android.com/reference/android/view/View#performClick())
- [Android Developers — Use Android Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose)
- [Android Developers — Test accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)



